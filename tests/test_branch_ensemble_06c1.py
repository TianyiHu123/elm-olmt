"""Scheduler-free branch member and dependency contract tests."""
import csv
import time
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from netCDF4 import Dataset
import model_ELM
from manage_ensemble import check_run_success
from model_ELM.ensemble import _is_transient_ensemble_case, _ensemble_slurm_time
from elm_olmt_Tianyi import expected_stage_nyears, reject_ensemble_external_init
from model_ELM.branch_ensemble import load_branch_manifest, member_numbers, stage_branch_member, require_dependent_finidat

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
            expected.write_bytes(b'new private terminal checkpoint')
            self.assertEqual(require_dependent_finidat(case, 237), str(expected))


if __name__ == '__main__':
    unittest.main()
