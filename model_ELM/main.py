import socket, os, sys, csv, time, math, numpy
import glob, re, subprocess
import pickle
from .makepointdata import makepointdata
from .set_histvars import *
from .ensemble import *
from .get_fluxnet_obs import *
from .surrogate_NN import *
from .run_GSA import *
from .MCMC import *
from .netcdf4_functions import *
from datetime import datetime
import xarray as xr

def smart_loadtxt(filename):
    # Try comma first, then whitespace
    with open(filename) as f:
        first_line = f.readline()
    if ',' in first_line:
        return np.loadtxt(filename, delimiter=',')
    else:
        return np.loadtxt(filename)

class ELMcase():
  def __init__(self,caseid='',compset='ICBELMBC',suffix='',site='',sitegroup='AmeriFlux', \
            res='',tstep=1,np=1,nyears=1,startyear=-1, machine='', queue='', project = '',\
            exeroot='', modelroot='', runroot='',caseroot='',inputdata='', \
            region_name='', lat_bounds=[-90,90],lon_bounds=[-180,180], \
            point_list=[], namelist_options=[],casename='',mpilib='', olmtdir='', olmtcondaenv=''):

      if (casename != ''):
        #get case information from pre-existing pkl file:
        print('Loading '+casename + ' from ', str(olmtdir))
        #Load case object
        case_file=open(str(olmtdir)+'/pklfiles/'+casename+'.pkl','rb')
        myinstance=pickle.load(case_file)
        for k in myinstance.__dict__.keys():
          setattr(self, k, getattr(myinstance, k))
      else:
        self.model_name='elm'
        self.modelroot=modelroot
        self.inputdata_path = inputdata
        self.runroot=runroot
        self.caseroot=caseroot
        self.exeroot=exeroot
        if olmtdir == '':
            self.OLMTdir = os.getcwd()+'/..'
        else:
            self.OLMTdir = olmtdir
        # Tianyi Hu added conda env
        self.OLMT_condaenv = olmtcondaenv
        #Set default resolution (site or regional)
        self.site=site
        if (res == ''):
          if (site == ''):
              self.res='r05_r05'
              #Defined rectangular region
          else:
              self.res='ELM_USRDAT'
        else:
          self.res=res
        self.point_list = point_list
        self.region = 'region'
        if (region_name != ''):
          self.region = region_name
        self.lat_bounds=numpy.array(lat_bounds)
        self.lon_bounds=numpy.array(lon_bounds)
        self.sitegroup=sitegroup
        #Set the default case id prefix to the current date
        if (caseid == ''):
          current_date = datetime.now()
          # Format the date as YYYYMMDD
          self.caseid = current_date.strftime('%Y%m%d')
        else:
          self.caseid = caseid
        self.queue=queue
        self.project=project
        self.get_machine(machine=machine)
        self.compiler=''
        self.pio_version=2
        self.compset=compset
        self.case_suffix=suffix   #used for ad_spinup and trans
        #Custom surface/domain info
        self.surffile = ''
        self.use1kmsurf = False
        self.pftdynfile = ''
        self.paramfile = ''
        self.fates_paramfile = ''
        self.nopftdyn=False
        self.domainfile = ''
        self.run_n = nyears
        if (startyear == -1):
          if '1850' in self.compset:
              self.startyear=1
          elif '20TR' in self.compset or 'trans' in suffix:
              self.startyear=1850
          else:
              self.startyear=2000
        else:
           self.startyear=startyear
        #Number of processors
        self.np = np
        #Timestep in hours
        self.tstep = tstep
        self.has_finidat = False
        self.cppdefs=''
        self.humhol=False
        self.srcmods=''
        self.output={}
        self.obs={}
        self.obs_err={}
        self.surrogate={}
        self.postproc_vars=[]
        self.postproc_startyear=-1
        self.postproc_endyear=9999
        self.namelist_options=namelist_options
        self.mpilib=''
        # Standalone EFC sidecar (not user_nl_elm). Default OFF, no file required.
        self.use_efc_lignin = False
        self.efc_lignin_file = ''

  def setup_ensemble(self, sampletype='monte_carlo',parm_list='', ensemble_file='', \
          np_ensemble=64, nsamples=100, obs={}, obs_err={}):
    read_parm_list(self, parm_list=parm_list)
    if (ensemble_file == ''):
      create_samples(self, sampletype=sampletype, parm_list=parm_list,nsamples=nsamples)
    else:
      self.ensemble_file = ensemble_file
      self.samples = np.transpose(smart_loadtxt(ensemble_file))
      self.nsamples = nsamples #np.shape(self.samples)[1]
    self.np_ensemble=np_ensemble
    create_ensemble_script(self)
    #Variables for surrogate model
    self.pscaler={}
    self.yscaler={}
    self.obs=obs
    self.obs_err=obs_err

  def get_machine(self,machine=''):
    if (machine == ''):
      hostname = socket.gethostname()
      if ('baseline' in hostname):
        self.machine = 'cades-baseline'
    else:
      self.machine=machine
    self.noslurm=False
    if ('linux' in self.machine or 'ubuntu' in self.machine or 'docker' in self.machine):
        self.noslurm=True
    if self.queue == '':
        self.queue='batch'
    # Phase 03B-B: prepare-only mode (create/configure/build/write scripts+pkl,
    # but do NOT submit any scheduler job). Default False preserves behavior.
    self.prepare_only=False
    # Phase 03B-B: optional external startup finidat initialization metadata.
    # When set, this case initializes RUN_TYPE=startup from an externally
    # supplied ELM restart, independent of any OLMT spinup dependency.
    self.external_finidat=''          # path to external ELM restart (startup finidat)
    self.external_finidat_sha256=''   # recorded checksum of the external restart

  def get_model_directories(self):
    if (not os.path.exists(self.modelroot)):
      print('Error:  Model root '+self.modelroot+' does not exist.')
      sys.exit(1)
    #if (not os.path.exists(self.inputdata_path)):
    #  print('Error:  Input data directory '+self.inputdata_path+' does not exist.')
    #  sys.exit(1)
    if (not os.path.exists(self.runroot)):
      print('Error: Run root '+self.runroot+' does not exist.')
      sys.exit(1)
    if (not os.path.exists(self.caseroot)):
      print('Error: Run root '+self.caseroot+' does not exist.')
      sys.exit(1)  
    #if (not os.path.exists(self.exeroot)):
    #  print('No exeroot specified.  Setting to: '+self.runroot+'
    print('Model root directory: '+self.modelroot)
    if (self.inputdata_path != ''):
      print('Input data directory: '+self.inputdata_path)
    print('Run root directory:   '+self.runroot)
    print('Case root directory:  '+self.caseroot)

  def get_forcing(self,metdir='',mettype='',spinup_cycle=5):
    #Get the forcing type and directory
    if (metdir == ''):
        if (self.site != '' and (mettype == '' or mettype == 'site')):
          #Assume the user wants to use site data and set default path
          self.forcing='site'
          self.metdir = self.inputdata_path+'/atm/datm7/CLM1PT_data/1x1pt_'+self.site
        elif (mettype == 'gswp3-daymet4'):
          print('Setting met type to gswp3-daymet4')
          self.forcing='gswp3-daymet4'
          self.metdir='/gpfs/wolf2/cades/cli185/proj-shared/zdr/Daymet_GSWP3_4KM_TESSFA'
        elif ('era5-daymet' in mettype):
          print('Setting met type to era5-daymet4')
          self.forcing = 'era5-daymet4'
          self.metdir = '/gpfs/wolf2/cades/cli185/proj-shared/zdr/Daymet_ERA5_TESSFA2'
        elif (mettype != ''):
          #Met type specified but not metdir.  Get location from metinfo.txt
          self.forcing=mettype
          metinfo = open(self.OLMTdir+'/metinfo.txt','r')
          for s in metinfo:
              if s.split(':')[0] == mettype:
                  self.metdir = self.inputdata_path+'/'+s.split(':')[1].strip()
          metinfo.close()
        else:
          #No site, mettype or metdir specified.  Default to GSWP3
          print('No site, mettype or metdir specified.  Defaulting to GSWP3')
          self.forcing='gswp3'
          self.metdir = self.inputdata_path+'/atm/datm7/atm_forcing.datm7.GSWP3.0.5d.v2.c180716'
        if (self.is_bypass() and not 'site' in self.forcing):
            self.metdir = self.metdir+'/cpl_bypass_full'
    else:
        #Met data directory provided.  Get met type.
        if (self.site != '' and mettype == ''):
            self.forcing='site'
        else:
            self.forcing=mettype
            if mettype == '':
              print('Error: When specifying metdir, Must also specify met type (e.g. gswp3)')
              sys.exit(1)
        self.metdir = metdir
        if self.forcing == 'site':
            
            #self.metdir = metdir+'/1x1pt_'+self.site
            # Tanyi modified to correctly read met data
            self.metdir = metdir+'/1x1pt_'+self.site+'/CLM1PT_data'
    self.get_metdata_year_range(spinup_cycle)

  def is_bypass(self):
    #Determine whether this is a coupler bypass case from compset name
    if ('CBCN' in self.compset or 'ICB' in self.compset or 'CLM45CB' in self.compset):
      return True
    else:
      return False

  def get_namelist_variable(self,vname):
    #Get the default namelist variable from case directory
    #Must be done AFTER the case.setup
    nfile = open(self.casedir+'/Buildconf/elmconf/lnd_in')
    for line in nfile:
        if (vname in line):
            value = line.split('=')[1]
    return value[:-1]   #avoid new line character

  def modify_ncinput_file(self, param_file_path, parameters, file_description="parameter"):
    """
    Modify parameters in a NetCDF parameter file.
    """
    import netCDF4
    from datetime import datetime
    with netCDF4.Dataset(param_file_path, 'a') as nc:
        for key, value in parameters.items():
            if key in nc.variables:
                # Parameter exists - modify it
                print(f"Modifying existing {file_description}: {key}")
                
                # Check dimensions of the variable
                var = nc.variables[key]
                var_dims = var.dimensions  
                var_shape = var.shape

                if isinstance(value, list):
                    # Handle list: indices and values
                    if len(value) % 2 != 0:
                        print(f"Warning: {key} list has odd length, ignoring last element")
                    # Check if first index is -1 (set all indices)
                    if len(value) >= 2 and int(value[0]) == -1:
                        if len(value) > 2:
                            print(f"Error: {key} has index -1 but more than 2 values in list. Use [-1, value] only.")
                            continue
                        # Set all indices to the same value
                        all_value = value[1]
                        print(f"  Setting all indices = {all_value}")
                        nc.variables[key][...] = all_value
                    else:
                        # Check if variable is 2D
                        if len(var_shape) == 2:
                            # 2D parameter: expect pairs of [index1, index2, value]
                            if len(value) % 3 != 0:
                                print(f"Error: {key} is 2D but values not in groups of 3 [index1, index2, value]")
                                continue
                            for i in range(0, len(value), 3):
                                if i + 2 >= len(value):
                                    break
                                idx1 = int(value[i])
                                idx2 = int(value[i+1]) 
                                param_value = value[i+2]
                                if idx1 < 0 or idx2 < 0:
                                    print(f"Error: {key} has negative indices [{idx1}, {idx2}]. Use -1 only to set all.")
                                    continue
                                if idx1 >= var_shape[0] or idx2 >= var_shape[1]:
                                    print(f"Error: {key} indices [{idx1}, {idx2}] exceed dimensions {var_shape}")
                                    continue
                                print(f"  Setting [{idx1}, {idx2}] = {param_value}")
                                nc.variables[key][idx1, idx2] = param_value
                        elif len(var_shape) == 1 or file_description == "surface data":
                            # 1D parameter: expect pairs of [index, value]
                            for i in range(0, len(value)-1, 2):
                                idx = int(value[i])
                                param_value = value[i+1]
                                if key == 'MONTHLY_LAI':
                                    print(idx, param_value)
                                    # Special handling for MONTHLY_LAI (set to same LAI for all months for a PFT)
                                    nc.variables[key][:,idx,...] = param_value
                                elif (key == 'PCT_NAT_PFT'):
                                    # Special handling for PCT_NAT_PFT (set PFTs manually)
                                    nc.variables[key][idx,...] = param_value  
                                else:
                                  if idx < 0:
                                    print(f"Error: {key} has negative index {idx}. Use -1 only to set all.")
                                    continue
                                  if idx >= var_shape[0]:
                                    print(f"Error: {key} index {idx} exceeds dimension {var_shape[0]}")
                                    continue
                                  nc.variables[key][idx] = param_value
                                print(f"  Setting index {idx} = {param_value}")
                        else:
                            print(f"Error: {key} has {len(var_shape)}D shape - only 1D and 2D parameters supported")
                            continue
                else:
                    # Scalar value - set all elements
                    nc.variables[key][...] = value
            else:
                # Parameter doesn't exist - create it
                print(f"Creating new {file_description}: {key}")
                if isinstance(value, list):
                    print(f"Warning: Cannot create new parameter {key} with index-specific values. Use scalar for new parameters.")
                    continue
                dtype = 'f4' if isinstance(value, float) else 'i4'  
                nc.createVariable(key, dtype, ())
                nc.variables[key][...] = value
        
        # Add metadata about original filename and modifications
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Update global attributes
        nc.setncattr(f'original_{file_description.replace(" ", "_")}_file', 
                    getattr(self, 'paramfile' if 'parameter' in file_description else 'fates_paramfile', 'unknown'))
        nc.setncattr('modified_by_OLMT', timestamp)
        nc.setncattr('case_name', getattr(self, 'casename', 'unknown'))
        
        modified_params = ', '.join(parameters.keys())
        nc.setncattr(f'modified_{file_description.replace(" ", "_")}s', modified_params)
        
        # Update or add history attribute
        original_file = getattr(self, 'paramfile' if 'parameter' in file_description else 'fates_paramfile', 'unknown')
        history_entry = f"{timestamp}: Modified {file_description}s by OLMT from {original_file}"
        if hasattr(nc, 'history'):
            nc.setncattr('history', nc.getncattr('history') + '\n' + history_entry)
        else:
            nc.setncattr('history', history_entry)

  def set_param_file(self):
    #set the ELM parameter file
    if (self.paramfile == ''):
      #Get parameter filename from case directory
      self.paramfile = self.get_namelist_variable('paramfile')
    print('Parameter file: '+self.paramfile)
    #Copy the parameter file to the temp directory 
    os.system('cp '+self.paramfile+' '+self.OLMTdir+'/temp/clm_params.nc')

    if hasattr(self, 'add_parameter') and self.add_parameter:
        param_path = self.OLMTdir + '/temp/clm_params.nc'
        self.modify_ncinput_file(param_path, self.add_parameter, "parameter")

  def set_CNP_param_file(self,filename=''):
    if (filename == ''):
        self.CNPparm_file = self.get_namelist_variable('fsoilordercon')
    else:
        self.CNPparm_file = filename
    print('Parameter file: '+self.CNPparm_file)
    os.system('cp '+self.CNPparm_file+' '+self.OLMTdir+'/temp/CNP_parameters.nc')

  def set_fates_param_file(self):
    if (self.fates_paramfile == ''):
        self.fates_paramfile = self.get_namelist_variable('fates_paramfile')
    print('FATES parameter file : '+self.fates_paramfile)
    os.system('cp '+self.fates_paramfile+' '+self.OLMTdir+'/temp/fates_paramfile.nc')
    if (self.fates_pft >= 0):
        print('Extracting PFT '+str(self.fates_pft))
        if (self.pft_duplicates > 1):
            fname_list=[]
            print('Duplicating '+str(self.pft_duplicates)+' times.')
            for pf in range(0,self.pft_duplicates):
                fname = self.OLMTdir+'/temp/fates_paramfile_'+str(pf)+'.nc'
                os.system('ncks -O -d fates_pft,'+str(self.fates_pft)+','+str(self.fates_pft)+' ' \
                        +self.OLMTdir+'/temp/fates_paramfile.nc'+' -o '+fname)
                fname_list.append(fname)
            # Open and concatenate along the 'fates_pft' dimension
            datasets = [xr.open_dataset(f, decode_timedelta=False) for f in fname_list]
            # Find variables that have 'fates_pft' as a dimension
            vars_with_fpft = [var for var in datasets[0].data_vars if 'fates_pft' in datasets[0][var].dims]
            # Subset only those vars
            datasets_trimmed = [ds[vars_with_fpft] for ds in datasets]
            ds_concat = xr.concat(datasets_trimmed, dim='fates_pft')
            # Add back the rest of the variables (those without 'fates_pft')
            vars_wo_fpft = [var for var in datasets[0].data_vars if 'fates_pft' not in datasets[0][var].dims]
            for var in vars_wo_fpft:
                ds_concat[var] = datasets[0][var]  # Use first file's value
            ds_concat.to_netcdf(self.OLMTdir+'/temp/fates_paramfile.nc', mode='w')
            # Close datasets to free memory
            for ds in datasets:
                ds.close()
            ds_concat.close()
            # Clean up temporary files
            for fname in fname_list:
                os.remove(fname)
        else:
            os.system('ncks -O -d fates_pft,'+str(self.fates_pft)+','+str(self.fates_pft)+' '+ \
                self.OLMTdir+'/temp/fates_paramfile.nc -o '+self.OLMTdir+'/temp/fates_paramfile.nc')

    # Apply FATES parameter modifications
    if hasattr(self, 'add_fates_parameter') and self.add_fates_parameter:
        fates_param_path = self.OLMTdir + '/temp/fates_paramfile.nc'
        self.modify_ncinput_file(fates_param_path, self.add_fates_parameter, "FATES parameter")

  def set_finidat_file(self, finidat_case='', finidat_year=0, finidat=''):
      if (finidat_case != ''):
        self.finidat_yst = str(10000+finidat_year)[1:]
        self.finidat = self.runroot+'/'+finidat_case+'/run/'+ \
          finidat_case+'.elm.r.'+self.finidat_yst+'-01-01-00000.nc'
        self.finidat_year = finidat_year
      elif (finidat != ''):
        self.finidat = finidat
        # Parse the 4-digit year from the standard ELM restart filename
        # (...elm.r.YYYY-MM-DD-SSSSS.nc). Fall back to the passed finidat_year.
        try:
            self.finidat_year = int(finidat[-19:-15])
        except (ValueError, IndexError):
            self.finidat_year = finidat_year
        # Derive finidat_yst from the PARSED year (previously used the unset
        # parameter default, producing an incorrect RUN_REFDATE for explicit files).
        self.finidat_yst = str(10000+self.finidat_year)[1:]
      self.has_finidat=True

#-----------------------------------------------------------------------------------------
  def set_external_startup_finidat(self, finidat, start_year=0, min_levels=10):
      """Configure this case to initialize RUN_TYPE=startup from an externally
      supplied ELM restart file, independent of any OLMT spinup dependency.

      - Validates the external file: exists; readable NetCDF; filename encodes a
        parseable YYYY-MM-DD date; the current workflow supports only a
        January-1 restart; and the restart has at least `min_levels` vertical
        levels (default 10, enforced for the ABBY vertical-soil-carbon case).
      - If `start_year` is given, it MUST agree with the restart's filename year.
      - Records the file path and SHA256 of the UNMODIFIED original.
      - Sets self.finidat / startyear so RUN_STARTDATE and the effective ELM
        namelist finidat reference the external restart.
      - Never modifies the external file. Does NOT set RUN_REFCASE/REFDATE/REFTOD
        and does NOT stage coupler/DATM restarts or rpointer files (that is a
        branch restart, which this feature deliberately avoids).
      """
      import hashlib, re
      if (not os.path.isfile(finidat)):
          print('Error: external finidat does not exist: '+finidat)
          sys.exit(1)
      # Validate the ELM restart filename date stamp: ...elm.r.YYYY-MM-DD-SSSSS.nc
      m = re.search(r'\.elm\.r\.(\d{4})-(\d{2})-(\d{2})-(\d{5})\.nc$',
                    os.path.basename(finidat))
      if (not m):
          print('Error: external finidat name does not match the expected ELM '
                'restart pattern <case>.elm.r.YYYY-MM-DD-SSSSS.nc: '+finidat)
          sys.exit(1)
      fyear, fmon, fday = int(m.group(1)), int(m.group(2)), int(m.group(3))
      # Current startup workflow supports only a January-1 restart boundary.
      if (fmon != 1 or fday != 1):
          print('Error: external finidat date %04d-%02d-%02d is not supported; '
                'only a January-1 (YYYY-01-01) restart is allowed in this '
                'workflow.' % (fyear, fmon, fday))
          sys.exit(1)
      # Reject a start_year that disagrees with the restart's year.
      if (start_year and int(start_year) > 0 and int(start_year) != fyear):
          print('Error: configured start_year (%d) disagrees with the external '
                'restart year (%d).' % (int(start_year), fyear))
          sys.exit(1)
      # Readability + MANDATORY vertical-dimension check via netCDF4 (no write).
      try:
          from netCDF4 import Dataset
          ds = Dataset(finidat, 'r')
          nlev = None
          for cand in ('levgrnd', 'levtot', 'levdcmp'):
              if cand in ds.dimensions:
                  nlev = len(ds.dimensions[cand]); break
          ds.close()
      except Exception as exc:
          print('Error: external finidat is not a readable NetCDF restart: '+str(exc))
          sys.exit(1)
      if (nlev is None):
          print('Error: external finidat has no recognized vertical dimension '
                '(levgrnd/levtot/levdcmp); cannot validate.')
          sys.exit(1)
      if (nlev < int(min_levels)):
          print('Error: external finidat vertical levels (%d) < required %d'
                % (nlev, int(min_levels)))
          sys.exit(1)
      # Record provenance (checksum of the untouched original).
      h = hashlib.sha256()
      with open(finidat, 'rb') as fh:
          for block in iter(lambda: fh.read(1 << 20), b''):
              h.update(block)
      self.external_finidat = os.path.abspath(finidat)
      self.external_finidat_sha256 = h.hexdigest()
      # Configure startup-from-finidat (reuse the explicit-file path).
      self.set_finidat_file(finidat=self.external_finidat)
      self.startyear = fyear
      print('External startup finidat set: '+self.external_finidat)
      print('  sha256: '+self.external_finidat_sha256)
      print('  vertical levels: '+str(nlev))
      print('  RUN_STARTDATE year: '+str(self.startyear))

#-----------------------------------------------------------------------------------------
  def prepare_case(self, multisite_script=''):
      """Prepare-only finalization: write the case pickle (required by
      postprocessing/surrogate workflows) without submitting any scheduler job.
      The Slurm script is generated separately by create_multisite_script().
      Returns 0 (no job id)."""
      self.create_pkl(outdir=self.casedir)
      self.create_pkl(outdir=self.OLMTdir+'/pklfiles')
      print('Prepare-only: wrote pickle for '+self.casename+' (no job submitted)')
      if (multisite_script != ''):
          print('Prepare-only: Slurm script ready at '+str(multisite_script))
      os.chdir(self.OLMTdir)
      return 0

#-----------------------------------------------------------------------------------------
  def create_case(self, machine='',casename='', remove=False, walltime="24:00:00"):
    if (casename == ''):
      #construct default casename
      if (self.site == ''):
        self.casename = self.caseid+'_'+self.region+'_'+self.compset
      else:
        self.casename = self.caseid+'_'+self.site+"_"+self.compset
      self.casename = '_'.join(filter(None,[self.casename,self.case_suffix]))
    else:
        self.casename = casename
    self.casedir = os.path.abspath(self.caseroot+'/'+self.casename)
    #TODO - replace with a prompt that automacially deletes after 10 seconds
    if (os.path.exists(self.casedir)):
      # Prepare-only must be non-interactive and non-destructive: reject an
      # unexpected pre-existing case rather than prompting or deleting it.
      if (getattr(self, 'prepare_only', False) and not remove):
        print('Error: --prepare-only found an existing case directory and will '
              'not prompt or delete it: '+self.casedir)
        print('       Remove or rename it manually before preparing. Aborting.')
        sys.exit(1)
      if (not remove):
        print('Warning:  Case directory exists')
        var = input('proceed (p), remove old (r), or exit (x)? ')
        if var[0] == 'r':
          os.system('rm -rf '+self.casedir)
        if var[0] == 'x':
          sys.exit(1)
      else:
        print('Removing old case directory: '+self.casedir)
        os.system('rm -rf '+self.casedir)    
    print("CASE directory is: "+self.casedir)
    #create the case
    #walltime=24
    # timestr=str(int(float(walltime)))+':'+str(int((float(walltime)- \
    #                                  int(float(walltime)))*60))+':00'
    timestr=walltime
    self.case_walltime = walltime
    #IF the resolution is user defined (site), we will first create a case with 
    #original resolution to get them correct domain, surface and land use files.
    cmd = './create_newcase --case '+self.casedir+' --mach '+self.machine+' --compset '+ \
           self.compset+' --res '+self.res+' --walltime '+timestr+' --handle-preexisting-dirs u' 
    if (self.project != ''):
      cmd = cmd+' --project '+self.project
    if (self.compiler != ''):
      cmd = cmd+' --compiler '+self.compiler
    if (self.mpilib != ''):
      cmd = cmd+' --mpilib '+self.mpilib
    if (self.queue != ''):
      cmd = cmd+' --queue '+self.queue
    #ADD MPILIB OPTION HERE
    cmd = cmd+' > '+self.OLMTdir+'/create_newcase.log'
    os.chdir(self.modelroot+'/cime/scripts')
    print(cmd)
    result = subprocess.run(cmd, stdout=subprocess.PIPE, \
            stderr=subprocess.PIPE, text=True, shell=True)
    if (result.returncode > 0):
      print('Error:  Failed to create case.')
      print(result.stderr)
      sys.exit(1)
    os.chdir(self.casedir)
    if (self.inputdata_path == ''):
      self.inputdata_path=self.xmlquery('DIN_LOC_ROOT')
      print('Input directory not specified.')
      print('Setting to machine default: '+self.inputdata_path)
    self.rundir = self.runroot+'/'+self.casename+'/run'
    self.dobuild = False
    if (self.exeroot == ''):
        self.dobuild = True
        self.exeroot = self.runroot+'/'+self.casename+'/bld'

  def setup_domain_surfdata(self,makedomain=False,makesurfdat=False,makepftdyn=False, pft=-1):
     #------Make domain, surface data and pftdyn files ------------------
    os.chdir(self.OLMTdir)
    mysimyr=1850
    surffile=''
    domainfile=''
    pftdynfile=''
    if ('domainfile' in self.case_options.keys()):
        domainfile = self.case_options['domainfile']
        # Tianyi Hu added to assign mask to maskgrid
        mydata = Dataset(domainfile,'r')
        self.mask_grid = mydata['mask'][:].copy()
    elif ('fatmlndfrc' in self.case_options.keys()):
        domainfile = self.case_options['fatmlndfrc']
        # Tianyi Hu added to assign mask to maskgrid
        mydata = Dataset(domainfile,'r')
        self.mask_grid = mydata['mask'][:].copy()
    if ('surffile' in self.case_options.keys()):
        surffile = self.case_options['surffile']
    elif ('fsurdat' in self.case_options.keys()):
        surffile = self.case_options['fsurdat']
    if ('pftdynfile' in self.case_options.keys()):
        pftdynfile = self.case_options['pftdynfile']
    elif ('flanduse_timeseries' in self.case_options.keys()):
        pftdynfile = self.case_options['flanduse_timeseries']
        if pftdynfile == '':
            self.nopftdyn = True
            print('No need for 20th landuse data pft')
    if (domainfile == '' and makedomain):
      print('make domain file from ',self.domain_global)
      self.makepointdata(self.domain_global)
    if (surffile == '' and makesurfdat):
      self.makepointdata(self.surfdata_global, pft=pft)
    if (pftdynfile == '' and makepftdyn and not (self.nopftdyn)):
      self.makepointdata(self.pftdyn_global, pft=pft)
    if (domainfile != ''):
      print('\nDomain file:             '+ domainfile)
    if (surffile != ''):
      print('surface data file:       '+ surffile)  
    if (pftdynfile != ''):
      print('20th landuse data file: '+pftdynfile+"'\n")

  def get_metdata_year_range(self, spinup_cycle):
    #get site year information
    sitedatadir = os.path.abspath(self.inputdata_path+'/lnd/clm2/PTCLM')
    os.chdir(sitedatadir)
    if (self.forcing == 'site'):
      if (self.is_bypass()):
        #Get met data year range from all_hourly file
        mydata = Dataset(self.metdir+'/all_hourly.nc','r')
        self.met_startyear = mydata['start_year'][0]
        self.met_endyear   = mydata['end_year'][0]
        mydata.close()
      else:
        pattern = os.path.join(self.metdir,'????-??.nc')
        matching_files = glob.glob(pattern)
        # Tianyi debug
        print('get met data:')
        print(pattern)
        # print(matching_files)
        # Tianyi debug
        years=[]
        for f in matching_files:
            years.append(int(f.split('/')[-1].split('-')[0]))
        self.met_startyear = min(years)
        self.met_endyear   = max(years)
      #if (self.met_endyear-self.met_startyear+1 > 20):
      #    self.met_endyear_spinup = self.met_startyear+20-1
      #else:
      self.met_endyear_spinup = self.met_startyear + spinup_cycle-1
    else:
        #Assume reanalysis
        self.met_startyear = 1901
        self.met_endyear   = 2014
        if ('daymet' in self.forcing):
            self.met_startyear = 1980
        if ('gfdl' in self.forcing):
            self.met_startyear = 1951
        if ('Qian' in self.forcing):
            self.met_startyear = 1948
        if ('era5' in self.forcing):
            self.met_endyear=2023
        if ('crujra' in self.forcing):
            self.met_endyear=2022
        if ('isimip' in self.forcing):
            self.met_startyear=1951
        #Assume we want a 20-year spinup cycle
        self.met_endyear_spinup = self.met_startyear+20-1
    self.nyears_spinup=self.met_endyear_spinup-self.met_startyear+1
    if (self.run_n == -1):
        #Set the transient run length such that last year is last year of met data
        self.run_n = self.met_endyear-self.startyear+1
    #force run length to be multiple of spinup met data years
    if getattr(self, 'branch_manifest', None) and self.run_n % self.nyears_spinup:
      raise ValueError('branch duration cannot be silently rounded to a forcing cycle')
    if (not 'ICBELM' in self.compset and not self.is_transient_stage()):
      while (self.run_n % self.nyears_spinup != 0):
          self.run_n = self.run_n+1
    if (not self.is_bypass() and not ('phase2' in self.casename)):
        #----------------------------------------------------------------------
        # DATM forcing-year alignment policy (Phase 03B-F3 fix). See
        # compute_met_alignyear() for the policy and rationale.
        #----------------------------------------------------------------------
        self.met_alignyear = self.compute_met_alignyear()
        if self.is_transient_stage():
            self.validate_transient_forcing_alignment()
    elif (not self.is_bypass() and ('phase2') in self.casename):
        self.met_alignyear = self.startyear
        self.met_startyear = self.startyear
    print('\nMet data source: '+self.forcing)
    print('Met data location: '+self.metdir)
    print('Starting met data year: ', self.met_startyear)
    if (self.is_transient_stage() or 'ICBELM' in self.casename):
        print('Ending   met data year: ', self.met_endyear)
    else:
        print('Ending   met data year: ', self.met_endyear_spinup)
    if (not self.is_bypass()):
        print('Met data align year: ', self.met_alignyear)
    # Tianyi Hu added for debug
    print('Simulation starting year: '+str(self.startyear))
    print('Run length (years): '+str(self.run_n)+'\n')

  def is_transient_stage(self):
      """Classify branch spinup by compset, not an incidental case-name word."""
      return ('20TR' in self.compset or
              (not getattr(self, 'branch_manifest', None) and 'trans' in self.casename))

  def compute_met_alignyear(self):
      """Return the DATM stream yearAlign for this case (Phase 03B-F3 policy).

      DATM maps a model year to a data year via (taxmode='cycle'):
          dYear = yearFirst + modulo(mYear - yearAlign, nYears)
      with yearFirst = met_startyear and nYears = number of met years.

      HISTORICAL calendar-matched transient (20TR / 'trans'): we want model
      year Y -> meteorological data year Y. With yearFirst = met_startyear that
      requires yearAlign == met_startyear, INDEPENDENT of the simulation start
      year. The previous 'yearAlign = startyear' behavior broke calendar
      matching whenever the transient started later than met_startyear (e.g. an
      external-finidat transient starting 2019 with met beginning 2018 selected
      2018 forcing for model year 2019 -- see log/03b_f1/f2).

      SPINUP / other cycling cases: preserve the previous default (yearAlign =
      startyear), which is appropriate for deliberate forcing cycling.
      """
      if self.is_transient_stage():
          return self.met_startyear
      # Spinup / other cycling case: preserve previous behavior.
      return self.startyear

  def validate_transient_forcing_alignment(self):
      """Verify that a calendar-matched historical transient will receive the
      intended meteorological year for every model year, using DATM's actual
      cycling formula (taxmode='cycle'):
          dYear = met_startyear + modulo(mYear - met_alignyear, nYears)
      For a calendar-matched transient we require dYear == mYear for every model
      year in [startyear, startyear+run_n-1], i.e. every model year must fall
      within the available met years [met_startyear, met_endyear]. Fails loudly
      (no silent wrap) if calendar-matched forcing cannot be achieved.
      """
      nYears = self.met_endyear - self.met_startyear + 1
      yr0 = int(self.startyear)
      yrN = int(self.startyear) + int(self.run_n) - 1
      mismatches = []
      for mYear in range(yr0, yrN + 1):
          dYear = self.met_startyear + ((mYear - self.met_alignyear) % nYears)
          if (dYear != mYear):
              mismatches.append((mYear, dYear))
      if (mismatches):
          print('ERROR: DATM forcing-year alignment is not calendar-matched for '
                'transient case '+str(self.casename))
          print('  Meteorology years : %d-%d' % (self.met_startyear, self.met_endyear))
          print('  Simulation years  : %d-%d (run_n=%d)' % (yr0, yrN, self.run_n))
          print('  yearAlign computed : %d (yearFirst=%d, yearLast=%d)'
                % (self.met_alignyear, self.met_startyear, self.met_endyear))
          print('  Mismatched (model_year -> forcing_year): '+str(mismatches[:8]))
          if (yr0 < self.met_startyear or yrN > self.met_endyear):
              print('  Cause: requested model years fall outside available met '
                    'data; calendar-matched forcing is impossible with this data.')
          raise SystemExit('ERROR: calendar-matched DATM forcing cannot be '
                           'achieved; refusing to generate a silently misaligned case.')
      print('DATM forcing alignment verified (calendar-matched): model years '
            '%d-%d -> forcing years %d-%d; yearAlign=%d'
            % (yr0, yrN, yr0, yrN, self.met_alignyear))

  def xmlchange(self, variable, value='', append=''):
      os.chdir(self.casedir)
      if (value != ''):
        os.system('./xmlchange '+variable+'='+value)
      elif (append != ''):
        os.system('./xmlchange --append '+variable+'='+append)

  def xmlquery(self, variable):
      result = subprocess.run(['./xmlquery','--value',variable], stdout=subprocess.PIPE)
      return result.stdout.decode('utf-8')

  def setup_case(self):
    os.chdir(self.casedir)
    #env_build
    self.xmlchange('SAVE_TIMING',value='FALSE')
    self.xmlchange('EXEROOT',value=self.exeroot)
    self.xmlchange('PIO_VERSION',value=str(self.pio_version))
    self.xmlchange('MOSART_MODE',value='NULL')
    self.xmlchange('ROF_GRID',value='null')
    #if (self.debug):
    #  self.xmlchange('DEBUG',value='TRUE')
    #-------------- env_run.xml modifications -------------------------
    self.xmlchange('RUNDIR',value=self.rundir)
    self.xmlchange('DIN_LOC_ROOT',value=self.inputdata_path)
    self.xmlchange('DIN_LOC_ROOT_CLMFORC',value=self.inputdata_path+'/atm/datm7/')    
    #define mask and resoultion
    if (self.site != ''):
      self.xmlchange('ELM_USRDAT_NAME',value='1x1pt_'+self.site)
    if ('ad_spinup' in self.casename):
      self.xmlchange('ELM_BLDNML_OPTS',append="'-bgc_spinup on'")
    if ('PHS' in self.compset):
        self.xmlchange('ELM_BLDNML_OPTS',append='-hydrstress')
    #if ('CROP' in self.compset):
    #   self.xmlchange('ELM_BLDNML_OPTS',append='-crop')
    self.xmlchange('RUN_STARTDATE',value=str(self.startyear)+'-01-01')
    #turn off archiving
    self.xmlchange('DOUT_S',value='FALSE')
    #datm options
    if (not self.is_bypass() and not 'default' in self.forcing):
      if (not 'site' in self.forcing):
        self.datm_mode = 'CLMGSWP3v1'   #CLMCRUNCEP
        self.xmlchange('DATM_MODE',value=self.datm_mode)
      else:
        self.xmlchange('DATM_MODE',value='CLM1PT') 
      self.xmlchange('DATM_CLMNCEP_YR_START',value=str(self.met_startyear))
      if ('phase2' in self.casename):
        self.xmlchange('DATM_CLMNCEP_YR_END',value=str(self.met_endyear))
      else:
        if '20TR' in self.compset:
          self.xmlchange('DATM_CLMNCEP_YR_END',value=str(self.met_endyear))
        else:
          self.xmlchange('DATM_CLMNCEP_YR_END',value=str(self.met_endyear_spinup))
    #Change simulation timestep
    if (float(self.tstep) != 0.5):
      self.xmlchange('ATM_NCPL',value=str(int(24/float(self.tstep))))

    if getattr(self, 'branch_manifest', None):
      self.xmlchange('RUN_TYPE',value='branch')
      self.xmlchange('CONTINUE_RUN',value='FALSE')
      self.xmlchange('RUN_REFCASE',value=self.branch_refcase)
      self.xmlchange('RUN_REFDATE',value=self.branch_refdate)
      self.xmlchange('RUN_REFTOD',value='00000')
      self.xmlchange('GET_REFCASE',value='FALSE')
    if (self.has_finidat):
      if (self.external_finidat != ''):
        # External startup-finidat initialization: explicit startup, no CIME
        # branch/reference semantics. Do NOT set RUN_REFDATE (that is only
        # meaningful for reference/branch-style initialization and is preserved
        # for the dependent-finidat path below).
        self.xmlchange('RUN_TYPE',value='startup')
        self.xmlchange('CONTINUE_RUN',value='FALSE')
      else:
        # Dependent (spinup-chained) initialization: preserve existing behavior.
        self.xmlchange('RUN_REFDATE',value=self.finidat_yst+'-01-01')
    #adds capability to run with transient CO2
    if self.is_transient_stage():
      self.xmlchange('CCSM_BGC',value='CO2A')
      self.xmlchange('ELM_CO2_TYPE',value='diagnostic')
      #self.xmlchange('DATM_CO2_TSERIES',value="20tr")
    comps = ['ATM','LND','ICE','OCN','CPL','GLC','ROF','WAV','ESP','IAC']
    for c in comps:
      self.xmlchange('NTASKS_'+c,value=str(self.np))
      self.xmlchange('NTHRDS_'+c,value='1')

    self.xmlchange('STOP_OPTION',value='nyears')
    self.xmlchange('STOP_N',value=str(self.run_n))
    if getattr(self, 'branch_manifest', None):
      self.xmlchange('REST_OPTION',value='nyears')
    self.xmlchange('REST_N',value=str(self.run_n))
    if (self.site == ''):
        self.xmlchange('REST_N',value='20')
    # Optional case_options override (e.g. REST_N=1 for annual historical restarts).
    # This is a CIME XML change, not a user_nl_elm entry.
    if ('REST_N' in getattr(self, 'case_options', {})):
        self.xmlchange('REST_N', value=str(self.case_options['REST_N']))

    # user-defined PFT numbers (default is 17)
    #if (options.maxpatch_pft != 17):
    #  print('resetting maxpatch_pft to '+str(options.maxpatch_pft))
    #  xval = subprocess.check_output('./xmlquery --value CLM_BLDNML_OPTS', cwd=casedir, shell=True)
    #  xval = '-maxpft '+str(options.maxpatch_pft)+' '+xval
    #  os.system("./xmlchange CLM_BLDNML_OPTS = '" + xval + "'")

    # for spinup and transient runs, PIO_TYPENAME is pnetcdf, which now not works well
    #if('mac' in self.machine or 'cades' in self.machine or 'linux' in self.machine): 
    #  self.xmlchange('PIO_TYPENAME',value='netcdf')
    
    # Tianyi force change to netcdf since pnetcdf failure since 9/12/2026
    self.xmlchange('PIO_TYPENAME',value='netcdf')

    if (self.has_finidat):
        self.customize_namelist(variable='finidat',value="'"+self.finidat+"'")
    if getattr(self, 'branch_manifest', None):
        self.customize_namelist(variable='nrevsn', value="'"+self.branch_refcase+
            '.elm.r.'+self.branch_refdate+'-00000.nc' + "'")
    
    # Tianyi Hu move set up new case after fsurdata is set
    #Setup the new case
    result = subprocess.run(['./case.setup'], stdout=subprocess.PIPE, \
            stderr=subprocess.PIPE, text=True)
    if (result.returncode > 0):
        print('Error: runcase.py failed to setup case')
        print(result.stderr)
        sys.exit(1)
    # -----------------Tianyi Hu modify namelist ---------

    #get the default parameter files for the case
    if ('FATES' in self.compset or 'ED' in self.compset):
        self.set_fates_param_file()
        self.set_param_file()
    else:
        #if (not 'paramfile' in self.case_options.keys()):
        self.set_param_file()
    if (not 'fsoilordercon' in self.case_options.keys()):
        self.set_CNP_param_file()
    #get the default surface and domain files (to pass to makepointdata)
    #Note:  This requires setting a supported resolution
    if ('surffile_global' in self.case_options.keys()):
        self.surfdata_global = self.case_options['surffile_global']
    else:
        self.surfdata_global = self.get_namelist_variable('fsurdat')[2:-1]
    if ('domainfile_global' in self.case_options.keys()):
        self.domain_global = self.case_options['domainfile_global']
    else:
        self.domain_global   = self.get_namelist_variable('fatmlndfrc')[2:-1]
    if self.is_transient_stage():
        if ('pftdynfile_global' in self.case_options.keys()):
            self.pftdyn_global = self.case_options['pftdynfile_global']
        else:
            self.pftdyn_global = self.get_namelist_variable('flanduse_timeseries')[2:-1]
    
    #Set custom surface data information
    print("Set custom surface data information")
    surffile=''
    domainfile=''
    pftdynfile=''
    if ('surffile' in self.case_options):
        surffile = self.case_options['surffile']
    elif ('fsurdat' in self.case_options):
        surffile = self.case_options['fsurdat']
    if ('domainfile' in self.case_options):
        domainfile = self.case_options['domainfile']
    elif ('fatmlndfrc' in self.case_options):
        domainfile = self.case_options['fatmlndfrc']
    if ('pftdynfile' in self.case_options):
        pftdynfile = self.case_options['pftdynfile']
    elif ('flanduse_timeseries' in self.case_options):
        pftdynfile = self.case_options['flanduse_timeseries']
    if (surffile==''):
        surffile = self.rundir+'/surfdata.nc'
    if (pftdynfile==''):
       pftdynfile = self.rundir+'/surfdata.pftdyn.nc'
    self.customize_namelist(variable='do_budgets',value='.false.')
    # Tianyi Hu added to fix pioerror https://github.com/E3SM-Project/E3SM/pull/6206
    #self.customize_namelist(variable='do_budgets',value='.true.')
    self.customize_namelist(variable='fsurdat',value="'"+surffile+"'")

    if self.is_transient_stage():
      if (self.nopftdyn):
          self.customize_namelist(variable='flanduse_timeseries',value="' '") # Tianyi Hu added
      else:
          self.customize_namelist(variable='flanduse_timeseries',value="'"+pftdynfile+"'")
      self.customize_namelist(variable='check_finidat_fsurdat_consistency',value='.false.')
      self.customize_namelist(variable='check_finidat_year_consistency',value='.false.')
      self.set_histvars()
    else:
      self.set_histvars(spinup=True)
    #if (not 'paramfile' in self.case_options.keys()):
    self.customize_namelist(variable='paramfile',value="'"+self.rundir+"/clm_params.nc'")
    if (not 'fsoilordercon' in self.case_options.keys()):
      self.customize_namelist(variable='fsoilordercon',value="'"+self.rundir+"/CNP_parameters.nc'")
    #Fates options - TODO add nutrient/parteh options
    if ('ED' in self.compset or 'FATES' in self.compset):
        if 'CN' in self.nutrients:
          #Note, if carbon only, use parteh_mode = 1.
          self.customize_namelist(variable='fates_parteh_mode',value='2')
          bldnml = '" -nutrient '+self.nutrients.lower()+' -nutrient_comp_pathway '+ \
                  self.nutrient_comp.lower()+' -soil_decomp '+self.soil_decomp.lower()+'"'
          bldnml = bldnml.replace('cnt','century')
          self.xmlchange('ELM_BLDNML_OPTS',append=bldnml)
        self.customize_namelist(variable='fates_paramfile',value="'"+self.rundir+"/fates_paramfile.nc'")
        #if (self.fates_logging):
        #    self.customize_namelist(variable='use_fates_logging',value='.true.')
    self.customize_namelist(variable='nyears_ad_carbon_only',value='25')
    self.customize_namelist(variable='spinup_mortality_factor',value='10')
    if (self.is_bypass()):
        #if using coupler bypass, need to add the following
        self.customize_namelist(variable='metdata_type',value="'"+self.forcing+"'")
        self.customize_namelist(variable='metdata_bypass',value="'"+self.metdir+"'")
        if (not 'co2_file' in self.case_options):
            self.customize_namelist(variable='co2_file', value="'"+self.inputdata_path+ \
                    "/atm/datm7/CO2/fco2_datm_rcp4.5_1765-2500_c130312.nc'")
        self.customize_namelist(variable='aero_file', value="'"+self.inputdata_path+"/atm/cam/chem/" \
                +"trop_mozart_aero/aero/aerosoldep_rcp4.5_monthly_1849-2104_1.9x2.5_c100402.nc'")
    #Excluded keys in case_options that are not namelist options (handled elsewhere)
    keys_exclude = ['suffix','surffile','domainfile','pftdynfile','paramfile','fates_paramfile', \
            'humhol','metdir','surffile_global','pftdynfile_global','domainfile_global', \
              'fsurdat', 'flanduse_timeseries', 'fatmlndfrac', 'variable', 'name', 'nyears',\
              'srcmods', 'REST_N', 'use_efc_lignin', 'efc_lignin_file'] # Tianyi added srcmods.
    
    #Custom namelist options
    print("Custom namelist options")
    for key in self.case_options.keys():
        if (not key in keys_exclude and not 'restart_' in key):
            if (isinstance(self.case_options[key], str) and not ('hist_' in key) \
                    and not '.true.' in self.case_options[key] and \
                    not '.false.' in self.case_options[key] and (key != 'add_co2')):
                #Make these strings
                self.customize_namelist(variable=key,value="'"+self.case_options[key]+"'")
            else:
                self.customize_namelist(variable=key,value=str(self.case_options[key]))
        elif ('humhol' in key):
            self.humhol=True
    if ('ad_spinup' in self.casename):    #Turn on supplemental P for ad spinup
        self.customize_namelist(variable='suplphos',value="'ALL'")

    #set domain file information
    print('set domain file information')
    if (domainfile == ''):
      self.xmlchange('ATM_DOMAIN_PATH',value='"\${RUNDIR}"')
      self.xmlchange('LND_DOMAIN_PATH',value='"\${RUNDIR}"')
      self.xmlchange('ATM_DOMAIN_FILE',value='domain.nc')
      self.xmlchange('LND_DOMAIN_FILE',value='domain.nc')
    else:
      domainpath = '/'.join(domainfile.split('/')[:-1])
      domainfilename = domainfile.split('/')[-1]
      self.xmlchange('ATM_DOMAIN_PATH',value=domainpath)
      self.xmlchange('LND_DOMAIN_PATH',value=domainpath)
      self.xmlchange('ATM_DOMAIN_FILE',value=domainfilename)
      self.xmlchange('LND_DOMAIN_FILE',value=domainfilename)

    #global CPPDEF modifications
    if (self.humhol):
        self.cppdefs='HUM_HOL'
    if (self.is_bypass()):
      macrofiles=['./Macros.make','./Macros.cmake']
      for f in macrofiles:
          if (os.path.isfile(f)):
            infile  = open(f)
            outfile = open(f+'.tmp','a')  
            for s in infile:
              if ('CPPDEFS' in s and self.is_bypass()):
                 stemp = s[:-1]+' -DCPL_BYPASS\n'
                 outfile.write(stemp)
              elif ('llapack' in s):
                 outfile.write(s.replace('llapack','llapack -lgfortran'))
              else:
                 outfile.write(s.replace('mcmodel=medium','mcmodel=small'))
            infile.close()
            outfile.close()
            os.system('mv '+f+'.tmp '+f)
      if (os.path.isfile("./cmake_macros/universal.cmake")):
        os.system("echo 'string(APPEND CPPDEFS \" -DCPL_BYPASS\")' >> cmake_macros/universal.cmake")
    if (self.cppdefs != ''):
      #use for HUM_HOL, MARSH, HARVMOD, other cppdefs
      for cppdef in self.cppdefs.split(','):
         print("Turning on "+cppdef+" modification\n")
         self.xmlchange('ELM_CONFIG_OPTS',append='" -cppdefs -D'+cppdef+'"')
    if (self.srcmods != ''):
      if (os.path.exists(self.srcmods) == False):
        print('Invalid srcmods directory.  Exiting')
        sys.exit(1)
      os.system('cp -r '+self.srcmods+'/* '+self.casedir+'/SourceMods')

  def customize_namelist(self, namelist_file='', variable='', value=''):
    output = open("user_nl_elm",'a')
    if (namelist_file != ''):
        mynamelist = open(namelist_file,'r')
        for s in mynamelist:
            output.write(s)
    else:
        output.write(' '+variable+' = '+value+'\n')
    output.close()

  def build_case(self, clean=True):
      os.chdir(self.casedir)
      #If using DATM, set the resolution to ELM_USRDAT
      if (not self.is_bypass()):
        #assume single point
        self.xmlchange('LND_GRID',value='ELM_USRDAT')
        self.xmlchange('ATM_GRID',value='ELM_USRDAT')
        self.xmlchange('LND_NX',value='1')
        self.xmlchange('LND_NY',value='1')
        self.xmlchange('ATM_NX',value='1')
        self.xmlchange('ATM_NY',value='1')
        result = subprocess.run(['./case.setup'], stdout=subprocess.PIPE, \
            stderr=subprocess.PIPE, text=True)
        if (result.returncode != 0):
          print('Error: case.setup failed in build_case for '+self.casename)
          print(result.stderr)
          sys.exit(1)

      if (self.dobuild):
        if (clean):
          result = subprocess.run(['./case.build','--clean-all'], \
                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
          if (result.returncode != 0):
            print('Error: case.build --clean-all failed for '+self.casename)
            print(result.stderr)
            sys.exit(1)
        result = subprocess.run(['./case.build'], \
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if (result.returncode != 0):
          print('Error:  Failed to build case '+self.casename+'.  Aborting')
          print(result.stderr)
          sys.exit(1)
        # Confirm the executable actually exists after a successful build.
        if (not os.path.exists(self.exeroot+'/e3sm.exe')):
          print('Error: build reported success but executable is missing: '
                + self.exeroot+'/e3sm.exe')
          sys.exit(1)
      else:
        # Executable reuse: the prebuilt binary MUST exist before we mark the
        # case built; otherwise a later run would fail with a missing exe.
        if (not os.path.exists(self.exeroot+'/e3sm.exe')):
          print('Error: reused executable not found at '+self.exeroot+'/e3sm.exe'
                + ' (cannot mark case as built). Aborting.')
          sys.exit(1)
        self.xmlchange('BUILD_COMPLETE',value='TRUE')
      #If using DATM, customize the stream files
      if (not self.is_bypass() and not 'default' in self.forcing):
          self.modify_datm_streamfiles()
      #Copy customized parameter, surface and domain files to run directory
      os.system('mkdir -p '+self.OLMTdir+'/temp')
      #if (not 'paramfile' in self.case_options.keys()):
      os.system('cp '+self.OLMTdir+'/temp/clm_params.nc '+self.rundir)
      if (not 'fsoilordercon' in self.case_options.keys()):
        os.system('cp '+self.OLMTdir+'/temp/CNP_parameters.nc '+self.rundir)
      if ('FATES' in self.compset or 'ED' in self.compset): #and (not 'fates_paramfile' in self.case_options.keys()):
        os.system('cp '+self.OLMTdir+'/temp/fates_paramfile.nc '+self.rundir)
      if (not 'domainfile' in self.case_options.keys() and not 'fatmlndfrc' in self.case_options.keys()):
         os.system('cp '+self.OLMTdir+'/temp/domain.nc '+self.rundir)
      if (not 'surffile' in self.case_options.keys() and not 'fsurdat' in self.case_options.keys()):
         cmd = 'cp '+self.OLMTdir+'/temp/surfdata.nc '+self.rundir
         execute = subprocess.call(cmd, shell=True)
      if (not 'pftdynfile' in self.case_options.keys() and '20TR' in self.compset and not(self.nopftdyn) \
        and not 'flanduse_timeseries' in self.case_options.keys()):
         os.system('cp '+self.OLMTdir+'/temp/surfdata.pftdyn.nc '+self.rundir)
      # Stage standalone EFC sidecar after RUNDIR exists. preview_namelists does
      # not own this file; the generated launcher restages it again at submit.
      self.stage_efc_namelist()

  def efc_namelist_text(self):
    """Standalone Fortran namelist text for <RUNDIR>/efc_lignin.nml."""
    if getattr(self, 'efc_mode', '') == 'member_manifest':
      # Fail closed if the ensemble-only template is accidentally launched.
      return ('&efc_lignin_inparm\n'
              '  use_efc_lignin = .true.\n'
              "  efc_lignin_file = ''\n"
              '/\n')
    use = bool(getattr(self, 'use_efc_lignin', False))
    if use:
      fpath = os.path.abspath(str(getattr(self, 'efc_lignin_file', '') or ''))
      if len(fpath) > 256 or "\n" in fpath or "\r" in fpath:
        raise ValueError('EFC filename exceeds reader capacity or contains newline')
      return ('&efc_lignin_inparm\n'
              '  use_efc_lignin  = .true.\n'
              "  efc_lignin_file = '" + fpath.replace("'", "''") + "'\n"
              '/\n')
    return ('&efc_lignin_inparm\n'
            '  use_efc_lignin = .false.\n'
            '/\n')

  def stage_efc_namelist(self):
    """Write efc_lignin.nml to the case directory and, if present, the rundir.

    Always overwrites. Explicit OFF therefore cannot leave a stale ON sidecar.
    No [efc] section and explicit OFF both write the OFF namelist (no NetCDF
    path). The case-directory copy is the durable source restaged after
    preview_namelists in the generated launcher.
    """
    text = self.efc_namelist_text()
    casedir = getattr(self, 'casedir', '')
    if not casedir:
      return ''
    os.makedirs(casedir, exist_ok=True)
    case_nml = os.path.join(casedir, 'efc_lignin.nml')
    with open(case_nml, 'w') as fh:
      fh.write(text)
    rundir = getattr(self, 'rundir', '')
    if rundir and os.path.isdir(rundir):
      with open(os.path.join(rundir, 'efc_lignin.nml'), 'w') as fh:
        fh.write(text)
    return case_nml

  def modify_datm_streamfiles(self):
    #stream file modifications for datm runs
    #Datm mods/ transient CO2 patch for transient run (datm buildnml mods)
    if (not self.is_bypass()):
      os.chdir(self.casedir)
      myinput  = open('./Buildconf/datmconf/datm_in')
      myoutput = open('user_nl_datm','w')
      for s in myinput:
          if ('streams =' in s):
              if self.is_transient_stage():
                  mypresaero = '"datm.streams.txt.presaero.trans_1850-2000 1850 1850 2000"'
                  myco2      = ', "datm.streams.txt.co2tseries.20tr 1766 1766 2010"'
              elif ('1850' in self.compset):
                  mypresaero = '"datm.streams.txt.presaero.clim_1850 1 1850 1850"'
                  myco2=''
              else:
                  mypresaero = '"datm.streams.txt.presaero.clim_2000 1 2000 2000"'
                  myco2=''
              if (not 'site' in self.forcing):
                  myoutput.write(' streams = "datm.streams.txt.'+self.datm_mode+'.Solar '+ \
                          str(self.met_alignyear)+' '+str(self.met_startyear)+' '+ \
                          str(self.met_endyear)+'  ", '+ \
                          '"datm.streams.txt.'+self.datm_mode+'.Precip '+ \
                          str(self.met_alignyear)+' '+str(self.met_startyear)+ \
                          ' '+str(self.met_endyear)+'  ", '+ \
                          '"datm.streams.txt.'+self.datm_mode+'.TPQW '+ \
                          str(self.met_alignyear)+' '+str(self.met_startyear)+ \
                          ' '+str(self.met_endyear)+'  ", '+mypresaero+myco2+ \
                          ', "datm.streams.txt.topo.observed 1 1 1"\n')
              else:
                  # Tianyi Hu added if statement here to set different forcing stream year
                  if '20TR' in self.compset:
                      myoutput.write(' streams = "datm.streams.txt.CLM1PT.ELM_USRDAT '+ \
                              str(self.met_alignyear)+' '+str(self.met_startyear)+ \
                              ' '+str(self.met_endyear)+'  ", '+mypresaero+myco2+ \
                              ', "datm.streams.txt.topo.observed 1 1 1"\n')
                  else:
                      myoutput.write(' streams = "datm.streams.txt.CLM1PT.ELM_USRDAT '+ \
                              str(self.met_alignyear)+' '+str(self.met_startyear)+ \
                              ' '+str(self.met_endyear_spinup)+'  ", '+mypresaero+myco2+ \
                              ', "datm.streams.txt.topo.observed 1 1 1"\n')
          elif ('streams' in s):
              continue  #do nothing
          elif ('taxmode' in s):
              if (not 'site' in self.forcing):
                taxst = "taxmode = 'cycle', 'cycle', 'cycle', 'extend', 'extend'"
              else:
                taxst = "taxmode = 'cycle', 'extend', 'extend'"
              if self.is_transient_stage():
                  taxst = taxst+", 'extend'"
              myoutput.write(taxst+'\n')
          else:
              myoutput.write(s)
      myinput.close()
      myoutput.close()
      #Modify aerosol deposition file
      if (not self.is_bypass() and self.site != ''):
        if ('1850' in self.compset):
          myinput  = open('./Buildconf/datmconf/datm.streams.txt.presaero.clim_1850')
          myoutput = open('./user_datm.streams.txt.presaero.clim_1850','w')
        elif ('IELM' in self.compset):
          myinput  = open('./Buildconf/datmconf/datm.streams.txt.presaero.clim_2000')
          myoutput = open('./user_datm.streams.txt.presaero.clim_2000','w')
        if ('1850' in self.compset or 'IELM' in self.compset):
          for s in myinput:
            if ('aerosoldep_monthly' in s):
                myoutput.write('            aerosoldep_monthly_1849-2006_1.9x2.5_c090803.nc\n')
            else:
                myoutput.write(s)
          myinput.close()
          myoutput.close()
      #Modify CO2 file
      if ('20TR' in self.compset):
          myinput  = open('./Buildconf/datmconf/datm.streams.txt.co2tseries.20tr')
          myoutput = open('./user_datm.streams.txt.co2tseries.20tr','w')
          for s in myinput:
              if ('.nc' in s):
                  if (not 'co2_file' in self.case_options):
                    myoutput.write("      fco2_datm_rcp4.5_1765-2500_c130312.nc\n")
                  else:
                    myoutput.write("      "+self.case_options['co2_file']+'\n')
              else:
                  myoutput.write(s)
          myinput.close()
          myoutput.close()
      #Modify forcing file list
      if 'isimip' in self.forcing:
        for vv,vv2 in zip(['Precip', 'Solar', 'TPQW'], ['Prec','Solr','TPQWL']):
          myinput  = open('./Buildconf/datmconf/datm.streams.txt.'+self.datm_mode+'.'+vv)
          myoutput = open('./user_datm.streams.txt.'+self.datm_mode+'.'+vv,'w')
          for s in myinput:
              if 'atm_forcing.datm7.GSWP3.0.5d.v1.c170516' in s:
                  if not (vv in s or 'TPHWL' in s):
                    domainpath = '/'.join(self.metdir.split('/')[:-2])
                    myoutput.write('     '+domainpath+'\n')
                  else:
                    myoutput.write('     '+self.metdir+'/'+vv2+'\n')
              elif 'domain.lnd.360x720_gswp3.0v1.c170606.nc' in s:
                 myoutput.write('     domain.lnd.360x720_isimip.3b.c211109.nc\n')
              elif 'clmforc.GSWP3.c2011' in s:
                 gcm = self.metdir.split('/')[-2]
                 scenario = self.metdir.split('/')[-1]
                 s2 = s.replace('clmforc.GSWP3.c2011', 'clmforc.'+gcm+'.'+scenario+'.c2107'
                                ).replace(vv, vv2).replace('TPQWLL','TPQWL')
                 myoutput.write(s2)
              else:
                 myoutput.write(s)
          myinput.close()
          myoutput.close()

      if (self.forcing == 'site'):
          myinput  = open('./Buildconf/datmconf/datm.streams.txt.CLM1PT.ELM_USRDAT')
          myoutput = open('./user_datm.streams.txt.CLM1PT.ELM_USRDAT','w')
          for s in myinput:
              if ('CLM1PT_data' in s):
                  if (self.metdir != ''):
                    #Replace with user-specified directory
                    myoutput.write(self.metdir+'\n')
                  else:
                    #reverse directories for CLM1PT and site  
                    temp = s.replace('CLM1PT_data', 'TEMPSTRING')
                    s    = temp.replace('1x1pt'+'_'+self.site, 'CLM1PT_data')
                    temp  =s.replace('TEMPSTRING', '1x1pt'+'_'+self.site)
                    myoutput.write(temp)
              elif (('ED' in self.compset or 'FATES' in self.compset) and 'FLDS' in s):
                  print('Not including FLDS in atm stream file')
              else:
                  myoutput.write(s)
          myinput.close()
          myoutput.close()

      # run preview_namelists to copy user_datm.streams.... to CaseDocs
      if os.path.exists(os.path.abspath(self.modelroot)+'/cime/scripts/Tools/preview_namelists'):
        cmd=os.path.abspath(self.modelroot)+'/cime/scripts/Tools/preview_namelists'
      else:
        cmd=os.path.abspath(self.modelroot)+'/cime/CIME/Tools/preview_namelists'
      result = subprocess.run(cmd, stdout=subprocess.PIPE, \
            stderr=subprocess.PIPE, text=True, shell=True)
      if (result.returncode > 0):
        print('Error:  Failed to preview namelists.')
        print(result.stderr)
        sys.exit(1)

  def submit_case(self,depend=-1,ensemble=False, multisite_script=''):
    #Create a pickle file of the model object for later use
    #Keep a copy in the case directory and OLMT directory
    self.create_pkl(outdir=self.casedir)
    self.create_pkl(outdir=self.OLMTdir+'/pklfiles')

    mysubmit='sbatch'
    #Submit the case with dependency if requested
    #Return the job id
    if (ensemble):
        #Create the PBS script
        create_ensemble_script(self)
        scriptfile = './case.submit_ensemble'
    elif (multisite_script != ''):
        scriptfile = multisite_script
    else:
        scriptfile = './case.submit'
    os.chdir(self.casedir)
    if (depend > 0 and not self.noslurm):
      if (ensemble or multisite_script != ''):
          cmd = [mysubmit,'--dependency=afterok:'+str(depend),scriptfile]
      else:
          cmd = [scriptfile,'--prereq',str(depend)]
    else:
      if ((ensemble or multisite_script != '') and not self.noslurm):
          cmd = [mysubmit,scriptfile]
      else:
          cmd = [scriptfile]
    if (self.noslurm):
        log_file_path='./case_submit.log'
        with open(log_file_path, "w") as log_file:
            result = subprocess.run(cmd, stderr=subprocess.STDOUT, \
                stdout=log_file)
            jobnum=0
    else:
        print(cmd)
        result = subprocess.run(cmd, stderr=subprocess.STDOUT, \
                stdout=subprocess.PIPE, text=True)
        output = result.stdout.strip()
        print(output)
        if result.returncode != 0:
          raise RuntimeError('scheduler submission failed for '+self.casename+': '+output)
        matched = re.search(r'Submitted batch job (\d+)\s*$', output)
        if not matched:
          raise RuntimeError('scheduler did not return a job ID for '+self.casename+': '+output)
        jobnum = int(matched.group(1))
        print('\nSubmitted '+str(jobnum))
    os.chdir(self.OLMTdir)
    return jobnum

  def create_pkl(self, outdir='./pklfiles'):
    os.chdir(self.OLMTdir)
    os.system('mkdir -p pklfiles')
    #print(os.path.abspath(outdir+'/'+self.casename+'.pkl'))
    with open(outdir+'/'+self.casename+'.pkl','wb') as file_out:
        pickle.dump(self, file_out)


# Dynamically import and add methods to ELMcase
def _add_methods_from_module(module):
    for name in dir(module):
        if not name.startswith("_"):
            try:
              method = getattr(module, name)
              if callable(method):
                setattr(ELMcase, name, method)
            except Exception as e:
                print(f"Error adding method {name}: {e}")

# Import modules and add their functions as methods to CLMcase
from . import ensemble, makepointdata, netcdf4_functions, set_histvars, postprocess, get_fluxnet_obs, \
        surrogate_NN, surrogate_NN_Forcing, surrogate_forcing_singlecase, run_GSA, MCMC, MCMC_forcing

_add_methods_from_module(ensemble)
_add_methods_from_module(makepointdata)
_add_methods_from_module(netcdf4_functions)
_add_methods_from_module(set_histvars)
_add_methods_from_module(postprocess)
_add_methods_from_module(get_fluxnet_obs)
_add_methods_from_module(surrogate_NN)
_add_methods_from_module(surrogate_NN_Forcing)
_add_methods_from_module(surrogate_forcing_singlecase)
_add_methods_from_module(run_GSA)
_add_methods_from_module(MCMC)
_add_methods_from_module(MCMC_forcing)


