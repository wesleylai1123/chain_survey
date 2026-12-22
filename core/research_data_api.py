"""Stateless data preparation interface for Research Platform."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from core import series_research as sr
from core.research_inputs import prepare_inputs

ROOT=Path(__file__).resolve().parents[1]
OPERATIONS=('catalog','health','preview','import','chart','analyze','prepare','matrix')


def finite_tree(value):
    if value is None or isinstance(value,(str,bool,int)):return
    if isinstance(value,float) and math.isfinite(value):return
    if isinstance(value,list):
        for item in value:finite_tree(item)
        return
    if isinstance(value,dict) and all(isinstance(key,str) for key in value):
        for item in value.values():finite_tree(item)
        return
    raise ValueError('資料介面只接受有限 JSON 值')


def payload_hash(value):
    finite_tree(value)
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')).hexdigest()


def validate(value,name):
    finite_tree(value)
    schema=json.loads((ROOT/'contracts/research-data/v1'/f'{name}.schema.json').read_text(encoding='utf-8'))
    errors=list(Draft202012Validator(schema,format_checker=FormatChecker()).iter_errors(value))
    if errors:raise ValueError('資料介面格式不正確：'+errors[0].message)


def metadata(series):
    points=series['points']
    if not points:raise ValueError('資料序列沒有觀測')
    first,last=min(points,key=lambda row:row['date']),max(points,key=lambda row:row['date'])
    return {**{key:value for key,value in series.items() if key!='points'},'first':first['date'],'last':last['date'],
            'latest':last['value'],'count':len(points)}


def options(data):
    result={key:data.get(key) for key in ('start','end')}
    result.update(frequency=data.get('frequency','M'),aggregation=data.get('aggregation','last'))
    sr._bounds(**result)
    return result


def _matrix(data):
    sources=data.get('series')
    if not isinstance(sources,list) or not 2<=len(sources)<=12:raise ValueError('矩陣需要2至12條序列')
    ids=[source['id'] for source in sources]
    if len(set(ids))!=len(ids):raise ValueError('矩陣序列不能重複')
    transforms=data.get('transforms') or {}
    opts=options(data);frequency=opts['frequency']
    first,last=sr._bounds(**opts)
    prepared=[sr._transform(sr._resample(source,frequency,opts['aggregation']),frequency,transforms.get(source['id'],'level')) for source in sources]
    cells=[]
    for i,left in enumerate(sources):
        for j in range(i+1,len(sources)):
            targets=sorted((period,point) for period,point in prepared[j].items() if first<=period<=last)
            issues=set();aligned=sr._align(prepared[i],targets,0,False,issues)
            cells.append({'x':left['id'],'y':sources[j]['id'],'n':len(aligned),**sr._coefficients(sr._pair_frame(aligned)),
                'first':sr._period_end(aligned[0][0],frequency).isoformat() if aligned else None,
                'last':sr._period_end(aligned[-1][0],frequency).isoformat() if aligned else None,
                'warnings':['資料時間未完整驗證；僅供描述探索'] if issues else []})
    return {'series':[{'id':source['id'],'name':source['name']} for source in sources],'cells':cells}


def dispatch(operation,data):
    if operation=='health':return {'service':'fundamental-research','version':'1.0.0','operations':list(OPERATIONS)}
    if operation=='catalog':return {'series':sr.builtin_catalog(ROOT)}
    if operation=='preview':return sr.preview_csv(data['text'])
    if operation=='import':
        columns=data.get('columns')
        if not isinstance(columns,list) or not 1<=len(columns)<=100 or not all(isinstance(item,str) for item in columns):
            raise ValueError('請指定1至100個數值欄位')
        return {'series':sr.import_csv(data['text'],data['filename'],data['date_column'],columns,data.get('available_column') or None,
            data.get('source',''),data.get('unit',''),frequency=data.get('frequency') or None)}
    if operation=='analyze':
        return sr.analyze(data['x'],data['y'],**options(data),x_transform=data.get('x_transform','level'),y_transform=data.get('y_transform','level'),
            lag=data.get('lag',0),window=data.get('window',12),strict=data.get('strict',False))
    if operation=='chart':
        rows=data.get('series')
        if not isinstance(rows,list) or len(rows)>12:raise ValueError('單一圖表最多12條序列')
        opts=options(data);result=[]
        for row in rows:
            source=row['data'];transform=row.get('transform','level')
            result.append({**metadata(source),'transform':transform,'points':sr.chart_data(source,**opts,transform=transform)})
        return {'series':result}
    if operation=='prepare':return prepare_inputs(data['recipe'],data['sources'])
    if operation=='matrix':return _matrix(data)
    raise ValueError('未知的資料操作')


def execute(request):
    validate(request,'request')
    if payload_hash(request['payload'])!=request['input_hash']:raise ValueError('資料輸入雜湊不符')
    response={'contract':'ResearchDataResultV1','schema_version':'1.0.0','operation':request['operation'],
              'input_hash':request['input_hash'],'status':'succeeded','result':dispatch(request['operation'],request['payload']),'error':None}
    validate(response,'result')
    return response
