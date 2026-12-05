#!/usr/bin/env python
import sys,os, time, glob
import numpy as np
import subprocess
import pickle
import re
import model_ELM
from netCDF4 import Dataset
from model_ELM.ensemble import _wrap_e3sm_stdio as wrap_e3sm_stdio
from model_ELM.branch_ensemble import extract_bounded_history
from model_ELM.efc_manifest import verify_member_sidecar
from concurrent.futures import ProcessPoolExecutor, as_completed
from optparse import OptionParser

#Python code used to manage the ensemble simulations 
#  and perform post-processing of model output.

mycase = None
processes = []
_WORKER_CASE = None

# Expand Slurm compact hostlists (nid[001-002], nid[001,003], single nid001).
def get_nodelist():
  raw = os.environ.get('SLURM_JOB_NODELIST') or os.environ.get('SLURM_NODELIST')
  if not raw:
    raise RuntimeError('SLURM_JOB_NODELIST is not set')
  result = subprocess.run(
      ['scontrol', 'show', 'hostnames', raw],
      capture_output=True, text=True, check=True)
  mynodes = [line.strip() for line in result.stdout.splitlines() if line.strip()]
  if not mynodes:
    raise RuntimeError('Failed to expand SLURM nodelist: '+raw)
  print('SLURM_JOB_NODELIST='+raw)
  print('Expanded nodelist: '+str(mynodes))
  return mynodes

def pmcpu_member_resources(n_nodes):
    """Return slots per node for one member.

    Match the successful AD spinup and I1850 20-minute test: 1 CPU per
    member, no --mem/--cpu-bind/--cpus-per-task=2. Perlmutter has 128
    physical cores and 256 logical CPUs per node. The configured
    ensemble_slots_per_node=256 reproduces the original PPE2 task request;
    without an SMT hint Slurm actually admits 128 member steps per node.
    """
    np_ranks = max(int(mycase.np), 1)
    npernode = int(getattr(mycase, 'ensemble_slots_per_node', 0) or
                   getattr(mycase, 'npernode', 256) or 256)
    return max(1, npernode // np_ranks)

def get_node_submit(pactive,process_nodes,mynodes):
    slots_per_node = pmcpu_member_resources(len(mynodes))
    for n in range(0,len(mynodes)):
         ctn=0    #Counter for active processes on each node
         for p in range(0,len(processes)):
                if pactive[p] == 1 and process_nodes[p] == n:
                    ctn=ctn+1
         if (ctn < slots_per_node):
             return n
    return 0

def check_run_success(n, case=None, started_ns=None):
    if case is None:
        case = mycase
    success=False
    jobst = str(100000+n)
    rundir = case.runroot+'/UQ/'+case.casename+'/g'+jobst[1:]
    yst = str(10000+case.startyear+case.run_n)[1:]
    #yst = '2010'
    stamp = yst+'-01-01-00000'
    elm = rundir+'/'+case.casename+'.elm.r.'+stamp+'.nc'
    if not getattr(case, 'strict_member_paths', False):
        return os.path.isfile(elm)
    components = [elm,
                  rundir+'/'+case.casename+'.cpl.r.'+stamp+'.nc',
                  rundir+'/'+case.casename+'.datm.rs1.'+stamp+'.bin']
    for path in components:
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            return False
        if started_ns is not None and os.stat(path).st_mtime_ns < started_ns:
            return False
    try:
        with Dataset(elm) as nc:
            if 'totsomc' not in nc.variables or 'levgrnd' not in nc.dimensions:
                return False
        with Dataset(components[1]):
            pass
    except (OSError, RuntimeError):
        return False
    success=True
    return success


def require_completed_member(case, n):
    """Recovery gate: complete component state plus the retained CPL exit log."""
    if not check_run_success(n, case=case):
        raise RuntimeError('no readable completed component restarts for '+f'g{n:05d}')
    rundir = os.path.join(case.runroot,'UQ',case.casename,f'g{n:05d}')
    stamp = f'{case.startyear+case.run_n:04d}0101'
    terminal = os.path.join(rundir,case.casename+'.cpl.r.'+
                            f'{case.startyear+case.run_n:04d}-01-01-00000.nc')
    for log in sorted(glob.glob(os.path.join(rundir,'cpl.log.*')),reverse=True):
        if os.stat(log).st_mtime_ns < os.stat(terminal).st_mtime_ns:
            continue
        with open(log,'rb') as handle:
            handle.seek(max(0,os.stat(log).st_size-65536))
            tail=handle.read().decode('utf-8',errors='replace')
        if ('SUCCESSFUL TERMINATION OF CPL7-e3sm' in tail and
                re.search(r'at YMD,TOD\s*=\s*'+stamp+r'\s+0\b',tail)):
            return log
    raise RuntimeError('no matching successful coupler termination evidence for '+f'g{n:05d}')

def active_processes(processes,process_jobnum,process_hang):
    """Returns the number of processes that are still running."""
    pactive=[]
    n=0
    for process in processes:
        if process.poll() is None:  # None means the process is still running
            #Check if final restart file created
            pactive.append(1)
            # A terminal restart can appear before component shutdown. Killing
            # then would make an incomplete branch look successful; leave the
            # model process to exit and check its status below.
        else:
            pactive.append(0)
        n=n+1
    return pactive

def postprocess_one_member(ens_num):
    """Worker: postprocess one ensemble member and return arrays for the parent."""
    case = _WORKER_CASE
    member_out = {}
    taxis = None
    if getattr(case, 'per_variable_only', False):
        if any('_pft' in v for v in case.postproc_vars):
            raise ValueError('per-variable-only mode requires direct h1 variable names')
        rundir=os.path.join(case.runroot,'UQ',case.casename,f'g{ens_num:05d}')
        policy='reuse_or_repair' if getattr(case,'postproc_recovery',False) else 'error'
        for variable in case.postproc_vars:
            extract_bounded_history(rundir,case.casename,variable,1,
                case.postproc_startyear,case.postproc_endyear,existing=policy)
        return ens_num, member_out, taxis
    if (case.postproc_vars != []):
        for v in case.postproc_vars:
          hnum=1
          mypfts=[0]
          if ('_pft' in v):
              hnum=2
              mypfts=case.postproc_pfts
          for p in mypfts:
            kwargs = dict(ens_num=ens_num, startyear=case.postproc_startyear,
                          endyear=case.postproc_endyear, index=p, hnum=hnum,
                          write_output=False)
            if (case.postproc_freq == 'daily' or case.postproc_freq == 'hourly'):
              values_out, var_out, taxis = case.postprocess(v, **kwargs)
            elif (case.postproc_freq == 'monthly'):
              values_out, var_out, taxis = case.postprocess(v, dailytomonthly=True, **kwargs)
            elif (case.postproc_freq == 'annual'):
              values_out, var_out, taxis = case.postprocess(v, annualmean=True, **kwargs)
            else:
              continue
            member_out[var_out] = np.asarray(values_out, dtype=float)
    return ens_num, member_out, taxis

def _init_postprocess_worker(case):
    global _WORKER_CASE
    _WORKER_CASE = case
    _WORKER_CASE.output = {}

def run_parallel_postprocess(n_workers):
    members = list(getattr(mycase, 'selected_members', range(1, mycase.nsamples+1)))
    n_workers = max(1, min(int(n_workers), len(members)))
    print('All '+str(len(members))+' selected ensemble members succeeded; '
          'postprocessing with '+str(n_workers)+' workers')
    mycase.output = {}
    if getattr(mycase, 'per_variable_only', False):
        print('Per-variable-only mode: retaining NetCDF products and metadata; '
              'no aggregate time-series arrays in the case pickle')
    if getattr(mycase, 'strict_member_paths', False):
        mycase.output_member_ids = [f'g{n:05d}' for n in members]
        mycase.output_sample_rows = members[:]
        output_column = {n: i for i, n in enumerate(members)}
    else:
        output_column = {n: n-1 for n in members}
    with ProcessPoolExecutor(max_workers=n_workers,
                             initializer=_init_postprocess_worker,
                             initargs=(mycase,)) as executor:
        futures = [executor.submit(postprocess_one_member, n) for n in members]
        for fut in as_completed(futures):
            ens_num, member_out, taxis = fut.result()
            print('Postprocessed ensemble member '+str(ens_num))
            for var_out, values_out in member_out.items():
                if (not var_out in mycase.output):
                    mycase.output[var_out] = np.zeros([len(values_out), len(members)], float)
                mycase.output[var_out][:,output_column[ens_num]] = values_out
            if (taxis is not None):
                mycase.output['taxis'] = taxis


def run_postprocessing_only(case, n_workers):
    """Recover derived products without launching or staging any model step."""
    global mycase
    if not getattr(case, 'strict_member_paths', False):
        raise ValueError('explicit safe recovery requires a strict branch ensemble')
    mycase=case
    selected=list(getattr(case,'selected_members',range(1,case.nsamples+1)))
    for n in selected:
        if getattr(case,'efc_mode','') == 'member_manifest':
            rundir=os.path.join(case.runroot,'UQ',case.casename,f'g{n:05d}')
            verify_member_sidecar(case,n,rundir)
        require_completed_member(case,n)
    case.postproc_recovery=True
    if getattr(case,'postproc_vars',['legacy']):
        run_parallel_postprocess(n_workers)
    else:
        case.output_member_ids=[f'g{n:05d}' for n in selected]
        case.output_sample_rows=selected[:]
    case.create_pkl(outdir=case.OLMTdir+'/pklfiles/')

def strict_resume_members(case, selected):
    """Skip only prior members with complete, readable model evidence.

    An incomplete populated directory must first be moved to a separate
    attempt archive. This keeps ensemble_copy's no-overwrite guard intact.
    """
    if not getattr(case, 'strict_member_paths', False) or not getattr(case, 'branch_manifest', None):
        raise ValueError('--resume_strict requires a strict final-spinup branch ensemble')
    prior_complete=[]
    launch=[]
    for n in selected:
        rundir=os.path.join(case.runroot,'UQ',case.casename,f'g{n:05d}')
        if os.path.islink(rundir):
            raise ValueError('refusing symlink member run directory: '+rundir)
        if os.path.isdir(rundir) and os.listdir(rundir):
            verify_member_sidecar(case,n,rundir)
            require_completed_member(case,n)
            prior_complete.append(n)
        else:
            launch.append(n)
    print('Strict branch retry: '+str(len(prior_complete))+
          ' verified prior members, '+str(len(launch))+' members to launch')
    return launch,prior_complete

def main():
    global mycase, processes

    parser = OptionParser()
    parser.add_option("--case", dest="case", default="", \
                      help="Case name")
    parser.add_option("--postproc_only", dest="postproc_only", default=False, \
                      action="store_true")
    parser.add_option("--resume_strict", dest="resume_strict", default=False, \
                      action="store_true", help="reuse verified completed strict branch members")
    parser.add_option("--UQ_only", dest="UQ_only", default=False, \
                      action="store_true")
    parser.add_option("--n_postproc_workers", dest="n_postproc_workers", default=32, \
                      type="int", help="Worker processes for postprocess (default 32)")
    (options, args) = parser.parse_args()

    #Load case object
    myfile=open('pklfiles/'+options.case+'.pkl','rb')
    mycase=pickle.load(myfile)

    #mycase.postproc_startyear = 2010
    #mycase.postproc_freq = 'monthly'
    if (not options.UQ_only):
        mycase.output = {}
    else:
        print(mycase.output)
        print(mycase.postproc_freq)
        return

    if options.resume_strict and options.postproc_only:
        raise ValueError('--resume_strict and --postproc_only are distinct modes')
    if options.postproc_only and getattr(mycase,'strict_member_paths',False):
        run_postprocessing_only(mycase,options.n_postproc_workers)
        return

    processes=[]
    process_jobnum=[]
    process_hang=[]    #Keep track of how long process has been hanging
    process_start_ns=[]
    selected = list(getattr(mycase, 'selected_members', range(1, mycase.nsamples+1)))
    if not selected:
        raise RuntimeError('no selected ensemble members')
    launch = selected
    if options.resume_strict:
        launch,_ = strict_resume_members(mycase,selected)
        mycase.postproc_recovery=True
    n_index = 0
    max_concurrent = int(mycase.np_ensemble)
    if (mycase.noslurm == False):
      process_nodes = []
      mynodes = get_nodelist()
      slots = pmcpu_member_resources(len(mynodes))
      max_concurrent = min(max_concurrent, slots * len(mynodes))
      print('Member packing: nodes='+str(len(mynodes))+
            ' slots_per_node='+str(slots)+
            ' srun=AD-style (exact -n/-c 1, no --mem/--cpu-bind)'+
            ' max_concurrent='+str(max_concurrent))

    #Run the simulations
    pactive=[]
    while (n_index < len(launch)):
      pactive = active_processes(processes,process_jobnum,process_hang)
      if (sum(pactive) < max_concurrent):
        n_job = launch[n_index]
        jobst = str(100000+n_job)
        rundir = mycase.runroot+'/UQ/'+mycase.casename+'/g'+jobst[1:]+'/'
        #Copy relevant files
        if not options.postproc_only:
          mycase.ensemble_copy(n_job)
          verify_member_sidecar(mycase,n_job,rundir)
        if (mycase.noslurm == False):
          node_submit=get_node_submit(pactive,process_nodes,mynodes)
          # Same srun shape as the successful AD job 59897234.
          step_memory = (' --mem=8G' if getattr(mycase, 'strict_member_paths', False)
                         and os.environ.get('SLURM_JOB_QOS') == 'shared' else '')
          command = ('srun --exact -n '+str(mycase.np)+
                     ' -c 1'+step_memory+' -w '+mynodes[node_submit]+' '+
                     mycase.exeroot+'/e3sm.exe')
          process_nodes.append(node_submit)
        else:
          command = mycase.exeroot+'/e3sm.exe'
        if (options.postproc_only):
            command='ls'
        else:
            command = wrap_e3sm_stdio(command,
                capture_efc=getattr(mycase,'efc_mode','')=='member_manifest')
        print(command)
        process_start_ns.append(time.time_ns())
        process = subprocess.Popen(command, shell=True, executable='/bin/bash', cwd=rundir)
        processes.append(process)
        process_jobnum.append(n_job)
        process_hang.append(0)
        n_index=n_index+1
      else:
        time.sleep(1)

    # Wait until every launched e3sm.exe has exited (or been hang-killed)
    pactive = active_processes(processes,process_jobnum,process_hang)
    while (sum(pactive) > 0):
      time.sleep(1)
      pactive = active_processes(processes,process_jobnum,process_hang)

    failed=[]
    for process, n, started_ns in zip(processes, process_jobnum, process_start_ns):
      if (process.returncode != 0 or not check_run_success(n, started_ns=started_ns)):
        failed.append(n)
        print('Ensemble member '+str(n)+' failed: exit='+str(process.returncode))
    if (failed):
      print('Skipping postprocess because '+str(len(failed))+' of '+
            str(len(selected))+' selected members did not complete:')
      print(failed)
      sys.exit(1)

    if mycase.postproc_vars:
      run_parallel_postprocess(options.n_postproc_workers)
    elif getattr(mycase,'strict_member_paths',False):
      mycase.output_member_ids=[f'g{n:05d}' for n in selected]
      mycase.output_sample_rows=selected[:]
    mycase.create_pkl(outdir=mycase.OLMTdir+'/pklfiles/')

#UQ part of code

# if (mycase.postproc_vars != []):
#     #Train surrogate models
#     mycase.train_surrogate(mycase.postproc_vars)
#     
#     #Save postprocessed output
#     mycase.create_pkl(outdir=mycase.OLMTdir+'/pklfiles/')
#     
#     #run GSA
#     mycase.GSA(mycase.postproc_vars)
#     mycase.plot_GSA(mycase.postproc_vars)
#
#     #Save postprocessed output
#     mycase.create_pkl(outdir=mycase.OLMTdir+'/pklfiles/')
#
#     #run MCMC
#     #Set intial values for parameters
#     if (mycase.obs):
#         #parms=((np.array(mycase.ensemble_pmax)+np.array(mycase.ensemble_pmin))/2)
#         #Run MCMC for the observation variables
#         obs_mcmc = [v for v in mycase.postproc_vars if v in mycase.obs.keys()]
#         mycase.MCMC_emcee(obs_mcmc,nwalkers=24,nsteps=10000)
#
#         #Save postprocessed output
#         mycase.create_pkl(outdir=mycase.OLMTdir+'/pklfiles/')

if __name__ == '__main__':
    main()
