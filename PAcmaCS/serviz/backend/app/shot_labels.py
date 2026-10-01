"""Local annotation storage; fixed dataset, bounded payloads, atomic writes."""
import json, math, os, threading
from pathlib import Path
from flask import request, jsonify
LOCK=threading.Lock()

def install_shot_labels(app, storage_override=None, dataset_override=None):
    base=Path(__file__).resolve().parents[1]
    dataset=base.parent/'frontend/public/training/cases.json'
    storage=Path(storage_override) if storage_override else base/'labels/shot-labels.json'
    dataset=Path(dataset_override) if dataset_override else dataset
    @app.after_request
    def label_cors(response):
        if request.path=='/shot_labels' and request.headers.get('Origin') in ('http://localhost:8000','http://127.0.0.1:8000'):
            response.headers['Access-Control-Allow-Origin']=request.headers['Origin']
            response.headers['Vary']='Origin'
            response.headers['Access-Control-Allow-Methods']='GET, POST, OPTIONS'
            response.headers['Access-Control-Allow-Headers']='Content-Type'
        return response
    def load():
        if not storage.exists():return dict(dataset='ssl-shots-v1',labels={})
        return json.loads(storage.read_text())
    @app.route('/shot_labels',methods=['GET','POST'])
    def shot_labels():
        if request.method=='GET':
            with LOCK:return jsonify(load())
        if request.content_length is None or request.content_length>32768:return jsonify(error='payload too large'),413
        value=request.get_json(silent=True)
        if not isinstance(value,dict):return jsonify(error='expected object'),400
        data=json.loads(dataset.read_text());ids={c['id'] for c in data['cases']}
        case=value.get('case');color=value.get('color');points=value.get('points')
        if value.get('dataset')!=data['dataset'] or case not in ids or color not in ('blue','yellow'):return jsonify(error='unknown case/color/dataset'),400
        if not isinstance(points,list) or not 2<=len(points)<=256:return jsonify(error='expected 2..256 world points'),400
        for p in points:
            if not isinstance(p,list) or len(p)!=2 or any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) for x in p):return jsonify(error='invalid point'),400
            if abs(p[0])>2500 or abs(p[1])>1600:return jsonify(error='point outside canvas'),400
        scene=next(c for c in data['cases'] if c['id']==case)
        if math.hypot(points[0][0]-scene['ball']['x'],points[0][1]-scene['ball']['y'])>1:return jsonify(error='path must start at ball'),400
        if not isinstance(value.get('updated_at'),str) or len(value['updated_at'])>64:return jsonify(error='invalid timestamp'),400
        label=dict(case=case,color=color,points=points,updated_at=value.get('updated_at'),kind='human-kick-path')
        with LOCK:
            saved=load();saved['labels'][case+'-'+color]=label
            storage.parent.mkdir(parents=True,exist_ok=True)
            temp=storage.with_suffix('.tmp');temp.write_text(json.dumps(saved,ensure_ascii=False,indent=2));os.replace(temp,storage)
        return jsonify(ok=True,key=case+'-'+color)
