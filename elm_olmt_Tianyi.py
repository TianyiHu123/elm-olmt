#!/usr/bin/env python
import re, sys
import model_ELM
from OLMTutils import get_machine_info, get_site_info, get_point_list, get_default_diag_vars
import os, glob
import numpy as np
import configparser
import argparse
from model_ELM.branch_ensemble import (member_numbers, load_branch_manifest,
                                        assert_safe_branch_paths)
from model_ELM.efc_manifest import load_efc_manifest


def resolve_external_mode(external_init):
    """Keep the legacy omitted-mode startup default in every driver branch."""
    mode = str(external_init.get('mode', 'startup_finidat'))
    external_init['mode'] = mode
    return mode


def validate_branch_sample_shape(samples, nparms, nsamples, is_branch):
    """Require the complete original matrix only in the new branch workflow."""
    if is_branch and np.shape(samples) != (int(nparms), int(nsamples)):
        raise ValueError('sample matrix shape does not match original parameter rows')


def reject_existing_branch_targets(caseroot, runroot, casename):
    for target in (os.path.join(caseroot,casename),
                   os.path.join(runroot,casename),
                   os.path.join(runroot,'UQ',casename)):
        if os.path.lexists(target):
            raise FileExistsError('refusing existing strict branch case/run target: '+target)

def load_config(config_file):
    """Load configuration from file and return as dictionary"""
    config = configparser.ConfigParser(interpolation=configparser.ExtendedInterpolation())
    config.optionxform = str  # Preserve case of option names
    config.read(config_file)
    
    # Convert to nested dictionary for easier access
    cfg = {}
    for section in config.sections():
        cfg[section] = {}
        for key, value in config.items(section, raw=False):
            # Strip quotes from the value first
            value = value.strip().strip('\'"')
            # Skip conversion for specific keys
            if key == 'startdate_add_co2':
                cfg[section][key] = str(value)
                continue
            # Handle different data types
            if value.lower() in ['true', 'false']:
                cfg[section][key] = value.lower() == 'true'
            elif not ',' in value:
                # Handle single values
                if value.isdigit():
                    cfg[section][key] = int(value)
                elif re.fullmatch(r'-?\d+(\.\d+)?', value):
                    cfg[section][key] = float(value)
                else:
                    if 'variables' in key:
                        cfg[section][key] = [value] if value else []
                    else:
                        if value:
                            cfg[section][key] = value 
                        else:
                            cfg[section][key] = ''
            else:
                # Handle comma-separated lists
                items = [x.strip().strip('\'"') for x in value.split(',')]
                # Try to convert to numeric types
                try:
                    # Try int first
                    cfg[section][key] = [int(x) for x in items]
                except ValueError:
                    try:
                        # Try float
                        cfg[section][key] = [float(x) for x in items]
                    except ValueError:
                        if 'variables' in key or 'sites' in key:
                            cfg[section][key] = [str(x) for x in items]
                        else:
                            # Keep as comma-separated string for string lists (except sites)
                            if 'hist_fincl' in key:
                                # Special handling for hist_fincl to keep quotes
                                items = [f"'{x}'" for x in items]
                            cfg[section][key] = ', '.join(items)

    cfg = resolve_placeholders(cfg)
    return cfg


def validate_spinup_postprocessing(cfg):
    """Reject conflicting annual-only diagnostics before case/build targets exist."""
    section = cfg.get('spinup_postprocessing', {})
    if _as_efc_bool(section.get('annual_only', False), 'annual_only') and section.get('variables', []):
        raise ValueError('annual-only final spinup cannot request hourly postprocessing variables')


def _as_efc_bool(value, key='use_efc_lignin'):
    """Parse an [efc] boolean from configparser output (bool or Fortran/Python string)."""
    if isinstance(value, bool):
        return value
    s = str(value).strip().strip("'\"").lower()
    if s in ('true', '.true.', 't', '1', 'yes'):
        return True
    if s in ('false', '.false.', 'f', '0', 'no', ''):
        return False
    print('Error: [efc] %s has unrecognized boolean value: %s' % (key, value))
    sys.exit(1)


def parse_efc_config(cfg):
    """Resolve the optional [efc] section.

    Returns (use_efc_lignin, efc_lignin_file). These are OLMT inputs that
    generate the standalone efc_lignin.nml sidecar; they are not forwarded as
    native user_nl_elm entries.

    * No [efc] section: default OFF, no forcing file required.
    * Explicit OFF: OFF, no forcing file required (path is ignored).
    * Explicit ON: forcing file must exist; the returned path is absolute.
    """
    if 'efc' not in cfg:
        return False, ''
    sec = cfg['efc']
    use = _as_efc_bool(sec.get('use_efc_lignin', False), 'use_efc_lignin')
    raw = str(sec.get('efc_lignin_file', '') or '').strip().strip("'\"")
    mode = str(sec.get('mode', 'single_file')).strip()
    if raw and sec.get('member_manifest'):
        raise ValueError('conflicting EFC single-file and member-manifest inputs')
    if not use:
        if mode == 'member_manifest':
            raise ValueError('EFC manifest mode requires use_efc_lignin=True')
        return False, ''
    if mode == 'member_manifest':
        if raw or not sec.get('member_manifest') or not sec.get('member_manifest_sha256') or not sec.get('forcing_root'):
            raise ValueError('EFC manifest mode requires manifest, SHA, root and no single file')
        return True, ''
    if mode != 'single_file' or sec.get('member_manifest'):
        raise ValueError('conflicting or unsupported EFC mode')
    if raw == '':
        print('Error: [efc] use_efc_lignin is true but efc_lignin_file is empty.')
        sys.exit(1)
    path = os.path.abspath(raw)
    if not os.path.isfile(path):
        print('Error: [efc] efc_lignin_file is missing or not a file: ' + path)
        sys.exit(1)
    return True, path


def expected_stage_nyears(nyears_ad, nyears_final, nyears_trans):
    """Nyears aligned 1:1 with created AD/final/transient stages.

    Unused stages (nyears_ad=0 or nyears_final=0) must not insert a ghost
    0-length entry; that would assign STOP_N=0 to the first real case.
    """
    out = []
    if int(nyears_ad) > 0:
        out.append(int(nyears_ad))
    if int(nyears_final) > 0:
        out.append(int(nyears_final))
    if int(nyears_trans) != 0:
        out.append(int(nyears_trans))
    return out


def reject_ensemble_external_init(parm_list, has_external_init):
    """Keep ensemble + external-init unsupported until the joined ensemble phase."""
    if has_external_init and parm_list:
        print('Error: external_initialization is not yet supported for ensemble '
              'runs (parm_list set). Member-specific external restarts are a '
              'documented future integration point. Aborting rather than '
              'silently substituting dependent finidat.')
        sys.exit(1)


def resolve_placeholders(cfg):
    """Resolve %(variable)s placeholders in the configuration dictionary."""
    placeholder_pattern = re.compile(r"%\(([^)]+)\)s")
    
    for section, options in cfg.items():
        for key, value in options.items():
            if isinstance(value, str):
                # Replace placeholders in the string
                matches = placeholder_pattern.findall(value)
                for match in matches:
                    # Look for the variable in all sections
                    replacement = None
                    for sec, opts in cfg.items():
                        if match in opts:
                            replacement = opts[match]
                            break
                    if replacement is not None:
                        value = value.replace(f"%({match})s", str(replacement))
                cfg[section][key] = value
    return cfg

def process_treatment_options(cfg):
    """Process treatment options and create lists for each treatment."""
    treatments = []
    treatment_data = {}

    # Extract global options from the [treatment_options] section
    global_options = cfg.get('treatment_options', {})

    # Iterate through all sections to find treatment-specific options
    for section in cfg:
        # Skip the [treatment_options] section
        if section == 'treatment_options':
            continue

        # Process sections that start with "treatment"
        if section.startswith('treatment'):
            treatment_name = cfg[section].get('name', f"Unnamed_{section}")
            treatments.append(treatment_name)
            treatment_data[treatment_name] = global_options.copy()  # Start with global options

            # Add case-specific options from the current treatment section
            for key, value in cfg[section].items():
                treatment_data[treatment_name][key] = value
    return treatments, treatment_data

def main():
    parser = argparse.ArgumentParser(description='Run ELM BGC simulations')
    parser.add_argument('--config', '-c', default='run_config.cfg',
                       help='Configuration file (default: run_config.cfg)')
    parser.add_argument('--gui', action='store_true', help='Launch GUI to create configuration')
    parser.add_argument('--prepare-only', dest='prepare_only', action='store_true',
                        help='Create, configure, build, and generate Slurm scripts + '
                             'pickle metadata for all cases, but do NOT submit any job.')
    args = parser.parse_args()

    print('\n')
    print(f"    *** OLMT ***")
    if args.gui:
        import subprocess
        subprocess.run([sys.executable, 'GUI_experimental.py'])
        print('GUI launched. Exiting.')
        return

    # Load configuration
    cfg = load_config(args.config)
    validate_spinup_postprocessing(cfg)
    print(f"Loaded configuration from {args.config}")
    
    # Get machine info
    machine_name = cfg['machine'].get('machine_name', '')
    machine, rootdir, inputdata, queue, project, hostname = \
        get_machine_info(machine_name=machine_name)
    print('Machine: '+machine+'\n')
    
    # Override machine defaults with config values if provided
    queue = cfg['machine'].get('queue', queue)
    project = cfg['machine'].get('project', project)
    inputdata = cfg['machine'].get('inputdata', inputdata)
    ptclminfodata = cfg['machine'].get('ptclminfodata')
    caseroot = cfg['machine'].get('caseroot', rootdir + '/e3sm_cases')
    runroot = cfg['machine'].get('runroot', rootdir + '/e3sm_run')
    modelroot = cfg['machine'].get('modelroot', '')
    exeroot = cfg['machine'].get('exeroot', '')
    olmt_conda = cfg['machine'].get('olmt_condaenv', 'OLMT_pm')
    
    # exeroot
    print('Run root directory:  '+runroot)
    print('Exe root directory:  '+exeroot)
    print('Case root directory: '+caseroot)
    print('Input data directory: '+inputdata)
    print('PTCLM site directory: '+ptclminfodata)
    print('Model root directory: '+modelroot+'\n')

    # Extract configuration values
    runtype = cfg['simulation']['runtype']
    mettype = cfg['simulation']['mettype']
    metdir = cfg['simulation'].get('metdir', '')
    case_suffix = cfg['simulation'].get('case_suffix', '')

    # Site configuration
    if runtype == 'site':
        sites = cfg['simulation']['sites']
        case_names = cfg['simulation']['case_names']
        if isinstance(sites, str):
            sites = [sites]
            case_names = [case_names]
        sitegroup = cfg['simulation']['sitegroup']
        numproc = 1
        lat_bounds = [-180,180]
        lon_bounds = [-90, 90]
    else:
        sites = ['']
        region_name = cfg['simulation'].get('name','global')
        numproc = cfg['simulation']['numproc']
        if runtype == 'latlon_list':
            point_list_file = cfg['simulation']['point_list_file']
        lat_bounds = cfg['simulation']['lat_bounds']
        lon_bounds = cfg['simulation']['lon_bounds']
    use_cpl_bypass = cfg['simulation'].get('use_cpl_bypass',True)
    res = cfg['simulation']['res']
    
    # Biogeochemistry options
    nutrients = cfg['biogeochemistry']['nutrients']
    nutrient_comp = cfg['biogeochemistry'].get('nutrient_comp','')
    soil_decomp = cfg['biogeochemistry'].get('soil_decomp','')
    print(f"Running {runtype} simulation with {nutrients} nutrients")
    #print('\n')
    
    # PHS options
    use_hydrstress  = cfg['biogeochemistry'].get('use_hydrstress', False)
    
    # FATES options
    use_fates = cfg['biogeochemistry'].get('use_fates', False)
    if use_fates:
        if 'fates_pft' not in cfg['biogeochemistry']:
            raise ValueError("FATES PFT configuration missing in the config file.")
        else:
            fates_pft = cfg['biogeochemistry']['fates_pft']
        pft_duplicates = cfg['biogeochemistry'].get('pft_duplicates', 1)
    # Crop options
    use_crop = cfg['biogeochemistry'].get('use_crop', False)

    # Run lengths
    nyears_ad = cfg['run_lengths'].get('nyears_ad', 0)
    nyears_final = cfg['run_lengths'].get('nyears_final', 0)
    if (nutrients == 'none'):
        nyears_final = cfg['run_lengths'].get('nyears', nyears_final)
    nyear_spinup_cycle = cfg['run_lengths'].get('nyear_spinup_cycle', 5)
    nyears_trans = cfg['run_lengths'].get('nyears_trans', 0)
    run_startyear = cfg['run_lengths'].get('trans_startyear', 1850)
    if (nutrients == 'none'):
        run_startyear = cfg['run_lengths'].get('startyear', run_startyear)
    # Walltime
    walltime_ad = cfg['run_lengths'].get('walltime_ad', "24:00:00")
    walltime_final = cfg['run_lengths'].get('walltime_final', "24:00:00")
    walltime_trans = cfg['run_lengths'].get('walltime_trans', "24:00:00")
    
    # Ensemble options
    if ('ensemble' in cfg):
        parm_list = cfg['ensemble'].get('parm_list', '')
        if (parm_list != ''):
            nsamples = cfg['ensemble']['nsamples']
            np_ensemble = cfg['ensemble'].get('np_ensemble',nsamples)
            ensemble_file = cfg['ensemble'].get('ensemble_file','')
    else:
        parm_list = ''

    # Observations 
    has_obs = False
    if ('observations' in cfg):
        obs_dir = cfg['observations']['location']
        obs_vars = cfg['observations']['variables']
        # Ensure obs_vars is always a list
        if isinstance(obs_vars, str):
            obs_vars = [obs_vars]
        elif not isinstance(obs_vars, list):
            obs_vars = list(obs_vars)
        obs_startyear = cfg['observations'].get('startyear', postproc_startyear)
        obs_endyear   = cfg['observations'].get('endyear', postproc_endyear)
        has_obs = True


    # Load case options and treatment options from config file
    case_options = {}
    treatment_options = {}
    
    if 'case_options' in cfg:
        case_options = cfg['case_options'].copy()
        #print('Case options:')
        #for key, value in case_options.items():
        #    print(f"  {key}: {value}")  
   
    if 'parameters' in cfg:
        all_parameters = cfg['parameters'].copy()
        # Split parameters into ELM and FATES based on prefix
        add_parameter = {}
        add_fates_parameter = {}
        for key, value in all_parameters.items():
            if key.startswith('fates_'):
                add_fates_parameter[key] = value
            else:
                add_parameter[key] = value
 
    if 'surface_data' in cfg:
        add_surfdata = cfg['surface_data'].copy()

    # Phase 03B-B: optional external startup-finidat initialization.
    # [external_initialization]
    #   target_stage = transient
    #   mode         = startup_finidat
    #   finidat      = /abs/path/to/external/ELM/restart.elm.r.YYYY-01-01-00000.nc
    #   start_year   = <optional int; default parsed from the finidat filename>
    external_init = {}
    branch_manifest = None
    selected_members = member_numbers(cfg.get('ensemble', {}).get('selected_members', ''),
                                      nsamples) if parm_list else []
    if 'external_initialization' in cfg:
        external_init = cfg['external_initialization'].copy()
        ext_stage = str(external_init.get('target_stage', 'transient'))
        ext_mode  = resolve_external_mode(external_init)
        ext_finidat = str(external_init.get('finidat', ''))
        if ext_mode == 'branch' and ext_stage == 'final_spinup':
            if not parm_list or nyears_ad != 0 or nyears_final <= 0 or nyears_trans <= 0:
                raise ValueError('external final_spinup branch requires an ensemble, zero AD, and positive final/transient years')
            if len(sites) != 1:
                raise ValueError('external final_spinup branch currently requires one site per config')
            if any('restart_' in k or 'INI' in k for k in case_options):
                raise ValueError('restart_* and INI changes are unsafe with external branch state')
            refcase = str(external_init.get('refcase', ''))
            refdate = str(external_init.get('refdate', ''))
            manifest_path = str(external_init.get('member_manifest', ''))
            source_root = str(external_init.get('source_root', ''))
            full_population = bool(external_init.get('require_full_population', False))
            production_root = str(external_init.get('production_root', ''))
            protected_roots = [p.strip() for p in
                    str(external_init.get('protected_roots','')).split(',') if p.strip()]
            if full_population and (int(nsamples) != 1024 or not source_root or not production_root):
                raise ValueError('full PPE2 production requires 1024 rows, source_root, and production_root')
            if not os.path.isfile(parm_list) or not os.path.isfile(ensemble_file):
                raise ValueError('branch requires existing original parameter list and full sample matrix')
            if source_root:
                source_params = os.path.join(source_root,'params')
                if (os.path.realpath(parm_list) != os.path.realpath(os.path.join(source_params,'NEON_ppe2_vertc_parmfile')) or
                    os.path.realpath(ensemble_file) != os.path.realpath(os.path.join(source_params,'sobol18_1024.txt'))):
                    raise ValueError('branch PPE2 parameter list/matrix must be the original source files')
            branch_manifest = load_branch_manifest(manifest_path, refcase, refdate,
                    int(nsamples), selected_members, source_root=source_root or None,
                    site=sites[0] if source_root else None,
                    require_complete=full_population)
            if not source_root:
                source_root = str(next(iter(branch_manifest.values())))
                source_root = str(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(source_root)))))
            assert_safe_branch_paths((caseroot,runroot) + ((exeroot,) if exeroot else ()), source_root,
                    protected_roots, production_root=production_root or None)
            external_init['source_root'] = source_root
            external_init['protected_roots'] = protected_roots
            external_init['production_root'] = production_root
            if int(nyears_final) % int(nyear_spinup_cycle):
                raise ValueError('branch length must be a whole forcing cycle; no silent rounding')
        elif (ext_mode != 'startup_finidat'):
            print('Error: [external_initialization] mode="%s" not supported; '
                  'only "startup_finidat" is implemented.' % ext_mode)
            sys.exit(1)
        if branch_manifest is None and (ext_stage != 'transient'):
            print('Error: [external_initialization] target_stage="%s" not supported; '
                  'only "transient" is implemented.' % ext_stage)
            sys.exit(1)
        if branch_manifest is None and (ext_finidat == '' or not os.path.isfile(ext_finidat)):
            print('Error: [external_initialization] finidat is missing or not a file: '
                  + ext_finidat)
            sys.exit(1)
        # Reject unsupported ensemble + external-init combination rather than
        # silently falling back to dependent finidat.
        if branch_manifest is None:
            reject_ensemble_external_init(parm_list, True)
        print('External initialization requested: stage=%s mode=%s' % (ext_stage, ext_mode))
        if branch_manifest is None:
            print('  external finidat: '+ext_finidat)
        else:
            print('  selected original members: '+str(selected_members))

    # Optional standalone EFC sidecar (not user_nl_elm). Parsed once; applied
    # to every generated case. Site paths belong in the experiment config.
    use_efc_lignin, efc_lignin_file = parse_efc_config(cfg)
    efc_manifest = None
    if use_efc_lignin and cfg.get('efc',{}).get('mode') == 'member_manifest':
        if branch_manifest is None or len(sites) != 1:
            raise ValueError('EFC member manifest requires one-site final branch plus dependent historical')
        spin_start = int(str(external_init['refdate'])[:4])
        historical_start = int(cfg['run_lengths']['trans_startyear'])
        efc_windows = {'spinup':(f'{spin_start:04d}-01-01',f'{spin_start+nyears_final-1:04d}-12-31'),
                       'historical':(f'{historical_start:04d}-01-01',f'{historical_start+nyears_trans-1:04d}-12-31')}
        efc_manifest = load_efc_manifest(cfg['efc']['member_manifest'],
            cfg['efc']['member_manifest_sha256'],cfg['efc']['forcing_root'],sites[0],
            int(nsamples),selected_members,efc_windows,require_complete=full_population)
    if use_efc_lignin:
        print('EFC lignin forcing ON')
        print('  efc_lignin_file: '+(efc_lignin_file or 'member manifest; template is non-runnable'))
    else:
        print('EFC lignin forcing OFF (default or explicit)')

    if 'treatment_options' in cfg:
        treatments, treatment_options = process_treatment_options(cfg)
    else:
        treatments = []

     # Post-processing
    if ('postprocessing' in cfg):
           # Set default postproc years based on whether treatments exist
        # Default to transition period or run period
        def_postproc_startyear = run_startyear
        def_postproc_endyear = run_startyear + nyears_trans - 1 
        if treatments:  # If treatment cases exist
            # Default to treatment period
            def_postproc_startyear = run_startyear + nyears_trans
            def_postproc_endyear = run_startyear + nyears_trans + max([treatment_options[t]['nyears'] for t in treatments]) - 1
        postproc_vars = cfg['postprocessing'].get('variables', get_default_diag_vars(nutrients, use_fates))
        postproc_startyear = cfg['postprocessing'].get('startyear', def_postproc_startyear)
        postproc_endyear = cfg['postprocessing'].get('endyear', def_postproc_endyear)
        postproc_freq = cfg['postprocessing'].get('frequency', 'monthly')
        postproc_pfts = cfg['postprocessing'].get('pfts', [0])

    # Remove specific file types from temp directory
    temp_dir = 'temp'
    for pattern in ['*.nc', '*.tmp']:
        files_to_remove = glob.glob(os.path.join(temp_dir, pattern))
        for file_path in files_to_remove:
            try:
                os.remove(file_path)
            except OSError as e:
                print(f"Warning: Could not remove {file_path}: {e}")

    if (runtype == 'site'):
        # Check to see if all reqested sites exist
        if not isinstance(sites,list):
            sites=[sites]

    if (sites[0] != ''):
        siteinfo = get_site_info(ptclminfodata, sitegroup=sitegroup)
        if sites[0] == 'all':
            sites = list(siteinfo.keys())
            print('Running all sites in '+sitegroup+' site group:')
            print(sites)
        else:
            for s in sites:
                if not (s in siteinfo.keys()):
                    print(s+' not in '+sitegroup+' site group. Exiting.')
                    print('Available sites: ',siteinfo.keys())
                    sys.exit(1)
            print('Running site(s): ', sites)
        point_list  = []
        region_name = ''
    else:
        sites=['']
        if (runtype == 'latlon_list'):
            point_list = get_point_list(point_list_file)
            print('Running ', len(point_list), 'grid cells')
            print('Points in '+point_list_file)
            if (numproc > len(point_list)):
                numproc = len(point_list)
                print('Warning:  number of processors greater than number '\
                    ,'of grid cells. Setting numproc = ',numproc)
        else:
            point_list = []
            print('Running with lat/lon bounding box')
            print('Lat: ', lat_bounds)
            print('Lon: ', lon_bounds)

    #APW: looks duplicated below, commenting out here
    ##Construct the list of compsets and suppring information
    #compset_type="I"
    #if (use_cpl_bypass):
    #    compset_type='ICB'
    # Construct the list of compsets and supporting information
    twophase=False
    compset_base=nutrients+nutrient_comp+soil_decomp+'BC'
    if (use_hydrstress):
        print('Use phs is true', use_hydrstress)
        compset_base=compset_base+'PHS'
    if (use_fates):
        compset_base='ELMFATES'
    if (use_crop):
        compset_base='ELMCNCROP'
    compset_type="I"
    if (use_cpl_bypass):
        compset_type='ICB'
    elif ((mettype != 'site' or 'PR-LUQ' in sites) and nyears_trans != 0):
        twophase=True       # if using DATM and reanalysis, split into 2 cases

    #TODO - move construction of compset lists to a function (in OLMTinfo)
    compsets=[]
    suffix=[]
    startyear=[]
    nyears=[]
    walltime=[]
    if (not use_fates and (nutrients == 'none' or nutrients =='SP')):
        compsets.append(compset_type+'ELMBC')
        suffix.append('')
        startyear.append(run_startyear)
        nyears.append(nyears_final)
        depends=[-1]
        walltime.append(walltime_final)
    else:
        if (nyears_ad > 0):
            compsets.append(compset_type+'1850'+compset_base.replace('CNP','CN'))  #ad_spinup
            suffix.append('ad_spinup')
            startyear.append(1)
            walltime.append(walltime_ad)
            nyears.append(nyears_ad)
        if (nyears_final > 0):
            compsets.append(compset_type+'1850'+compset_base)  #Final spinup
            suffix.append('')
            startyear.append(int(str(external_init['refdate'])[:4]) if branch_manifest else 1)
            nyears.append(nyears_final)
            walltime.append(walltime_final)
        if (nyears_trans != 0):
            compsets.append(compset_type+'20TR'+compset_base)  #Transient
            suffix.append('')
            startyear.append(run_startyear)
            nyears.append(nyears_trans)
            walltime.append(walltime_trans)
        if nyears != expected_stage_nyears(nyears_ad, nyears_final, nyears_trans):
            print('Error: stage nyears %s does not match created cases (expected %s).'
                  % (nyears, expected_stage_nyears(nyears_ad, nyears_final, nyears_trans)))
            sys.exit(1)
        depends = np.cumsum(np.ones([len(compsets)],int))-2
        if (twophase):                            #add the phase 2 compset and case info
            compsets.append(compset_type+'20TR'+compset_base)  #Transient phase 2
            nyears.append(nyears[-1])
            suffix.append('phase2')
            depends = np.append(depends, depends[-1]+1)
            startyear.append(run_startyear)
    istreatment=np.zeros([len(compsets)],int)
    ncases_pretreatment = len(compsets)

    ensemble=False
    if (parm_list != ''):
        ensemble=True

    # Add treatment cases
    for t in treatments:
        nyears.append(treatment_options[t]['nyears'])
        istreatment = np.append(istreatment, 1)
        depends = np.append(depends, ncases_pretreatment-1)
        compsets.append(compsets[-1])
        suffix.append(treatment_options[t]['name'])
        startyear.append(startyear[ncases_pretreatment-1]+ nyears[ncases_pretreatment-1])
    if efc_manifest is not None and (len(compsets) != 2 or
            not compsets[0].startswith('I1850') or not compsets[1].startswith('I20TR')):
        raise ValueError('EFC manifest supports only final-spinup and dependent historical cases')

    print('\nELM simulation info:')
    multisite_scripts=[]
    for c in range(0,len(compsets)):
        print('Compset '+str(c+1)+': '+compsets[c])
        print('   Simulation starting year: '+str(startyear[c]))
        if (nyears[c] > 0):
            print('   Simulation length:        '+str(nyears[c]))
        if '1850' in compsets[c]:
            print('Cycling ', str(nyear_spinup_cycle) ,' years of forcing data')
        multisite_scripts.append('')
        if (istreatment[c]):
            tname = suffix[c]
            print('   Treatment:                '+tname)
        print('\n')
    if (ensemble):
        print('Ensemble size:  '+str(nsamples))
        print('Parameter list: '+parm_list+'\n')

    nsites = len(sites)
    jobnum = np.zeros(len(compsets),int)  #list of submitted job ids

    site_s = 0
    for site in sites:
      cases={}
      ncases = len(compsets)  #how many cases we are running
      scriptdir=os.getcwd()

      for c in range(0,ncases):
        mysuffix = '_'.join(filter(None,[suffix[c],case_suffix]))
        if mysuffix != "":
            mysuffix = "_" + mysuffix

        # Phase 03B-B: if external startup-finidat is requested for the transient
        # stage, override its start year up front so create_case (RUN_STARTDATE)
        # and get_forcing both use the external restart's year (e.g. 2019),
        # independent of trans_startyear.
        if (external_init.get('mode') == 'startup_finidat' and ('20TR' in compsets[c]) and not istreatment[c]):
            _ext_fin = str(external_init.get('finidat', ''))
            _ext_sy = external_init.get('start_year', 0)
            try:
                _ext_sy = int(_ext_sy)
            except (TypeError, ValueError):
                _ext_sy = 0
            if (_ext_sy <= 0):
                # parse YYYY from ...elm.r.YYYY-MM-DD-SSSSS.nc
                try:
                    _ext_sy = int(_ext_fin[-19:-15])
                except (ValueError, IndexError):
                    _ext_sy = startyear[c]
            startyear[c] = _ext_sy

        cases[c] = model_ELM.ELMcase(caseid='',compset=compsets[c], site=site, \
            caseroot=caseroot,runroot=runroot,inputdata=inputdata,modelroot=modelroot, \
            machine=machine, exeroot=exeroot, suffix=mysuffix, queue=queue, project=project,  \
            res=res, nyears=nyears[c],startyear=startyear[c], region_name=region_name, \
            lat_bounds=lat_bounds, lon_bounds=lon_bounds, np=numproc, point_list=point_list, \
            olmtdir=scriptdir, olmtcondaenv=olmt_conda)
        if branch_manifest is not None and c == 0:
            cases[c].branch_manifest = branch_manifest
            cases[c].branch_refcase = str(external_init['refcase'])
            cases[c].branch_refdate = str(external_init['refdate'])
        if branch_manifest is not None:
            cases[c].strict_member_paths = True
            cases[c].selected_members = selected_members
            cases[c].ensemble_memory = str(cfg['ensemble'].get('memory', ''))
            cases[c].per_variable_only = bool(cfg['ensemble'].get('per_variable_only', False))
            cases[c].postproc_workers = int(cfg['ensemble'].get('postproc_workers', 8))
            cases[c].ensemble_slots_per_node = int(cfg['ensemble'].get('slots_per_node',128))
            if cases[c].postproc_workers < 1 or cases[c].ensemble_slots_per_node < 1:
                raise ValueError('postproc_workers and slots_per_node must be positive')
            cases[c].branch_source_root = external_init['source_root']
            cases[c].branch_protected_roots = external_init['protected_roots']
            cases[c].branch_production_root = external_init['production_root']
        #Save the other site names in first site's cases (for use in multi-site calibration)
        if site == sites[0]:
            cases[c].all_sites = [s for s in sites]
        # Phase 03B-B: propagate prepare-only (no scheduler submission).
        cases[c].prepare_only = bool(args.prepare_only)

        # Create the case
        casename = case_names[site_s]+"_"+cases[c].compset+mysuffix
        if branch_manifest is not None:
            planned_build = exeroot or os.path.join(runroot,casename,'bld')
            assert_safe_branch_paths((os.path.join(caseroot,casename),
                os.path.join(runroot,casename),planned_build),external_init['source_root'],
                external_init['protected_roots'],production_root=external_init['production_root'] or None)
            reject_existing_branch_targets(caseroot,runroot,casename)
        print('Creating case: '+casename+'\n')
        cases[c].create_case(casename=casename, walltime=walltime[c])
        if branch_manifest is not None:
            assert_safe_branch_paths((cases[c].casedir,cases[c].rundir,cases[c].exeroot),
                external_init['source_root'],external_init['protected_roots'],
                production_root=external_init['production_root'] or None)
        cases[c].case_options={}
        if (site != ''):
            cases[c].siteinfo = siteinfo[site]

        # Get the namelist options for this case
        for key in case_options.keys():
            if isinstance(case_options[key], list):
                cases[c].case_options[key] = case_options[key][c]
            else:
                cases[c].case_options[key] = case_options[key]
        # Tianyi Hu added for sourcemods
        cases[c].srcmods = case_options.get("srcmods", "")
        print('SourceMod dir is ', cases[c].srcmods)
        # Standalone EFC sidecar settings (not namelist_options / user_nl_elm).
        cases[c].use_efc_lignin = use_efc_lignin
        cases[c].efc_lignin_file = efc_lignin_file
        if efc_manifest is not None:
            cases[c].efc_mode = 'member_manifest'
            cases[c].efc_manifest = efc_manifest
            cases[c].efc_manifest_path = cfg['efc']['member_manifest']
            cases[c].efc_manifest_sha256 = cfg['efc']['member_manifest_sha256']
            cases[c].efc_stage = 'spinup' if c == 0 else 'historical'
            cases[c].efc_window = efc_windows[cases[c].efc_stage]
        # Add the treatment options (must be list format)
        if (istreatment[c]):
            tname = suffix[c]
            for key in treatment_options[tname].keys():
                cases[c].case_options[key] = treatment_options[tname][key]
        # Other options
        cases[c].nutrients = nutrients
        cases[c].nutrient_comp = nutrient_comp
        cases[c].soil_decomp = soil_decomp
        if (use_fates):
            cases[c].fates_pft=fates_pft
            cases[c].pft_duplicates = pft_duplicates

        # Set the custom parameter files
        if ('fates_paramfile' in case_options):
            cases[c].fates_paramfile = case_options['fates_paramfile']
        if ('paramfile' in case_options):
            cases[c].paramfile = case_options['paramfile']
        if 'parameters' in cfg:
            cases[c].add_parameter = add_parameter
            cases[c].add_fates_parameter = add_fates_parameter
        if 'surface_data' in cfg:
            cases[c].add_surfdata = add_surfdata

        # Get forcing information
        print('Getting forcing information')
        if ('phase2' in suffix[c]):
            # Set the starting year from the last case
            cases[c].startyear = cases[c-1].startyear+cases[c-1].run_n
        if (istreatment[c]):
            tname = suffix[c]
            if 'metdir' in treatment_options[tname].keys():
                metdir = treatment_options[tname]['metdir']
        if (metdir != ''):
            cases[c].get_forcing(mettype=mettype, metdir=metdir, spinup_cycle=nyear_spinup_cycle)
        else:
            cases[c].get_forcing(mettype=mettype)

        # Set the initial data file (if depends on previous case)
        cases[c].dependcase=''
        # Phase 03B-B: external startup-finidat overrides the dependent finidat
        # for the transient stage and severs the spinup initialization dependency.
        use_external_init = external_init.get('mode') == 'startup_finidat' and ('20TR' in compsets[c]) \
            and not istreatment[c]
        if (use_external_init):
            ext_start_year = external_init.get('start_year', 0)
            try:
                ext_start_year = int(ext_start_year)
            except (TypeError, ValueError):
                ext_start_year = 0
            cases[c].set_external_startup_finidat(
                str(external_init.get('finidat', '')),
                start_year=ext_start_year)
            # Break the Slurm submission dependency on the (unexecuted) spinup.
            depends[c] = -1
            # dependcase stays '' so no spinup-based finidat/initialization is used.
        elif (depends[c] >= 0):
            # Set the iniial data file from the last year of the prev case
            finidat_year = startyear[depends[c]]+nyears[depends[c]] 
            cases[c].set_finidat_file(finidat_case=cases[depends[c]].casename, \
                  finidat_year=finidat_year)
            cases[c].dependcase = cases[depends[c]].casename

        # Set postprocessing variables (final case or treatment case)
        if branch_manifest is not None and c == 0 and 'spinup_postprocessing' in cfg:
            section = cfg['spinup_postprocessing']
            cases[c].spinup_annual_only = _as_efc_bool(section.get('annual_only',False),'annual_only')
            cases[c].postproc_vars = section.get('variables', [])
            if cases[c].spinup_annual_only and cases[c].postproc_vars:
                raise ValueError('annual-only final spinup cannot request hourly postprocessing variables')
            cases[c].postproc_startyear = section.get('startyear', startyear[c])
            cases[c].postproc_endyear = section.get('endyear', startyear[c]+nyears[c]-1)
            cases[c].postproc_freq = section.get('frequency', 'hourly')
            cases[c].postproc_pfts = section.get('pfts', [0])
        elif (c == ncases-1 or istreatment[c]) and 'postprocessing' in cfg:
            cases[c].postproc_vars = postproc_vars
            cases[c].postproc_startyear = postproc_startyear
            cases[c].postproc_endyear = postproc_endyear
            cases[c].postproc_freq = postproc_freq
            cases[c].postproc_pfts = postproc_pfts
            # Also get the observations if requested, use postproc
            if (has_obs and site != ''):
                cases[c].obs = {}
                cases[c].obs_err = {}
                for v in obs_vars:
                    if not v in postproc_vars:
                        print('Adding observation variable to postprocessing: '+v)
                        cases[c].postproc_vars.append(v)
                    print('Getting observations for variable: '+v)
                    cases[c].get_fluxnet_obs(site=site,tstep=postproc_freq,ystart=obs_startyear, \
                        yend=obs_endyear,fluxnet_var=v, myobsdir=obs_dir)
        else:
            cases[c].postproc_vars=[]
        print('Postproc_vars: '+str(cases[c].postproc_vars))

        # Set up the case (surface, domain and pftdata)
        print('Setting up case for site: '+site)
        # Tianyi Hu added to avoid incorrectly setup flanduse_timeseries in transient case
        if ('20TR' in compsets[c] and 'flanduse_timeseries' in case_options):
            if (case_options['flanduse_timeseries'] == ''):
                cases[c].nopftdyn = True
        cases[c].setup_case()
        print('Setting up done')
        
        if (c == 0):
            # Get the surface and domain data
            print('Get the surface and domain data')
            cases[c].setup_domain_surfdata(makesurfdat=True,makedomain=True)
        if (ensemble):
            if (site == sites[0] and c == 0):
                # Get the ensemble file from the first site and case
                cases[c].setup_ensemble(parm_list=parm_list,np_ensemble=np_ensemble,nsamples=nsamples, \
                    ensemble_file = ensemble_file, obs=cases[c].obs, obs_err=cases[c].obs_err)
                ensemble_file = cases[c].ensemble_file
            else:
                # Use the ensemble file for subsequent cases and sites
                cases[c].setup_ensemble(parm_list=parm_list,np_ensemble=np_ensemble,nsamples=nsamples, \
                    ensemble_file = ensemble_file, obs=cases[c].obs, obs_err=cases[c].obs_err)
            validate_branch_sample_shape(cases[c].samples, cases[c].nparms_ensemble,
                                         nsamples, branch_manifest is not None)
        if ('20TR' in compsets[c] and not use_fates):
            # Get the dynamic PFT data
            cases[c].mask_grid = cases[0].mask_grid          #Get the mask from the first case
            cases[c].setup_domain_surfdata(makepftdyn=True)

        # Build the case
        print('Building case')
        cases[c].build_case()
    
        # Submit the case (or, in --prepare-only mode, generate scripts+pickle
        # WITHOUT submitting any scheduler job).
        print('Preparing case' if args.prepare_only else 'Submitting case')
        jobnum_depend=-1
        if (depends[c] >= 0):
            jobnum_depend = jobnum[depends[c]]
        # Set exeroot for all subsequent cases/sites so we don't have to rebuild
        if (depends[c] < 0 and site == sites[0]):
            exeroot = cases[c].exeroot
        if (ensemble):
            if branch_manifest is not None:
                # The ensemble manager launches selected original members.
                # The multisite launcher runs only the template case.
                cases[c].create_ensemble_script(walltime=walltime[c])
                if (args.prepare_only):
                    jobnum[c] = cases[c].prepare_case(multisite_script=cases[c].casedir+'/case.submit_ensemble')
                else:
                    jobnum[c] = cases[c].submit_case(depend=jobnum_depend, ensemble=True)
                    if jobnum[c] <= 0:
                        raise RuntimeError('ensemble stage submission failed: '+cases[c].casename)
            else:
                multisite_scripts[c] = cases[c].create_multisite_script([site], scriptdir, walltime=walltime[c])
                if (args.prepare_only):
                    jobnum[c] = cases[c].prepare_case(multisite_script=multisite_scripts[c])
                else:
                    jobnum[c] = cases[c].submit_case(depend=jobnum_depend, ensemble=ensemble,
                                                     multisite_script=multisite_scripts[c])
        else:
            if (site == sites[0]):
                # Always use the multi-site script even for one site
                multisite_scripts[c] = cases[c].create_multisite_script(sites, scriptdir, walltime=walltime[c])
            if (site == sites[nsites-1]):
                if (args.prepare_only):
                    jobnum[c] = cases[c].prepare_case(multisite_script=multisite_scripts[c])
                else:
                    jobnum[c] = cases[c].submit_case(depend=jobnum_depend, \
                        ensemble=ensemble,multisite_script=multisite_scripts[c])
        # Return to script directory
        os.chdir(scriptdir)
      
      site_s = site_s + 1
    #Todo:  Multi-site/treatment postprocessing/analysis

if __name__ == "__main__":
    main()
