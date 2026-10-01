"""Read-only tactical label audit. Reports never modify user annotations."""
import json,math,collections,statistics
from pathlib import Path
from datetime import datetime
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'PAcmaCS/serviz/frontend/public/training/cases.json'
LABELS=ROOT/'PAcmaCS/serviz/backend/labels/shot-labels.json'

def audit():
 data=json.loads(DATA.read_text());raw=json.loads(LABELS.read_text());cases={c['id']:c for c in data['cases']};rows=[]
 for key,label in sorted(raw['labels'].items()):
  c=cases[label['case']];color=label['color'];enemy='yellow' if color=='blue' else 'blue';points=label['points'];clean=[points[0]]
  for p in points[1:]:
   if math.dist(p,clean[-1])>=80:clean.append(p)
  ball=[c['ball']['x'],c['ball']['y']];own=min(math.dist(ball,[p['x'],p['y']]) for p in c[color]);opponent=min(math.dist(ball,[p['x'],p['y']]) for p in c[enemy]);off_ball=own>280 and opponent<200
  sign=1 if color=='blue' else -1;end=points[-1]
  kind='shot' if end[0]*sign>2100 and abs(end[1])<400 else 'own-goal-direction' if end[0]*sign<-2100 and abs(end[1])<400 else 'space-or-pass'
  proposal=c['decisions'][color]['proposals'];direction=proposal[0]['direction'] if proposal else None;delta=[clean[1][i]-clean[0][i] for i in (0,1)] if len(clean)>1 else [0,0];mag=math.hypot(*delta)
  angle=math.degrees(math.acos(max(-1,min(1,sum(delta[i]*direction[i] for i in (0,1))/mag)))) if direction and mag else None
  legs=[]
  for i,(a,b) in enumerate(zip(clean,clean[1:])):
   nearest=min((math.dist(b,[p['x'],p['y']]),p['id']) for p in c[color] if p['id']!=0)
   legs.append(dict(length_mm=round(math.dist(a,b)),nearest_field_player=nearest[1],distance_to_player_mm=round(nearest[0])))
  flags=[]
  if off_ball:flags.append('off-possession: review separately, not kick supervision')
  if kind=='own-goal-direction':flags.append('direction conflicts with attack goal')
  if len(clean)>2:flags.append('multi-action intent needs interpretation')
  if len(clean)>2 and legs[0]['length_mm']>2250:flags.append('first leg exceeds agreed pass limit')
  rows.append(dict(key=key,case=label['case'],color=color,category=c['category'],off_ball=off_ball,kind=kind,segments=len(clean)-1,
    bank_point=any(abs(p[1])>1400 or (abs(p[0])>2150 and abs(p[1])>400) for p in clean[1:-1]),angle_deg=round(angle,1) if angle is not None else None,points=clean,legs=legs,flags=flags))
 stats=dict(labels=len(rows),scenes=len({x['case'] for x in rows}),colors=dict(collections.Counter(x['color'] for x in rows)),
            targets=dict(collections.Counter(x['kind'] for x in rows)),multi_action=sum(x['segments']>1 for x in rows),bank_paths=sum(x['bank_point'] for x in rows),off_possession=sum(x['off_ball'] for x in rows),
            first_pass_over_limit=[x['key'] for x in rows if x['segments']>1 and x['legs'][0]['length_mm']>2250])
 good=[x for x in rows if not x['off_ball'] and x['segments']==1 and x['angle_deg'] is not None and x['kind']=='shot']
 stats['direct_possession_shots']=len(good);stats['direct_shots_within_12_deg']=sum(x['angle_deg']<=12 for x in good)
 output=dict(human_confirmed_interpretation='intermediate points: pass to teammate (including lead), reception, next shot',dataset=raw['dataset'],captured_at=datetime.now().isoformat(),stats=stats,rows=rows)
 folder=ROOT/'.runtime/label-review';folder.mkdir(parents=True,exist_ok=True)
 (folder/'review.json').write_text(json.dumps(output,ensure_ascii=False,indent=2));(folder/'labels-snapshot.json').write_text(json.dumps(raw,ensure_ascii=False,indent=2))
 print(json.dumps(stats,ensure_ascii=False,indent=2));return output,data
if __name__=='__main__':audit()
