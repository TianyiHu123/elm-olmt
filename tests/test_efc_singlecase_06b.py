"""Phase 06B: single-case EFC sidecar generation and compact logging.

Lightweight: no CIME case creation, no build, no model execution, no sbatch.
Covers:
  * [efc] parse: missing section, explicit OFF, explicit ON, missing ON file
  * sidecar write: OFF overwrites stale ON; ON writes resolved path
  * settings are not treated as user_nl_elm keys
  * generated launcher restages sidecar after preview_namelists
  * compact logging writes e3sm_error.txt (not e3sm_log.txt / e3sm_err.txt)
  * ensemble + external-init guard remains in force
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import elm_olmt_Tianyi as drv  # noqa: E402
import model_ELM  # noqa: E402
from model_ELM.ensemble import (  # noqa: E402
    E3SM_ERROR_LOG,
    _wrap_e3sm_stdio,
)


def _bare_case(casedir, rundir=''):
    c = model_ELM.ELMcase.__new__(model_ELM.ELMcase)
    c.casedir = casedir
    c.rundir = rundir
    c.use_efc_lignin = False
    c.efc_lignin_file = ''
    c.casename = 'ABBY_test_I20TRCNPRDCTCBC'
    c.site = 'ABBY'
    c.caseroot = os.path.dirname(casedir)
    c.runroot = '/tmp/runroot'
    c.exeroot = '/tmp/exe'
    c.OLMTdir = '/tmp/olmt'
    c.np = 1
    c.queue = 'shared'
    c.project = 'm4803'
    c.machine = 'pm-cpu'
    c.noslurm = False
    c.case_options = {}
    c.external_finidat = ''
    c.compset = 'I20TRCNPRDCTCBC'
    c.postproc_vars = []
    c.OLMT_condaenv = 'OLMT_pm_TianyiPY311'
    return c


def _write_cfg(text):
    d = tempfile.mkdtemp()
    p = os.path.join(d, 'cfg.cfg')
    with open(p, 'w') as f:
        f.write(text)
    return p


class ParseEfcConfigTests(unittest.TestCase):
    def test_missing_section_defaults_off(self):
        cfg = drv.load_config(_write_cfg('[machine]\nmachine_name = pm-cpu\n'))
        use, path = drv.parse_efc_config(cfg)
        self.assertFalse(use)
        self.assertEqual(path, '')

    def test_explicit_off_does_not_require_file(self):
        cfg = drv.load_config(_write_cfg(
            '[efc]\nuse_efc_lignin = false\n'
            'efc_lignin_file = /does/not/need/to/exist.nc\n'
        ))
        use, path = drv.parse_efc_config(cfg)
        self.assertFalse(use)
        self.assertEqual(path, '')

    def test_explicit_off_fortran_false(self):
        cfg = drv.load_config(_write_cfg('[efc]\nuse_efc_lignin = .false.\n'))
        use, path = drv.parse_efc_config(cfg)
        self.assertFalse(use)
        self.assertEqual(path, '')

    def test_explicit_on_requires_existing_file(self):
        with self.assertRaises(SystemExit):
            drv.parse_efc_config({'efc': {
                'use_efc_lignin': True,
                'efc_lignin_file': '/does/not/exist_efc.nc',
            }})

    def test_explicit_on_resolves_absolute_path(self):
        with tempfile.TemporaryDirectory() as d:
            nc = os.path.join(d, 'force.nc')
            open(nc, 'w').write('x')
            cfg = drv.load_config(_write_cfg(
                '[efc]\nuse_efc_lignin = true\nefc_lignin_file = %s\n' % nc
            ))
            use, path = drv.parse_efc_config(cfg)
            self.assertTrue(use)
            self.assertEqual(path, os.path.abspath(nc))

    def test_on_empty_file_exits(self):
        with self.assertRaises(SystemExit):
            drv.parse_efc_config({'efc': {'use_efc_lignin': True}})


class SidecarStagingTests(unittest.TestCase):
    def test_off_sidecar_has_no_file_path(self):
        with tempfile.TemporaryDirectory() as d:
            case = os.path.join(d, 'case')
            run = os.path.join(d, 'run')
            os.makedirs(case)
            os.makedirs(run)
            c = _bare_case(case, run)
            text = c.efc_namelist_text()
            self.assertIn('use_efc_lignin = .false.', text)
            self.assertNotIn('efc_lignin_file', text)
            self.assertIn('&efc_lignin_inparm', text)
            c.stage_efc_namelist()
            for p in (os.path.join(case, 'efc_lignin.nml'),
                      os.path.join(run, 'efc_lignin.nml')):
                body = open(p).read()
                self.assertIn('use_efc_lignin = .false.', body)
                self.assertNotIn('efc_lignin_file', body)

    def test_off_overwrites_stale_on_sidecar(self):
        with tempfile.TemporaryDirectory() as d:
            case = os.path.join(d, 'case')
            run = os.path.join(d, 'run')
            os.makedirs(case)
            os.makedirs(run)
            stale = ("&efc_lignin_inparm\n"
                     "  use_efc_lignin  = .true.\n"
                     "  efc_lignin_file = '/old/on.nc'\n/\n")
            for p in (os.path.join(case, 'efc_lignin.nml'),
                      os.path.join(run, 'efc_lignin.nml')):
                open(p, 'w').write(stale)
            c = _bare_case(case, run)
            c.use_efc_lignin = False
            c.stage_efc_namelist()
            body = open(os.path.join(run, 'efc_lignin.nml')).read()
            self.assertIn('use_efc_lignin = .false.', body)
            self.assertNotIn('/old/on.nc', body)
            self.assertNotIn('.true.', body)

    def test_on_sidecar_writes_resolved_path(self):
        with tempfile.TemporaryDirectory() as d:
            case = os.path.join(d, 'case')
            run = os.path.join(d, 'run')
            os.makedirs(case)
            os.makedirs(run)
            nc = os.path.join(d, 'optA.nc')
            open(nc, 'w').write('x')
            c = _bare_case(case, run)
            c.use_efc_lignin = True
            c.efc_lignin_file = nc
            c.stage_efc_namelist()
            body = open(os.path.join(run, 'efc_lignin.nml')).read()
            self.assertIn('use_efc_lignin  = .true.', body)
            self.assertIn("efc_lignin_file = '" + os.path.abspath(nc) + "'", body)

    def test_efc_keys_excluded_from_namelist_options(self):
        src = Path(model_ELM.main.__file__).read_text()
        self.assertIn("'REST_N'", src)
        self.assertIn("'use_efc_lignin'", src)
        self.assertIn("'efc_lignin_file'", src)
        self.assertIn('keys_exclude', src)


class CompactLoggingTests(unittest.TestCase):
    def test_wrap_discards_stdout_and_filters_pio_only(self):
        wrapped = _wrap_e3sm_stdio('srun -n 1 -c 1 /tmp/e3sm.exe')
        self.assertIn('>/dev/null', wrapped)
        self.assertIn('grep -v --line-buffered "PIO: WARNING"', wrapped)
        self.assertIn('> ' + E3SM_ERROR_LOG, wrapped)
        self.assertNotIn('e3sm_log.txt', wrapped)
        self.assertNotIn('e3sm_err.txt', wrapped)
        # Must not use a broad "lines containing error" filter.
        self.assertNotIn('grep .*error', wrapped)

    def test_generated_launcher_restages_sidecar_and_compact_log(self):
        with tempfile.TemporaryDirectory() as d:
            case = os.path.join(d, 'ABBY_test_I20TRCNPRDCTCBC')
            os.makedirs(case)
            open(os.path.join(case, 'software_environment.txt'), 'w').write(
                'LD_LIBRARY_PATH=/tmp/lib\n')
            c = _bare_case(case, os.path.join(d, 'run'))
            c.casedir = case
            c.caseroot = d
            c.runroot = d
            c.casename = 'ABBY_test_I20TRCNPRDCTCBC'
            here = os.getcwd()
            try:
                with mock.patch.object(type(c), 'xmlquery', return_value='128', create=True), \
                     mock.patch('os.system'):
                    script = c.create_multisite_script(['ABBY'], d, walltime='00:30:00')
            finally:
                os.chdir(here)
            text = open(script).read()
            self.assertIn('./preview_namelists', text)
            preview_at = text.index('./preview_namelists')
            restage_at = text.index('cp -f efc_lignin.nml')
            srun_at = text.index('srun -n')
            self.assertGreater(restage_at, preview_at)
            self.assertGreater(srun_at, restage_at)
            self.assertIn('e3sm_error.txt', text)
            self.assertNotIn('e3sm_log.txt', text)
            self.assertIn('e3sm_pids+=($!)', text)
            self.assertIn('wait $pid || e3sm_status=1', text)
            self.assertIn('Aborting post-processing', text)


class StageLengthTests(unittest.TestCase):
    def test_trans_only_has_no_ghost_zero(self):
        self.assertEqual(drv.expected_stage_nyears(0, 0, 6), [6])

    def test_full_spinup_chain(self):
        self.assertEqual(drv.expected_stage_nyears(200, 200, 6), [200, 200, 6])


class EnsembleGuardTests(unittest.TestCase):
    def test_ensemble_plus_external_init_still_aborts(self):
        with self.assertRaises(SystemExit):
            drv.reject_ensemble_external_init('/tmp/parm_list', True)

    def test_single_case_external_init_allowed(self):
        drv.reject_ensemble_external_init('', True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
