from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from core.research_data_api import execute, payload_hash

ROOT=Path(__file__).resolve().parents[1]


def request(operation,payload):
    return {'contract':'ResearchDataRequestV1','schema_version':'1.0.0','operation':operation,
            'input_hash':payload_hash(payload),'payload':payload}


def source(identifier,values):
    return {'id':identifier,'name':identifier,'source':'TEST ONLY','test_only':True,'category':'Imported','frequency':'M','unit':'index',
            'points':[{'date':f'2024-{i+1:02d}-28','value':value,'available':f'2024-{i+1:02d}-28T12:00:00+00:00'} for i,value in enumerate(values)]}


class DataApiTests(unittest.TestCase):
    def test_catalog_exposes_source_backed_series_and_no_platform_storage(self):
        result=execute(request('catalog',{}))['result']
        self.assertEqual(len(result['series']),21)
        self.assertIn('twse_00981A_close',{row['id'] for row in result['series']})
        self.assertTrue(all(row['points'] for row in result['series']))

    def test_hash_mismatch_and_nonfinite_inputs_fail(self):
        item=request('preview',{'text':'date,x\n2024-01,1'})
        item['payload']['text']='tampered'
        with self.assertRaises(ValueError):execute(item)
        with self.assertRaises(ValueError):payload_hash({'invalid':float('nan')})

    def test_csv_acquisition_and_unknown_vintage_survive_import(self):
        payload={'text':'date,x,release\n2024-01-02,1,2024-01-02T12:00:00+00:00',
                 'filename':'input.csv','date_column':'date','columns':['x'],'available_column':'release','source':'vendor','unit':'index','frequency':'D'}
        imported=execute(request('import',payload))['result']['series'][0]
        self.assertIn('acquired_at',imported)
        self.assertEqual(imported['historical_vintage_status'],'unknown')

    def test_analyze_and_matrix_use_exact_calendar_observations(self):
        left,right=source('x',[1,2,3,4]),source('y',[2,4,6,8])
        payload={'x':left,'y':right,'frequency':'M','aggregation':'last','x_transform':'level','y_transform':'level',
                 'start':None,'end':None,'lag':1,'window':3,'strict':False}
        result=execute(request('analyze',payload))['result']
        self.assertEqual(result['n'],3);self.assertAlmostEqual(result['pearson'],1)
        self.assertEqual(result['samples'][0]['x_date'],'2024-01-31')
        matrix=execute(request('matrix',{'series':[left,right],'transforms':{},'frequency':'M','aggregation':'last'}))['result']
        self.assertEqual(matrix['cells'][0]['n'],4)

    def test_chart_keeps_metadata_and_calendar_transforms(self):
        result=execute(request('chart',{'series':[{'data':source('x',[1,2,4]),'transform':'return'}],
            'frequency':'M','aggregation':'last','start':None,'end':None}))['result']
        self.assertEqual(result['series'][0]['id'],'x')
        self.assertEqual(result['series'][0]['points'][-1]['value'],1)

    def test_stdio_protocol_is_executed_by_real_cli(self):
        item=request('health',{})
        completed=subprocess.run([sys.executable,str(ROOT/'scripts/research_data_service.py'),'--stdio'],input=json.dumps(item),
            capture_output=True,text=True,encoding='utf-8',cwd=ROOT)
        self.assertEqual(completed.returncode,0,completed.stderr)
        response=json.loads(completed.stdout)
        self.assertEqual(response['input_hash'],item['input_hash'])
        self.assertEqual(response['result']['service'],'fundamental-research')


if __name__=='__main__':unittest.main()
