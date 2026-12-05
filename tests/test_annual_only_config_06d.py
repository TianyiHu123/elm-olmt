"""Real INI parsing and annual-only history regression; no case creation."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from elm_olmt_Tianyi import load_config, validate_spinup_postprocessing
from model_ELM.set_histvars import set_histvars


class AnnualOnlyConfig(unittest.TestCase):
    def config(self, line='variables =', annual='True'):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'production.cfg'
            path.write_text('[machine]\nqueue = regular\n'
                            '[run_lengths]\nnyears_ad = 0\nnyears_final = 50\n'
                            'nyears_trans = 7\n'
                            '[spinup_postprocessing]\n'
                            f'annual_only = {annual}\n{line}\n'
                            '[postprocessing]\nvariables = GPP, TSOI\n')
            return load_config(path)

    def test_empty_whitespace_and_omitted_variables(self):
        for line in ('variables =', 'variables =   ', ''):
            with self.subTest(line=line):
                cfg = self.config(line)
                self.assertEqual(cfg['spinup_postprocessing'].get('variables', []), [])
                validate_spinup_postprocessing(cfg)
                self.assertEqual(cfg['run_lengths']['nyears_final'], 50)
                self.assertEqual(cfg['postprocessing']['variables'], ['GPP', 'TSOI'])
                values = {}
                case = SimpleNamespace(branch_manifest={'g00001': 'source'},
                    spinup_annual_only=cfg['spinup_postprocessing']['annual_only'],
                    postproc_vars=cfg['spinup_postprocessing'].get('variables', []),
                    case_options={'use_vertsoilc': '.true.'},
                    compset='I1850CNPRDCTCBC',
                    customize_namelist=lambda variable, value: values.__setitem__(variable, value))
                set_histvars(case, spinup=True)
                self.assertEqual(values['hist_nhtfrq'], '-8760')
                self.assertEqual(values['hist_mfilt'], '1')
                self.assertNotIn('hist_fincl2', values)
                self.assertIn("'TOTSOMC'", values['hist_fincl1'])
                self.assertIn("'TOTSOMN'", values['hist_fincl1'])

    def test_nonempty_and_conflicting_lists(self):
        for line, expected in (('variables = K_LITR3', ['K_LITR3']),
                               ('variables = K_LITR3, O_SCALAR', ['K_LITR3', 'O_SCALAR'])):
            with self.subTest(line=line):
                cfg = self.config(line, annual='False')
                self.assertEqual(cfg['spinup_postprocessing']['variables'], expected)
                validate_spinup_postprocessing(cfg)
                cfg['spinup_postprocessing']['annual_only'] = True
                with self.assertRaisesRegex(ValueError, 'hourly postprocessing'):
                    validate_spinup_postprocessing(cfg)


if __name__ == '__main__':
    unittest.main()
