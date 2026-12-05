"""Scheduler-free branch member and dependency contract tests."""
import csv
import subprocess
import time
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from netCDF4 import Dataset
from cftime import DatetimeNoLeap
from netCDF4 import date2num
import numpy as np
import model_ELM
from manage_ensemble import check_run_success
from model_ELM.ensemble import _is_transient_ensemble_case, _ensemble_slurm_time
from elm_olmt_Tianyi import (expected_stage_nyears, reject_ensemble_external_init,
                            resolve_external_mode, validate_branch_sample_shape)
from elm_olmt_Tianyi import reject_existing_branch_targets
from model_ELM.branch_ensemble import (load_branch_manifest, member_numbers,
    stage_branch_member, require_dependent_finidat, inspect_hourly_intervals)
from model_ELM.branch_ensemble import assert_safe_branch_paths
from model_ELM.branch_ensemble import extract_bounded_history
from manage_ensemble import run_postprocessing_only, postprocess_one_member, _init_postprocess_worker, strict_resume_members

CASE = 'ABBY_original_I1850CNPRDCTCBC'
DATE = '0201-01-01'
STAMP = DATE + '-00000'


def make_source(root, mid):
    d = root / mid
    d.mkdir()
    names = [f'{CASE}.elm.r.{STAMP}.nc', f'{CASE}.cpl.r.{STAMP}.nc',
             f'{CASE}.datm.rs1.{STAMP}.bin', f'{CASE}.elm.rh0.{STAMP}.nc',
             f'{CASE}.elm.rh1.{STAMP}.nc']
    for name in names:
        (d / name).write_bytes((mid + name).encode())
    (d / 'rpointer.lnd').write_text('./' + names[0] + '\n')
    (d / 'rpointer.drv').write_text(names[1] + '\n')
    (d / 'rpointer.atm').write_text(f'{CASE}.datm.r.{STAMP}.nc\n' + names[2] + '\n')
    return d


class BranchEnsemble06C1(unittest.TestCase):
    def test_strict_retry_skips_only_verified_prior_members(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            case=SimpleNamespace(strict_member_paths=True,branch_manifest={'g00001':'/source/one'},
                                 runroot=str(root),casename='new_final')
            complete=root/'UQ/new_final/g00001'
            complete.mkdir(parents=True)
            (complete/'cpl.log.1').write_text('retained completion evidence')
            with mock.patch('manage_ensemble.require_completed_member',return_value='cpl.log') as gate:
                self.assertEqual(strict_resume_members(case,[1,237]),([237],[1]))
                gate.assert_called_once_with(case,1)
            with mock.patch('manage_ensemble.require_completed_member',side_effect=RuntimeError('incomplete')):
                with self.assertRaisesRegex(RuntimeError,'incomplete'):
                    strict_resume_members(case,[1,237])
            case.branch_manifest=None
            with self.assertRaisesRegex(ValueError,'strict final-spinup'):
                strict_resume_members(case,[1,237])
            case.branch_manifest={'g00001':'/source/one'}
            complete.rename(root/'UQ/new_final/g00001_old')
            complete.symlink_to(root/'UQ/new_final/g00001_old',target_is_directory=True)
            with self.assertRaisesRegex(ValueError,'symlink'):
                strict_resume_members(case,[1,237])

    def test_recovery_reuses_valid_product_and_preserves_invalid_on_failure(self):
        units='days since 0001-01-01 00:00:00'
        base=float(date2num(DatetimeNoLeap(201,1,1),units,calendar='noleap'))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);case='new_final'
            source=root/(case+'.elm.h1.0201-01-01-03600.nc')
            with Dataset(source,'w') as nc:
                nc.case=case;nc.source_id='pinned';nc.Surface_dataset='surf.nc'
                nc.PFT_physiological_constants_dataset='params.nc'
                nc.createDimension('time',None);nc.createDimension('hist_interval',2)
                nc.createDimension('lndgrid',1)
                t=nc.createVariable('time','f4',('time',));t.units=units;t.calendar='noleap'
                b=nc.createVariable('time_bounds','f8',('time','hist_interval'))
                values=base+np.arange(8760,dtype=float)/24
                b[:,0]=values;b[:,1]=values+1/24
                t[:]=(values+1/24).astype('f4')
                v=nc.createVariable('NPP','f4',('time','lndgrid'))
                v.units='gC/m^2/s';v.cell_methods='time: mean';v[:]=1
            product=root/'NPP.nc'
            self.assertEqual(extract_bounded_history(root,case,'NPP',1,201,201),str(product))
            with mock.patch('model_ELM.branch_ensemble.subprocess.run') as run:
                self.assertEqual(extract_bounded_history(root,case,'NPP',1,201,201,
                                 existing='reuse_or_repair'),str(product))
                run.assert_not_called()
            with Dataset(product,'a') as nc:
                nc['time_bounds'][1000,:]=nc['time_bounds'][999,:]
            before=product.read_bytes()
            with mock.patch('model_ELM.branch_ensemble.subprocess.run',
                            side_effect=subprocess.CalledProcessError(1,'ncrcat')):
                with self.assertRaises(subprocess.CalledProcessError):
                    extract_bounded_history(root,case,'NPP',1,201,201,
                                            existing='reuse_or_repair')
            self.assertEqual(product.read_bytes(),before)
            self.assertFalse(list(root.glob('.NPP.*.nc')))

    def test_postprocessing_only_never_launches_model(self):
        case=SimpleNamespace(strict_member_paths=True,selected_members=[1,237],
                             nsamples=1024,OLMTdir='/tmp/olmt')
        case.create_pkl=mock.Mock()
        with mock.patch('manage_ensemble.require_completed_member',return_value='cpl.log') as gate, \
             mock.patch('manage_ensemble.run_parallel_postprocess') as post, \
             mock.patch('subprocess.Popen') as launch:
            run_postprocessing_only(case,2)
        self.assertEqual(gate.call_count,2)
        post.assert_called_once_with(2)
        launch.assert_not_called()
        self.assertTrue(case.postproc_recovery)
        case.create_pkl.assert_called_once()

    def test_per_variable_mode_skips_aggregate_arrays(self):
        case=SimpleNamespace(per_variable_only=True,postproc_recovery=False,
                             runroot='/new/runs',casename='new_final',
                             postproc_vars=['TSOI','H2OSOI','NPP'],
                             postproc_startyear=201,postproc_endyear=210)
        _init_postprocess_worker(case)
        with mock.patch('manage_ensemble.extract_bounded_history') as extract:
            number,arrays,taxis=postprocess_one_member(237)
        self.assertEqual((number,arrays,taxis),(237,{},None))
        self.assertEqual(extract.call_count,3)
        self.assertTrue(all(call.kwargs['existing']=='error' for call in extract.call_args_list))

    def test_original_manifest_identity_full_population_and_safe_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            original=base/'PPE'; members=original/'ABBY'/'UQ'/CASE
            members.mkdir(parents=True)
            paths={f'g{n:05d}':make_source(members,f'g{n:05d}') for n in (1,2,3)}
            manifest=base/'manifest.csv'
            def write(rows):
                with manifest.open('w',newline='') as handle:
                    writer=csv.writer(handle)
                    writer.writerow(['member_id','restart_dir'])
                    writer.writerows(rows)
            write(paths.items())
            self.assertEqual(len(load_branch_manifest(manifest,CASE,DATE,3,[1,2,3],
                    source_root=original,site='ABBY',require_complete=True)),3)
            write([('g00001',paths['g00002']),('g00002',paths['g00001']),
                   ('g00003',paths['g00003'])])
            with self.assertRaisesRegex(ValueError,'site/case/member'):
                load_branch_manifest(manifest,CASE,DATE,3,[1],
                                     source_root=original,site='ABBY')
            alias=base/'alias';alias.symlink_to(paths['g00001'],target_is_directory=True)
            write([('g00001',alias)])
            with self.assertRaisesRegex(ValueError,'aliased'):
                load_branch_manifest(manifest,CASE,DATE,3,[1],
                                     source_root=original,site='ABBY')
            write([('g00001',paths['g00001']),('g00002',paths['g00001'])])
            with self.assertRaisesRegex(ValueError,'share a resolved'):
                load_branch_manifest(manifest,CASE,DATE,3,[1],
                                     source_root=original,site='ABBY')
            write([('g00001',paths['g00001'])])
            with self.assertRaisesRegex(ValueError,'every original row'):
                load_branch_manifest(manifest,CASE,DATE,3,[1],
                                     source_root=original,site='ABBY',require_complete=True)
            accepted=base/'campaign'/'06c1_pilot'
            production=base/'campaign'/'06c2_native'/'ABBY'
            assert_safe_branch_paths([production/'cases',production/'build',
                                      production/'runs'],original,[accepted],production)
            with self.assertRaisesRegex(ValueError,'protected'):
                assert_safe_branch_paths([accepted/'runs'],original,[accepted],production)
            source_alias=base/'source_alias';source_alias.symlink_to(original,target_is_directory=True)
            with self.assertRaisesRegex(ValueError,'protected'):
                assert_safe_branch_paths([source_alias/'ABBY'/'new'],original,[accepted])

    def test_legacy_omitted_external_mode_and_one_parameter_samples(self):
        external={'target_stage':'transient','finidat':'/source/land.nc'}
        self.assertEqual(resolve_external_mode(external),'startup_finidat')
        self.assertEqual(external['mode'],'startup_finidat')
        validate_branch_sample_shape(np.arange(4),1,4,False)
        with self.assertRaisesRegex(ValueError,'sample matrix shape'):
            validate_branch_sample_shape(np.arange(4),1,4,True)
        validate_branch_sample_shape(np.zeros((18,1024)),18,1024,True)

    def test_existing_branch_case_is_rejected_before_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);cases=root/'cases';runs=root/'runs'
            cases.mkdir();runs.mkdir()
            reject_existing_branch_targets(cases,runs,'new_final')
            (runs/'UQ'/'new_final').mkdir(parents=True)
            with self.assertRaises(FileExistsError):
                reject_existing_branch_targets(cases,runs,'new_final')

    def test_exact_large_offset_hourly_grid_and_boundary_record(self):
        units='days since 0001-01-01 00:00:00'
        base=float(date2num(DatetimeNoLeap(201,1,1),units,calendar='noleap'))
        hours=np.arange(8760,dtype=float)
        bounds=np.column_stack((base+hours/24,base+(hours+1)/24))
        time_values=bounds[:,1].astype('f4')
        selected,count=inspect_hourly_intervals(time_values,bounds,units,'noleap',201,201)
        self.assertEqual(count,8760)
        self.assertEqual(len(selected),8760)

        def rejects(changed,stamps=None):
            with self.assertRaises(ValueError):
                inspect_hourly_intervals(changed[:,1].astype('f4') if stamps is None else stamps,
                                         changed,units,'noleap',201,201)
        shifted=bounds+1/24
        rejects(shifted)  # Old default rtol accepted this at day offset ~73,000.
        gap=bounds.copy();gap[1000:]+=1/24
        rejects(gap)
        duplicate=bounds.copy();duplicate[1000]=duplicate[999]
        rejects(duplicate)
        overlap=bounds.copy();overlap[1000,0]-=1/48
        rejects(overlap)
        stamps=time_values.copy();stamps[1000]=np.float32(stamps[1000]+1/24)
        rejects(bounds,stamps)

        _,first=inspect_hourly_intervals(time_values[:4380],bounds[:4380],
                                          units,'noleap',201,201)
        second=bounds[4380:].copy();second+=1/24
        with self.assertRaises(ValueError):
            inspect_hourly_intervals(second[:,1].astype('f4'),second,units,
                                     'noleap',201,201,first_hour=first)
        extra=np.vstack(([base,base],bounds,[base+365,base+365+1/24]))
        extra_times=extra[:,1].astype('f4')
        indices,count=inspect_hourly_intervals(extra_times,extra,units,
                                               'noleap',201,201)
        self.assertEqual((indices[0],indices[-1],count),(1,8760,8760))

    def test_fifty_year_hourly_grid_has_no_accumulated_clock_drift(self):
        units='days since 0001-01-01 00:00:00'
        base=float(date2num(DatetimeNoLeap(201,1,1),units,calendar='noleap'))
        first=35*365*24
        hours=first+np.arange(365*24,dtype=float)
        bounds=np.column_stack((base+hours/24,base+(hours+1)/24))
        stamps=bounds[:,1].astype('f4')
        selected,count=inspect_hourly_intervals(stamps,bounds,units,
                                                 'noleap',201,250,first_hour=first)
        self.assertEqual((len(selected),count),(365*24,first+365*24))
        shifted=bounds.copy()
        shifted[100]+=2e-6
        with self.assertRaisesRegex(ValueError,'shift, gap, duplicate, or overlap'):
            inspect_hourly_intervals(shifted[:,1].astype('f4'),shifted,units,
                                     'noleap',201,250,first_hour=first)

    def test_shared_branch_uses_requested_stage_walltime(self):
        case=SimpleNamespace(queue='shared', strict_member_paths=True,
                             case_walltime='01:20:00', compset='I1850CNPRDCTCBC',
                             casename='site_final')
        self.assertEqual(_ensemble_slurm_time(case), '01:20:00')
        case.compset='I20TRCNPRDCTCBC'
        case.case_walltime='01:00:00'
        self.assertEqual(_ensemble_slurm_time(case), '01:00:00')
        case.strict_member_paths=False
        self.assertEqual(_ensemble_slurm_time(case), '04:00:00')

    def test_terminal_gate_requires_new_readable_component_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = SimpleNamespace(runroot=tmp, casename='new_final',
                                   startyear=201, run_n=10,
                                   strict_member_paths=True)
            directory = Path(tmp)/'UQ'/'new_final'/'g00237'
            directory.mkdir(parents=True)
            prefix = 'new_final.'
            stamp = '.0211-01-01-00000'
            elm = directory/(prefix+'elm.r'+stamp+'.nc')
            cpl = directory/(prefix+'cpl.r'+stamp+'.nc')
            datm = directory/(prefix+'datm.rs1'+stamp+'.bin')
            # Leave room for filesystems with coarse timestamp resolution.
            started = time.time_ns() - 2_000_000_000
            self.assertFalse(check_run_success(237, case, started_ns=started))
            with Dataset(elm, 'w') as nc:
                nc.createDimension('levgrnd', 15)
                nc.createVariable('totsomc', 'f8', ('levgrnd',))[:] = 1
            with Dataset(cpl, 'w') as nc:
                nc.createDimension('time', 1)
            datm.write_bytes(b'stream state')
            self.assertTrue(check_run_success(237, case, started_ns=started))
            self.assertFalse(check_run_success(237, case, started_ns=time.time_ns()+1))
            cpl.write_bytes(b'not a NetCDF')
            self.assertFalse(check_run_success(237, case, started_ns=started))

    def test_stage_specific_annual_and_hourly_history(self):
        case = model_ELM.ELMcase.__new__(model_ELM.ELMcase)
        case.branch_manifest = {'g00001': '/original/member'}
        case.compset = 'I1850CNPRDCTCBC'
        case.case_options = {'use_vertsoilc': '.true.'}
        case.postproc_vars = ['TSOI','H2OSOI','NPP']
        captured = {}
        case.customize_namelist = lambda variable,value: captured.__setitem__(variable,value)
        case.set_histvars(spinup=True)
        self.assertIn("'TOTSOMC'", captured['hist_fincl1'])
        self.assertIn("'TOTSOMN'", captured['hist_fincl1'])
        self.assertEqual(captured['hist_fincl2'], "'TSOI','H2OSOI','NPP'")
        self.assertEqual(captured['hist_nhtfrq'], '-8760,-1')
        self.assertEqual(captured['hist_mfilt'], '1,8760')
        self.assertEqual(captured['hist_dov2xy'], '.true.,.true.')

    def test_branch_spinup_name_does_not_trigger_transient(self):
        case = model_ELM.ELMcase.__new__(model_ELM.ELMcase)
        case.casename = 'ABBY_transitional_I1850CNPRDCTCBC'
        case.compset = 'I1850CNPRDCTCBC'
        case.branch_manifest = {'g00001': '/original/member'}
        self.assertFalse(case.is_transient_stage())
        self.assertFalse(_is_transient_ensemble_case(case))
        case.branch_manifest = None
        self.assertTrue(case.is_transient_stage())

    def test_rows_and_stage_order(self):
        self.assertEqual(member_numbers('g00001,g00237', 1024), [1, 237])
        self.assertEqual(expected_stage_nyears(0, 10, 7), [10, 7])
        with self.assertRaises(ValueError):
            member_numbers('g00001,g00001', 1024)
        with self.assertRaises(ValueError):
            member_numbers('g01025', 1024)
        with self.assertRaises(SystemExit):
            reject_ensemble_external_init('old-parameters.txt', True)

    def test_staging_preserves_source_and_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = root / 'original'
            original.mkdir()
            first = make_source(original, 'g00001')
            other = make_source(original, 'g00237')
            manifest = root / 'manifest.csv'
            with manifest.open('w', newline='') as handle:
                writer = csv.writer(handle)
                writer.writerow(['member_id', 'restart_dir'])
                writer.writerows([('g00001', first), ('g00237', other)])
            mapping = load_branch_manifest(manifest, CASE, DATE, 1024, [1, 237])
            dest = root / 'campaign' / 'g00237'
            dest.mkdir(parents=True)
            before = {p.name: p.read_bytes() for p in other.iterdir()}
            case = SimpleNamespace(branch_manifest=mapping, branch_refcase=CASE, branch_refdate=DATE)
            self.assertEqual(len(stage_branch_member(case, 237, dest)), 5)
            self.assertEqual({p.name: p.read_bytes() for p in other.iterdir()}, before)
            self.assertTrue((dest / 'rpointer.atm').read_text().splitlines()[1].endswith('.bin'))
            self.assertFalse((dest / f'{CASE}.datm.r.{STAMP}.nc').exists())
            with self.assertRaises(ValueError):
                stage_branch_member(case, 237, dest)

    def test_missing_stream_and_future_finidat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = make_source(root, 'g00001')
            (source / f'{CASE}.datm.rs1.{STAMP}.bin').unlink()
            manifest = root / 'manifest.csv'
            manifest.write_text('member_id,restart_dir\ng00001,' + str(source) + '\n')
            with self.assertRaisesRegex(ValueError, 'required branch restart'):
                load_branch_manifest(manifest, CASE, DATE, 1024, [1])
            (source / f'{CASE}.datm.rs1.{STAMP}.bin').write_bytes(b'stream state')
            (source / f'{CASE}.elm.rh1.{STAMP}.nc').unlink()
            with self.assertRaisesRegex(ValueError, 'required branch restart'):
                load_branch_manifest(manifest, CASE, DATE, 1024, [1])
            case = SimpleNamespace(runroot=str(root), dependcase='new_final',
                                   finidat='new_final.elm.r.0211-01-01-00000.nc', finidat_yst='0211')
            with self.assertRaises(FileNotFoundError):
                require_dependent_finidat(case, 237)
            expected = root / 'UQ' / 'new_final' / 'g00237' / case.finidat
            expected.parent.mkdir(parents=True)
            with Dataset(expected,'w') as nc:
                nc.createDimension('levgrnd',15)
                nc.createVariable('totsomc','f8',('levgrnd',))[:]=1
            self.assertEqual(require_dependent_finidat(case, 237), str(expected))


if __name__ == '__main__':
    unittest.main()
