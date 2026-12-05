"""Scheduler-free member/stage EFC interface checks."""
import csv
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

import numpy as np
from netCDF4 import Dataset

from model_ELM.efc_manifest import (load_efc_manifest, member_sidecar_text,
                                    sha256, verify_member_sidecar)
from model_ELM.branch_ensemble import assert_safe_branch_paths
from elm_olmt_Tianyi import parse_efc_config
from model_ELM.set_histvars import set_histvars
from model_ELM.ensemble import _wrap_e3sm_stdio
from manage_ensemble import run_postprocessing_only


class MemberManifest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/'forcing';self.site='TEST'
        (self.root/self.site/'manifest').mkdir(parents=True)
        self.windows={'spinup':('0201-01-01','0201-12-31'),
                      'historical':('2021-01-01','2022-12-31')}
        self.reference=self.root/self.site/'manifest/shared_reference.json'
        self.reference.write_text(json.dumps({'site':self.site,'reference_id':'ref',
                                             'soil_layer':[1,2,3],
                                             'soil_node_depth_cm':[1.0,2.0,3.0]}))
        refsha=sha256(self.reference)
        self.rows=[]
        for n in range(1,422):
            mid=f'g{n:05d}';row={'site':self.site,'member_id':mid,'sample_row':str(n),
                'reference_id':'ref','reference_sha256':refsha,
                'spinup_start':'0201-01-01','spinup_end':'0201-12-31','spinup_days':'365',
                'historical_start':'2021-01-01','historical_end':'2022-12-31',
                'historical_end_exclusive':'2023-01-01','historical_days':'730'}
            for stage,years in (('spinup',1),('historical',2)):
                start,end=self.windows[stage]
                path=self.root/self.site/'members'/mid/f'efc_lignin_{stage}_{start[:4]}_{end[:4]}.nc'
                row[stage+'_efc_lignin_file']=str(path)
                row[stage+'_sha256']='0'*64
                if n in (1,421):
                    path.parent.mkdir(parents=True,exist_ok=True)
                    with Dataset(path,'w') as ds:
                        ds.createDimension('time',365*years);ds.createDimension('levdcmp',3)
                        t=ds.createVariable('time','f8',('time',));t.units=f'days since {start} 00:00:00';t.calendar='noleap'
                        t[:]=np.arange(365*years)
                        ds.createVariable('levdcmp','i4',('levdcmp',))[:]=[1,2,3]
                        ds.createVariable('soil_node_depth_cm','f8',('levdcmp',))[:]=[1.0,2.0,3.0]
                        ds.createVariable('efc_lignin_scalar','f8',('time','levdcmp'))[:]=0.5
                        ds.site=self.site;ds.member_id=mid;ds.sample_row=n;ds.stage=stage
                        ds.reference_id='ref';ds.reference_sha256=refsha
                    row[stage+'_sha256']=sha256(path)
            self.rows.append(row)
        self.csv=self.root/self.site/'manifest/forcing_members.csv'
        self.write_rows()

    def write_rows(self):
        with self.csv.open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=self.rows[0].keys())
            writer.writeheader();writer.writerows(self.rows)
        self.csvsha=sha256(self.csv)

    def load(self, selected=(1,421), full=True):
        return load_efc_manifest(str(self.csv),self.csvsha,str(self.root),self.site,
                                 421,selected,self.windows,full)

    def test_original_row_and_distinct_stage_files(self):
        rows=self.load()
        self.assertEqual(len(rows),421)
        self.assertEqual(rows['g00421']['sample_row'],'421')
        self.assertNotEqual(rows['g00421']['spinup_efc_lignin_file'],
                            rows['g00421']['historical_efc_lignin_file'])
        self.assertNotEqual(rows['g00001']['spinup_efc_lignin_file'],
                            rows['g00421']['spinup_efc_lignin_file'])
        case=SimpleNamespace(efc_mode='member_manifest',site=self.site,
            efc_manifest=rows,efc_manifest_path=str(self.csv),efc_manifest_sha256=self.csvsha,
            efc_stage='historical')
        run=Path(self.tmp.name)/'run';run.mkdir()
        verify_member_sidecar(case,421,run,write=True)
        self.assertEqual((run/'efc_lignin.nml').read_text(),
                         member_sidecar_text(rows['g00421']['historical_efc_lignin_file']))
        (run/'efc_lignin.nml').write_text('use_efc_lignin = .false.')
        with self.assertRaises(ValueError):verify_member_sidecar(case,421,run)

    def test_rejections(self):
        self.load(selected=(421,))
        for defect in ('missing','row','swapped','alias','bad_sha','wrong_date','wrong_ref'):
            with self.subTest(defect=defect):
                original=[r.copy() for r in self.rows]
                if defect=='missing':self.rows.pop()
                elif defect=='row':self.rows[-1]['sample_row']='420'
                elif defect=='swapped':self.rows[-1]['spinup_efc_lignin_file']=self.rows[0]['spinup_efc_lignin_file']
                elif defect=='alias':self.rows[-1]['spinup_efc_lignin_file']+= '/../'+Path(self.rows[-1]['spinup_efc_lignin_file']).name
                elif defect=='bad_sha':self.rows[-1]['spinup_sha256']='f'*64
                elif defect=='wrong_date':self.rows[-1]['historical_end']='2023-12-31'
                else:self.rows[-1]['reference_id']='other'
                self.write_rows()
                with self.assertRaises((ValueError,FileNotFoundError)):self.load()
                self.rows=original;self.write_rows()
        with self.assertRaises(ValueError):
            load_efc_manifest(str(self.csv),'f'*64,str(self.root),self.site,421,[421],self.windows,True)

    def test_modes_and_fresh_build_guard(self):
        self.assertEqual(parse_efc_config({}),(False,''))
        self.assertEqual(parse_efc_config({'efc':{'use_efc_lignin':False}}),(False,''))
        with self.assertRaises(ValueError):parse_efc_config({'efc':{'use_efc_lignin':True,
            'mode':'member_manifest','member_manifest':'a','member_manifest_sha256':'b',
            'forcing_root':'c','efc_lignin_file':'d'}})
        target=Path(self.tmp.name)/'pilot';case=target/'cases/TEST/case';run=target/'TEST/case';build=run/'bld'
        assert_safe_branch_paths((case,run,build),self.root,production_root=target)
        with self.assertRaises(ValueError):
            assert_safe_branch_paths((case,run,self.root/'unsafe/bld'),self.root,production_root=target)
        target.mkdir();alias=Path(self.tmp.name)/'alias';alias.symlink_to(target)
        with self.assertRaises(ValueError):
            assert_safe_branch_paths((alias/'cases/TEST/case',run,build),self.root,production_root=target)

    def test_annual_only_branch_has_one_valid_tape(self):
        values={}
        case=SimpleNamespace(branch_manifest={'g00001':'source'},spinup_annual_only=True,
            postproc_vars=[],case_options={'use_vertsoilc':'.true.'},
            compset='I1850CNPRDCTCBC',customize_namelist=lambda variable,value:values.__setitem__(variable,value))
        set_histvars(case,spinup=True)
        self.assertIn('TOTSOMC',values['hist_fincl1'])
        self.assertIn('TOTSOMN',values['hist_fincl1'])
        self.assertNotIn('hist_fincl2',values)
        self.assertEqual(values['hist_nhtfrq'],'-8760')
        self.assertEqual(values['hist_mfilt'],'1')

    def test_compact_efc_reader_capture(self):
        command=_wrap_e3sm_stdio('e3sm.exe',capture_efc=True)
        self.assertIn('efc_reader.log',command)
        self.assertIn('grep -v --line-buffered "PIO: WARNING"',command)
        self.assertNotIn('efc_reader.log',_wrap_e3sm_stdio('e3sm.exe'))

    def test_annual_only_postprocessing_keeps_original_rows_without_h1(self):
        save=Mock()
        case=SimpleNamespace(strict_member_paths=True,selected_members=[1,421],
            nsamples=1024,postproc_vars=[],OLMTdir='/tmp',create_pkl=save)
        with patch('manage_ensemble.require_completed_member') as completed,\
             patch('manage_ensemble.run_parallel_postprocess') as hourly:
            run_postprocessing_only(case,2)
        self.assertEqual(completed.call_count,2)
        hourly.assert_not_called()
        self.assertEqual(case.output_member_ids,['g00001','g00421'])
        self.assertEqual(case.output_sample_rows,[1,421])
        save.assert_called_once()


if __name__=='__main__':unittest.main()
