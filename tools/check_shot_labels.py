import importlib.util,json,tempfile
from pathlib import Path
from flask import Flask
r=Path(__file__).resolve().parents[1];spec=importlib.util.spec_from_file_location('labels',r/'PAcmaCS/serviz/backend/app/shot_labels.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
with tempfile.TemporaryDirectory() as t:
 app=Flask(__name__);storage=Path(t)/'labels.json';m.install_shot_labels(app,storage,r/'PAcmaCS/serviz/frontend/public/training/cases.json');c=app.test_client();d=json.loads((r/'PAcmaCS/serviz/frontend/public/training/cases.json').read_text());b=d['cases'][0]['ball']
 label=dict(dataset=d['dataset'],case='001',color='blue',points=[[b['x'],b['y']],[2250,100]],updated_at='test')
 assert c.get('/shot_labels').json['labels']=={}
 response=c.post('/shot_labels',json=label,headers={'Origin':'http://localhost:8000'});assert response.status_code==200,response.data
 assert response.headers['Access-Control-Allow-Origin']=='http://localhost:8000'
 assert c.get('/shot_labels').json['labels']['001-blue']['points']==label['points']
 assert json.loads(storage.read_text())['labels']['001-blue']['points']==label['points']
 for changed in [dict(case='../evil'),dict(color='red'),dict(points=[[0,0],[100,0]]),dict(points=[[b['x'],b['y']],[3000,0]]),dict(points=[[b['x'],b['y']],[float('nan'),0]])]:
  assert c.post('/shot_labels',json={**label,**changed}).status_code==400,changed
 assert c.options('/shot_labels',headers={'Origin':'http://localhost:8000','Access-Control-Request-Headers':'content-type'}).headers['Access-Control-Allow-Headers']=='Content-Type'
print('Annotation API: persistence, validation, CORS/preflight OK; real labels untouched')
