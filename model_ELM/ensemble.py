#!/usr/bin/env python

import os, sys, csv, time, math, shutil, re
import numpy as np
import datetime
import matplotlib.pyplot as plt
from .branch_ensemble import (stage_branch_member, require_dependent_finidat,
                              assert_safe_branch_paths)
from .efc_manifest import verify_member_sidecar

def _walltime_to_seconds(walltime):
    if isinstance(walltime, (int, float)):
        return int(float(walltime) * 3600)
    text = str(walltime).strip()
    if text.replace('.', '', 1).isdigit():
        return int(float(text) * 3600)
    parts = [int(p) for p in text.split(':')]
    if len(parts) == 3:
        hours, minutes, seconds = parts
    elif len(parts) == 2:
        hours = 0
        minutes, seconds = parts
    elif len(parts) == 1:
        hours, minutes, seconds = parts[0], 0, 0
    else:
        raise ValueError('Unrecognized walltime: '+text)
    return hours * 3600 + minutes * 60 + seconds

def _seconds_to_walltime(seconds):
    seconds = max(int(seconds), 0)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    return f'{hours:02d}:{minutes:02d}:{secs:02d}'

E3SM_ERROR_LOG = 'e3sm_error.txt'

def _wrap_e3sm_stdio(exe_cmd, error_log=E3SM_ERROR_LOG, capture_efc=False):
    """Launch ELM without writing PIO warning floods to disk.

    SCORPIO prints 'PIO: WARNING ... not contiguous' on stderr for every
    darray read. Those lines do not honor PIO_DEBUG_LEVEL. Discard stdout
    and strip that warning from stderr; component logs (lnd.log, cpl.log)
    still capture real model output. Keep only this targeted PIO filter.
    """
    stdout = (' > >(grep --line-buffered "efc_" > efc_reader.log)' if capture_efc
              else ' >/dev/null')
    return (exe_cmd + stdout +
            ' 2> >(grep -v --line-buffered "PIO: WARNING" > '
            + error_log + ')')

def _is_transient_ensemble_case(case):
    name = str(getattr(case, 'casename', ''))
    compset = str(getattr(case, 'compset', ''))
    return ('20TR' in compset or 'phase2' in name or
            (not getattr(case, 'branch_manifest', None) and 'trans' in name))

def _ensemble_slurm_time(case, walltime=None):
    if case.queue == 'debug':
        return '2:00:00'
    base = walltime
    if base is None:
        base = getattr(case, 'case_walltime', None)
    if case.queue == 'shared' and getattr(case, 'strict_member_paths', False):
        if base is None:
            raise ValueError('shared branch ensemble requires a stage walltime')
        return _seconds_to_walltime(_walltime_to_seconds(base))
    if base is None:
        return '12:00:00'
    factor = 4 if _is_transient_ensemble_case(case) else 3
    return _seconds_to_walltime(_walltime_to_seconds(base) * factor)

#Read the parameter list file
def read_parm_list(self, parm_list=''):
    os.chdir(self.OLMTdir)
    if (os.path.exists(parm_list)):
        myfile = open(parm_list,'r')
        self.ensemble_parms=[]
        self.ensemble_pfts=[]
        self.ensemble_pmin=[]
        self.ensemble_pmax=[]
        for s in myfile:
            if (not '#' in s[0:3]):
              vals = s.split()
              self.ensemble_parms.append(vals[0].strip())
              self.ensemble_pfts.append(int(vals[1].strip()))
              self.ensemble_pmin.append(float(vals[2].strip()))
              self.ensemble_pmax.append(float(vals[3].strip()))
        myfile.close()
    else:
        print('parm_list file '+parm_list+' does not exist.  Exiting')
        sys.exit(1)
    self.nparms_ensemble = len(self.ensemble_parms)

#def get_default_parms(self):
#    parm_file = Dataset(self.parm_file,'r')
#    parms_def=[]
#    for p in self.ensemble_parms:
#        parms_def.append(parm_file[p][

# #Create the samples file
# def create_samples(self,sampletype='monte_carlo',nsamples=100,parm_list=''):
#     self.nsamples=nsamples
#     self.samples=np.zeros((self.nparms_ensemble,self.nsamples), float)
#     for i in range(0,self.nsamples):
#         for j in range(0,self.nparms_ensemble):
#             # Tianyi added for logrithm sampling
#             soil_decomp_params = ['k_l1','k_l2','k_l3','k_s1','k_s1','k_s2','k_s3','k_s4','k_frag']
#             if self.ensemble_parms[j] in soil_decomp_params:
#                 print(f"Log sampling for parameter {self.ensemble_parms[j]}")
#                 self.samples[j,i] = 10 ** ( np.random.uniform(np.log10(self.ensemble_pmin[j]), 
#                                                               np.log10(self.ensemble_pmax[j]), size=1) )
#             else:
#                 self.samples[j,i] = self.ensemble_pmin[j]+(self.ensemble_pmax[j]- \
#                                                            self.ensemble_pmin[j])*np.random.rand(1)
#     self.ensemble_file = 'parm_samples/mcsamples_'+self.caseid+'_'+str(self.nsamples)+'.txt'
#     os.system('mkdir -p parm_samples')
#     np.savetxt(self.ensemble_file,np.transpose(self.samples))
    
#Create the samples file  
def create_samples(self, sampletype='monte_carlo', nsamples=100, parm_list=''):
    self.nsamples = nsamples
    self.samples = np.zeros((self.nparms_ensemble, self.nsamples), float)
    
    soil_decomp_params = {'k_l1', 'k_l2', 'k_l3', 'k_s1', 'k_s2', 'k_s3', 'k_s4', 'k_frag'}
    
    # We only need to loop through the parameters (j). 
    # NumPy will handle the (i) loop natively by generating all samples at once.
    for j in range(self.nparms_ensemble):
        p_name = self.ensemble_parms[j]
        p_min = self.ensemble_pmin[j]
        p_max = self.ensemble_pmax[j]
        if p_name in soil_decomp_params:
            print(f"Log sampling for parameter: {p_name}")
            # Generate all nsamples for this parameter in one vectorized step
            log_min = np.log10(p_min)
            log_max = np.log10(p_max)
            self.samples[j, :] = 10 ** np.random.uniform(log_min, log_max, size=self.nsamples)
        else:
            # Use np.random.uniform directly instead of manual math
            self.samples[j, :] = np.random.uniform(p_min, p_max, size=self.nsamples)
    # File handling
    self.ensemble_file = f"parm_samples/mcsamples_{self.caseid}_{self.nsamples}.txt"
    # Cross-platform way to create a directory without crashing if it already exists
    os.makedirs('parm_samples', exist_ok=True)
    # .T is the NumPy shorthand for np.transpose()
    np.savetxt(self.ensemble_file, self.samples.T)

def create_ensemble_script(self, walltime=None):
    #Create the PBS script we will submit to run the ensemble
    os.chdir(self.casedir)
    #Get the LD_LIBRARY_PATH from software environment
    softenv = open('software_environment.txt','r')
    for s in softenv:
        if s.split('=')[0].strip() == 'LD_LIBRARY_PATH':
            ldpath = s.split('=')[1].strip()
    softenv.close()
    self.npernode=int(self.xmlquery('MAX_TASKS_PER_NODE'))
    np_ranks = max(int(self.np), 1)
    slots = int(getattr(self, 'ensemble_slots_per_node', 0) or self.npernode)
    if slots > self.npernode:
        raise ValueError('requested physical member slots exceed CIME MAX_TASKS_PER_NODE')
    # AD-style layout: --ntasks=np_ensemble, 1 CPU per member, no SMT hint.
    # slots_per_node=256 matches the original PPE2 task request. Without an
    # SMT hint Slurm admits 128 actual member steps per node.
    nnodes = int(np.ceil((self.np_ensemble*np_ranks)/max(slots, 1)))
    timestr = _ensemble_slurm_time(self, walltime=walltime)
    print('Ensemble walltime: '+timestr)
    print('Ensemble layout: nodes='+str(nnodes)+
          ' slots_per_node='+str(slots)+
          ' cpus_per_task=1 (AD-style)')
    myfile = open('case.submit_ensemble','w')
    myfile.write('#!/bin/bash -e\n\n')
    if ('pm-cpu' in self.machine):
        myfile.write('#SBATCH --time='+timestr+'\n')
        myfile.write('#SBATCH --constraint=cpu\n')
        myfile.write('#SBATCH --qos='+self.queue+'\n')
        myfile.write('#SBATCH --account='+self.project+'\n')
        memory = str(getattr(self, 'ensemble_memory', '') or '')
        if getattr(self, 'strict_member_paths', False) and memory:
            if not re.fullmatch(r'[1-9][0-9]*[GM]', memory):
                raise ValueError('ensemble memory must be an explicit positive G/M Slurm size')
            myfile.write('#SBATCH --mem='+memory+'\n')
    else:
        myfile.write('#SBATCH -t '+timestr+'\n')
        myfile.write('#SBATCH -p '+self.queue+'\n')
        if (self.project != ''):
            myfile.write('#SBATCH -A '+self.project+'\n')
    myfile.write('#SBATCH -J '+self.casename+'\n')
    myfile.write('#SBATCH --nodes='+str(nnodes)+'\n')
    # Tianyi added for parallel srun #
    myfile.write('#SBATCH --ntasks='+str(self.np_ensemble)+'\n')
    # Tianyi added error output #
    myfile.write('#SBATCH --output='+self.runroot+'/slurm_error_%j.out'+'\n')
    myfile.write('#SBATCH --error='+self.runroot+'/slurm_error_%j.err'+'\n')
    # Tianyi added error output #

    myfile.write('cd '+self.caseroot+'/'+self.casename+'\n')
    myfile.write('export LD_LIBRARY_PATH='+ldpath+'\n\n')
    myfile.write('export OMP_NUM_THREADS=1\n')
    myfile.write('export OPENBLAS_NUM_THREADS=1\n')
    myfile.write('export MKL_NUM_THREADS=1\n')
    myfile.write('export NUMEXPR_NUM_THREADS=1\n')
    myfile.write('export PYTHONUNBUFFERED=1\n\n')
    myfile.write('./preview_namelists\n\n')
    myfile.write('ulimit -n '+str(self.nsamples+1024)+'\n')
    myfile.write('cd '+self.OLMTdir+'\n')
    # Tianyi Hu activate conda environment
    myfile.write('conda activate '+self.OLMT_condaenv+'\n')
    # Tianyi Hu activate conda environment
    workers = int(getattr(self,'postproc_workers',32))
    myfile.write('./manage_ensemble.py --case '+self.casename+
                 ' --n_postproc_workers '+str(workers)+'\n')
     # Tianyi Hu added to remove slurm.out because it is too big #
    myfile.write('[ $? -eq 0 ] && rm -v '+self.runroot+'/slurm_error_${SLURM_JOB_ID}.*\n')
    # myfile.write('cd '+self.caseroot+'/'+self.casename+'\n')
    # myfile.write('rm -v slurm-*.out\n')
    # Tianyi Hu added to remove slurm.out because it is too big #
    myfile.close()  
    os.system('chmod u+x case.submit_ensemble')
    self.rundir_UQ = self.runroot+'/UQ/'+self.casename

def create_multisite_script(self,sites,scriptdir, walltime='24:00:00'):
    #Create the PBS script we will submit to run multiple sites
    os.chdir(self.casedir)
    #Get the LD_LIBRARY_PATH from software environment
    softenv = open('software_environment.txt','r')
    for s in softenv:
        if s.split('=')[0].strip() == 'LD_LIBRARY_PATH':
            ldpath = s.split('=')[1].strip()
    softenv.close()
    self.npernode=int(self.xmlquery('MAX_TASKS_PER_NODE'))
    if sites[0] != '':
        nnodes = int(np.ceil(len(sites)/self.npernode))
    else:
        nnodes = int(np.ceil(self.np/self.npernode))
    fname = self.casename.replace('_'+self.site,'')+'.sh'
    myfile = open(fname,'w')
    myfile.write('#!/bin/bash -e\n\n')
    if (self.queue == 'debug'):
        walltime=2
    if ('pm-cpu' in self.machine):
        #myfile.write('#SBATCH --time='+str(walltime)+':00:00\n') # Tianyi Hu fixed here
        myfile.write('#SBATCH --time='+walltime+'\n') # Tianyi Hu customized time
        myfile.write('#SBATCH --constraint=cpu\n')
        myfile.write('#SBATCH --qos='+self.queue+'\n')
        myfile.write('#SBATCH --account='+self.project+'\n')
    else:
        myfile.write('#SBATCH -t '+str(walltime)+':00:00\n')
        myfile.write('#SBATCH -t '+walltime+'\n')# Tianyi Hu customized time
        myfile.write('#SBATCH -p '+self.queue+'\n')
        if (self.project != ''):
            myfile.write('#SBATCH -A '+self.project+'\n')

    myfile.write('#SBATCH -J '+self.casename.replace('_'+self.site,'')+'\n')
    myfile.write('#SBATCH --nodes='+str(nnodes)+'\n')
    # Tianyi added error output #
    myfile.write('#SBATCH --output='+self.runroot+'/slurm_error_%j.out'+'\n')
    myfile.write('#SBATCH --error='+self.runroot+'/slurm_error_%j.err'+'\n')
    # Tianyi added error output #
    myfile.write('cd '+self.caseroot+'/'+self.casename+'\n')
    myfile.write('export LD_LIBRARY_PATH='+ldpath+'\n\n')
    myfile.write('e3sm_pids=()\n')
    for s in sites:
      site_rundir = self.runroot+'/'+self.casename.replace(sites[0],s)+'/run'
      myfile.write('cd '+self.caseroot+'/'+self.casename.replace(sites[0],s)+'\n')
      myfile.write('./preview_namelists\n')
      # preview_namelists does not manage efc_lignin.nml. Restage the durable
      # case-directory copy so the effective sidecar survives namelist preview.
      myfile.write('if [ -f efc_lignin.nml ]; then\n')
      myfile.write('  cp -f efc_lignin.nml '+site_rundir+'/efc_lignin.nml\n')
      myfile.write('fi\n')
      myfile.write('cd '+site_rundir+'\n')
      myfile.write('mkdir -p timing/checkpoints\n')
      #restart file options
      # Safety guard: restart_* options rewrite self.finidat in place via
      # modify_netcdf.py. When an EXTERNAL finidat is configured, that would
      # modify the source checkpoint (e.g. the Phase 03 control restart), which
      # is not allowed. Reject this combination fail-fast. A private-copy
      # modification workflow can be added later.
      if (getattr(self, 'external_finidat', '') != ''):
        if any('restart_' in key for key in self.case_options.keys()):
          print('Error: restart_* modification options are not allowed with '
                'external_finidat (would modify the source restart '
                + str(self.finidat) + '). Aborting before any file write.')
          sys.exit(1)
      for key in self.case_options.keys():
        if ('restart_' in key):
            var   = key[8:]
            value = str(self.case_options[key])
            if ('*' in value or '+' in value):
                operator=value[0]
                value=value[1:]
                myfile.write('python '+self.OLMTdir+'/modify_netcdf.py --filename '+ \
                    self.finidat+' --var '+var+' --val '+value+ \
                    ' --operator "'+operator+'"\n')
            else:
                myfile.write('python '+self.OLMTdir+'/modify_netcdf.py --filename '+ \
                    self.finidat+' --var '+var+' --val '+value+'\n')
      if (self.noslurm):
        exe_cmd = 'mpiexec -n '+str(self.np)+' '+self.exeroot+'/e3sm.exe'
      else:
        exe_cmd = 'srun -n '+str(self.np)+' -c 1 '+self.exeroot+'/e3sm.exe'
      myfile.write(_wrap_e3sm_stdio(exe_cmd)+' &\n')
      myfile.write('e3sm_pids+=($!)\n\n')
    myfile.write('e3sm_status=0\n')
    myfile.write('for pid in "${e3sm_pids[@]}"; do\n')
    myfile.write('  wait $pid || e3sm_status=1\n')
    myfile.write('done\n')
    myfile.write('if [ $e3sm_status -ne 0 ]; then\n')
    myfile.write('    echo "Error: e3sm.exe failed. Aborting post-processing."\n')
    myfile.write('    exit 1\n')
    myfile.write('fi\n')
    myfile.write('cd '+self.OLMTdir+'\n')
    is_site_run = hasattr(self, 'site') and self.site != '' and self.site is not None
    do_spinup_plot = (not 'ICBELM' in self.compset and not self.is_transient_stage() \
        and not 'ad_spinup' in self.casename and is_site_run)
    if do_spinup_plot or self.postproc_vars:
        myfile.write('conda activate '+self.OLMT_condaenv+'\n')
        myfile.write('postproc_status=0\n')
        for s in sites:
            if do_spinup_plot:
                #Assume this is a final spinup case, do spinup diagnostic plots
                myfile.write('python manage_postproc.py --case '+self.casename.replace(sites[0],s)+' --plot_spinup\n')
            else:
                #Do requested postprocessing and plotting
                myfile.write('python manage_postproc.py --case '+self.casename.replace(sites[0],s)+'\n')
            myfile.write('if [ $? -ne 0 ]; then postproc_status=1; fi\n')
        myfile.write('if [ $postproc_status -eq 0 ]; then\n')
        myfile.write('    rm -v '+self.runroot+'/slurm_error_${SLURM_JOB_ID}.*\n')
        myfile.write('fi\n')
    
    myfile.close()
    os.system('chmod u+x '+fname)
    return os.path.abspath('./'+fname)

def ensemble_copy(self, ens_num):

  gst=str(100000+int(ens_num))

  # create ensemble directory from original case 
  orig_dir = str(os.path.abspath(self.runroot)+'/'+self.casename+'/run')
  orig_dir_real = os.path.realpath(orig_dir)
  ens_dir  = str(os.path.abspath(self.runroot)+'/UQ/'+self.casename+'/g'+gst[1:])
  if getattr(self, 'branch_manifest', None) or getattr(self, 'strict_member_paths', False):
    if getattr(self, 'branch_source_root', None):
      assert_safe_branch_paths([ens_dir], self.branch_source_root,
          getattr(self, 'branch_protected_roots', ()),
          production_root=getattr(self, 'branch_production_root', None))
    if os.path.exists(ens_dir) and os.listdir(ens_dir):
      raise RuntimeError('refusing populated ensemble member directory: '+ens_dir)
    if getattr(self, 'branch_manifest', None):
      source = self.branch_manifest['g'+gst[1:]]
      if os.path.realpath(ens_dir) == os.path.realpath(source):
        raise RuntimeError('branch destination equals original source: '+source)
    if getattr(self, 'dependcase', ''):
      require_dependent_finidat(self, ens_num)
		
  os.system('mkdir -p '+ens_dir+'/timing/checkpoints')
  os.system('rm -f '+ens_dir+'/*.log.* '+ens_dir+'/e3sm_log.txt '+ens_dir+'/e3sm_err.txt '+ens_dir+'/e3sm_error.txt '+ens_dir+'/*.nc '+ens_dir+'/rpointer*')
  os.system('cp  '+orig_dir+'/*_in* '+ens_dir)
  os.system('cp  '+orig_dir+'/*nml '+ens_dir)
  # Tianyi debug
  print('Case Name is ', self.casename)
  print('Copying '+ orig_dir+'/*stream* to '+ens_dir)
  if (not ('ICB' in self.casename)): # Tianyi added I here
    os.system('cp  -v '+orig_dir+'/*stream* '+ens_dir)
  os.system('cp  '+orig_dir+'/*.rc '+ens_dir)
  os.system('cp  '+orig_dir+'/surf*.nc '+ens_dir)
  os.system('cp  '+orig_dir+'/domain*.nc '+ens_dir)
  os.system('cp  '+orig_dir+'/*para*.nc '+ens_dir)
  if getattr(self, 'strict_member_paths', False):
    sidecar = os.path.join(orig_dir, 'efc_lignin.nml')
    if not os.path.isfile(sidecar):
      raise FileNotFoundError('missing explicit EFC sidecar: '+sidecar)
    shutil.copy2(sidecar, os.path.join(ens_dir, 'efc_lignin.nml'))


  # loop through all filenames, change directories in namelists, change parameter values
  for f in os.listdir(ens_dir):
    if (os.path.isfile(ens_dir+'/'+f) and (f[-2:] == 'in' or f[-3:] == 'nml' or 'streams' in f)):
        myinput=open(ens_dir+'/'+f)
        myoutput=open(ens_dir+'/'+f+'.tmp','w')
        print('Processing ensemble '+ f)
        for s in myinput:
            if ('fates_paramfile' in s):
                paramfile_orig = ((s.split()[2]).strip("'"))
                if (paramfile_orig[0:2] == './'):
                  paramfile_orig = orig_dir+'/'+paramfile_orig[2:]
                paramfile_new  = ens_dir+'/fates_params_'+gst[1:]+'.nc'
                os.system('cp '+paramfile_orig+' '+paramfile_new)
                os.system('nccopy -3 '+paramfile_new+' '+paramfile_new+'_tmp')
                os.system('mv '+paramfile_new+'_tmp '+paramfile_new)
                myoutput.write(" fates_paramfile = '"+paramfile_new+"'\n")
                fates_paramfile = ens_dir+'/fates_params_'+gst[1:]+'.nc'
            elif ('paramfile' in s):
                paramfile_orig = ((s.split()[2]).strip("'"))
                if (paramfile_orig[0:2] == './'):
                   paramfile_orig = orig_dir+'/'+paramfile_orig[2:]
                paramfile_new  = ens_dir+'/clm_params_'+gst[1:]+'.nc'
                os.system('cp '+paramfile_orig+' '+paramfile_new)
                os.system('nccopy -3 '+paramfile_new+' '+paramfile_new+'_tmp')
                os.system('mv '+paramfile_new+'_tmp '+paramfile_new)
                myoutput.write(" paramfile = '"+paramfile_new+"'\n")
                pftfile = ens_dir+'/clm_params_'+gst[1:]+'.nc'
            elif ('ppmv' in s and 'co2' in self.ensemble_parms):
                myoutput.write(" co2_ppmv = "+str(parm_values[pnum_co2])+'\n')
            elif ('fsoilordercon' in s):
                CNPfile_orig = ((s.split()[2]).strip("'"))
                if (CNPfile_orig[0:2] == './'):
                   CNPfile_orig  = orig_dir+'/'+CNPfile_orig[2:]
                CNPfile_new  = ens_dir+'/CNP_parameters_'+gst[1:]+'.nc'
                os.system('cp '+CNPfile_orig+' '+CNPfile_new)
                os.system('nccopy -3 '+CNPfile_new+' '+CNPfile_new+'_tmp')
                os.system('mv '+CNPfile_new+'_tmp '+CNPfile_new)
                myoutput.write(" fsoilordercon = '"+CNPfile_new+"'\n")
                CNPfile = ens_dir+'/CNP_parameters_'+gst[1:]+'.nc'
            elif ('fsurdat =' in s):
                surffile_orig = ((s.split()[2]).strip("'"))
                if (surffile_orig[0:2] == './'):
                  surffile_orig = orig_dir+'/'+surffile_orig[2:]
                surffile_new = ens_dir+'/surfdata_'+gst[1:]+'.nc'
                os.system('cp '+surffile_orig+' '+surffile_new)
                os.system('nccopy -3 '+surffile_new+' '+surffile_new+'_tmp')
                os.system('mv '+surffile_new+'_tmp '+surffile_new)
                myoutput.write(" fsurdat = '"+surffile_new+"'\n")
                surffile = ens_dir+'/surfdata_'+gst[1:]+'.nc'
            elif ('finidat = ' in s and self.has_finidat):
                finidat_file_path = os.path.abspath(self.runroot)+'/UQ/'+self.dependcase+'/g'+gst[1:]
                finidat_file_name = self.finidat.split('/')[-1]
                #finidat_file_orig = self.finidat
                finidat_file_new  = finidat_file_path+'/'+finidat_file_name 
                #if ('ad_spinup' in self.dependcase): 
                #        os.system('python adjust_restart.py --rundir '+finidat_file_path+' --casename '+ \
                #            self.dependcase)
                #os.system('cp '+finidat_file_orig+' '+finidat_file_new)
                myoutput.write(" finidat = '"+finidat_file_new+"'\n")
                #Make any requested restart modifications
                for key in self.case_options.keys():
                    if ('restart_' in key):
                        var   = key[8:]
                        value = self.case_options[key]
                        ncval = self.getncvar(finidat_file_new, var)
                        if ('*' in value):
                            value = value*ncval
                        if ('+' in value):
                            value = value+ncval
                        self.putncvar(finidat_file_new, var, value)
            elif ('logfile =' in s):
                #Get the current date and time
                now = datetime.datetime.now()
                #Format the date and time in %y%m%d-%H%M%S format
                date_string = now.strftime("%y%m%d-%H%M%S")
                myoutput.write(s.replace('`date +%y%m%d-%H%M%S`',date_string))
            else:
                s_out = s.replace(orig_dir, ens_dir)
                if orig_dir_real != orig_dir:
                    s_out = s_out.replace(orig_dir_real, ens_dir)
                myoutput.write(s_out)
        myoutput.close()
        myinput.close()
        os.system(' mv '+ens_dir+'/'+f+'.tmp '+ens_dir+'/'+f)

  pnum = 0
  CNP_parms = ['ks_sorption', 'r_desorp', 'r_weather', 'r_adsorp', 'k_s1_biochem', 'smax', 'k_s3_biochem', \
             'r_occlude', 'k_s4_biochem', 'k_s2_biochem']

  fates_seed_zeroed=[False,False]
  pnum=0
  # Tianyi added for 1 parameter ensemble
  if self.samples.ndim > 1:
      parm_values = self.samples[:,ens_num-1]
  else:
      parm_values = np.array([self.samples[ens_num-1]])
      print("Param values is: ")
      print(parm_values)
      
  parm_indices = self.ensemble_pfts
  for p in self.ensemble_parms:
    if ('INI' in p):
      if ('BGC' in self.casename):
         scalevars = ['soil3c_vr','soil3n_vr','soil3p_vr']
      else:
         scalevars = ['soil4c_vr','soil4n_vr','soil4p_vr']
      sumvars = ['totsomc','totsomp','totcolc','totcoln','totcolp']
      for v in scalevars:
         myvar = self.getncvar(finidat_file_new, v)
         myvar = parm_values[pnum] * myvar
         ierr = self.putncvar(finidat_file_new, v, myvar)
    elif (p == 'MONTHLY_LAI' or p == 'ORGANIC' or p == 'PCT_SAND' or p == 'PCT_CLAY'):
      myfile = surffile
      param = self.getncvar(myfile, p)
      param[:] = parm_values[pnum]
      ierr = self.putncvar(myfile, p, param)
    elif (p != 'co2'):
      if (p in CNP_parms):
         myfile= CNPfile
      elif ('fates' in p):
         myfile = fates_paramfile
      else:
         myfile = pftfile
      param = self.getncvar(myfile,p)
      if (('fates_prt' in p and 'stoich' in p) or ('fates_turnover' in p and 'retrans' in p)):
        #this is a 2D parameter.
         param[parm_indices[pnum] % 12 , parm_indices[pnum] / 12] = parm_values[pnum]
         param[parm_indices[pnum] % 12 , parm_indices[pnum] / 12] = parm_values[pnum]
      elif ('fates_hydr_p50_node' in p or 'fates_hydr_avuln_node' in p or 'fates_hydr_kmax_node' in p or \
            'fates_hydr_pitlp_node' in p or 'fates_hydr_thetas_node' in p):
         param[parm_indices[pnum] / 12 , parm_indices[pnum] % 12] = parm_values[pnum]
         param[parm_indices[pnum] / 12 , parm_indices[pnum] % 12] = parm_values[pnum]
      elif ('fates_leaf_long' in p or 'fates_leaf_vcmax25top' in p):
         param[0,parm_indices[pnum]] = parm_values[pnum]
      #elif (p == 'fates_seed_alloc'):
      #    if (not fates_seed_zeroed[0]):
      #       param[:]=0.
      #       fates_seed_zeroed[0]=True
      #    param[parm_indices[pnum]] = parm_values[pnum]
      #elif (p == 'fates_seed_alloc_mature'):
      #    if (not fates_seed_zeroed[1]):
      #       param[:]=0.
      #       fates_seed_zeroed[1]=True
      #    param[parm_indices[pnum]] = parm_values[pnum]             
      elif (p == 'dayl_scaling' or p == 'vcmaxse'):
        os.system('ncap2 -O -s "'+p+' = flnr" '+myfile+' '+myfile)
        print('Creting netcdf variable for '+p)
        param = self.getncvar(myfile,'flnr')
        param[:] = parm_values[pnum]
      elif (p == 'psi50' or p == 'kmax'):
        param[:,parm_indices[pnum]] = parm_values[pnum]
      elif (parm_indices[pnum] > 0):
         param[parm_indices[pnum]] = parm_values[pnum]
      elif (parm_indices[pnum] == 0):
         try:
           param[:] = parm_values[pnum]
         except:
           param = parm_values[pnum]
      ierr = self.putncvar(myfile, p, param, addvar=True)
      #if ('fr_flig' in p):
      #   param=self.getncvar(myfile, 'fr_fcel')
      #   param[parm_indices[pnum]]=1.0-parm_values[pnum]-parm_values[pnum-1]
      #   ierr = self.putncvar(myfile, 'fr_fcel', param)
    pnum = pnum+1

  #ensure FATES seed allocation paramters sum to one
  #if (fates_seed_zeroed[0]):
  #  param = self.getncvar(myfile,'fates_seed_alloc')
  #  param2 = self.getncvar(myfile,'fates_seed_alloc_mature')
  #  for i in range(0,12):
  #    if (param[i] + param2[i] > 1.0):
  #      sumparam= param[i]+param2[i]
  #      param[i]  = param[i]/sumparam
  #      param2[i] = param2[i]/sumparam
  #  ierr = self.putncvar(myfile, 'fates_seed_alloc', param)      
  #  ierr = self.putncvar(myfile, 'fates_seed_alloc_mature', param2)
  if getattr(self, 'branch_manifest', None):
      stage_branch_member(self, ens_num, ens_dir)
  verify_member_sidecar(self, ens_num, ens_dir, write=True)

def plot_ensemble(self, myvar, percentiles=[1, 5, 25, 50, 75, 95, 99], factor=1, plot_param=False):
    UQ_output = './UQ_output/' + self.casename + '/ensemble'
    os.makedirs(UQ_output, exist_ok=True)  # Ensures the directory exists
    """
    Plots percentiles (99th, 95th, 75th, 50th, 25th, 5th, and 1st) for ensemble data.
    
    Parameters:
        data (numpy.ndarray): 2D array of ensemble data (shape: [ensemble_size, num_time_steps]).
        x_axis (list or numpy.ndarray): x-axis values (e.g., time).
        output_file (str): Path to save the plot.
    """
    # Percentiles to calculate
    data=self.output[myvar].transpose()
    print("var plot shape ", data.shape)
    # Calculate percentiles along the ensemble axis
    if getattr(self, 'postproc_freq', None) ==  "hourly":
        # calculate daily average
        data_daily = data.reshape((data.shape[0],24,-1),order='F')
        data_daily = np.nanmean(data_daily, axis=1)
        print("daily data shape is ", data_daily.shape)
        percentile_values = np.nanpercentile(data_daily, percentiles, axis=0)
    else:   
        percentile_values = np.nanpercentile(data, percentiles, axis=0)

    # Define line styles for each percentile
    # (Use the same style for matching pairs: 1/99, 5/95, 25/75, and make 50 bold)
    line_styles = {
        1:  {'linestyle': '--', 'color': 'black',  'linewidth': 1},
        99: {'linestyle': '--', 'color': 'black',  'linewidth': 1},
        5:  {'linestyle': '-.', 'color': 'black', 'linewidth': 1},
        95: {'linestyle': '-.', 'color': 'black', 'linewidth': 1},
        25: {'linestyle': ':',  'color': 'black','linewidth': 1},
        75: {'linestyle': ':',  'color': 'black','linewidth': 1},
        50: {'linestyle': '-',  'color': 'black',   'linewidth': 1.5},  # Bold line
    }

    # Choose x-axis: months if postproc_freq is monthly, else use taxis as is
    if getattr(self, 'postproc_freq', None) == 'monthly':
        months = np.arange(1, len(self.output['taxis']) + 1)
        x_axis = months
        x_label = "Month"
        figsize = (10,6)
    elif getattr(self, 'postproc_freq', None) ==  "hourly":
        x_axis = self.output['taxis'][::24]
        x_label = "Time Step daily mean"
        figsize = (20,6)
    else:
        x_axis = self.output['taxis']
        x_label = "Time Step"
        figsize = (20,6)

    y_label = myvar
    # Plot each percentile
    plt.figure(figsize=figsize)
    for i, p in enumerate(percentiles):
        style = line_styles[p]
        plt.plot(x_axis,
                 percentile_values[i, :],
                 linestyle=style['linestyle'],
                 color=style['color'],
                 linewidth=style['linewidth'],
                 label=f'{p}th Percentile', alpha=0.5)

    # Add labels and legend
    plt.xlabel(x_label)
    plt.ylabel(y_label)
    plt.title("Ensemble Percentiles")
    plt.legend()
    plt.grid(True)

    # Save the plot
    plt.tight_layout()
    plt.savefig(UQ_output+f'/{myvar}_percentiles.png', bbox_inches='tight')
    plt.close()

    if plot_param:
        
        # plot parameters
        print(f"Plot {self.samples.shape[0]} parameters and {self.samples.shape[1]} ensembles")
        fontsize=6
        plt.rc('font', size=fontsize)          # Default text size
        plt.rc('axes', titlesize=fontsize)     # Fontsize of the axes title
        plt.rc('axes', labelsize=fontsize)     # Fontsize of the x and y labels
        plt.rc('xtick', labelsize=fontsize)    # Fontsize of the x-tick labels
        plt.rc('ytick', labelsize=fontsize)    # Fontsize of the y-tick labels
        plt.rc('legend', fontsize=fontsize)    # Legend fontsize
        plt.rc('figure', titlesize=fontsize)
        
        fig, ax = plt.subplots(1,self.samples.shape[0],figsize=(self.samples.shape[0],3))
        for i in range(self.samples.shape[0]):
            print("Plot ", self.ensemble_parms[i])
            print(f"Max is {self.ensemble_pmax[i]:.5f}, Min is {self.ensemble_pmin[i]:.5f}\n")
            ax[i].plot(np.ones(self.samples.shape[1]),
                    self.samples[i,:],
                    marker='o',linestyle="None",color='red',
                    markersize=1.5, alpha=0.3)
            ax[i].axhline(y=self.ensemble_pmax[i], color='b', linestyle='-')
            ax[i].axhline(y=self.ensemble_pmin[i], color='b', linestyle='-')
            ax[i].grid()
            ax[i].set_title(self.ensemble_parms[i])
        plt.tight_layout()
        fig.savefig(UQ_output+f'/parameter_ens.png', bbox_inches='tight', dpi=600)
        plt.close(fig)
### END ###
