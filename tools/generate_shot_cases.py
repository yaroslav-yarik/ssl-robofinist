"""Generate 60 deterministic physical layouts and both live-profile decisions.
Run with StrategyTemplate/.venv/bin/python; does not touch the simulator.
"""
import json, math, random, sys, hashlib, subprocess, time, os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'StrategyTemplate'))
os.chdir(ROOT/'StrategyTemplate')
from bridge import const
from bridge.auxiliary import aux,fld
from bridge.strategy.strategy import Strategy,GroundKick
OUT=ROOT/'PAcmaCS/serviz/frontend/public/training'
CATEGORIES=['Открытый створ','Вратарь смещён','Перекрытый удар','Пас на ход','Борьба за мяч','Боковой борт','Возврат из обороны','Угловая зона','Движущийся соперник','Выход вратаря']

def bot(i,x,y,vx=0,vy=0,heading=0):return dict(id=i,x=x,y=y,vx=vx,vy=vy,heading=heading)
def distance(a,b):return math.hypot(a['x']-b['x'],a['y']-b['y'])
def make_case(k):
    rng=random.Random(93200+k);category=k//6;variation=k%6
    side=1 if variation%2==0 else -1; sy=1 if variation<3 else -1
    bx=side*rng.uniform(50,1250);by=rng.uniform(-800,800)
    if category==5:bx=side*rng.uniform(100,1300);by=sy*rng.uniform(1220,1340)
    if category==6:bx=-side*rng.uniform(850,1450);by=rng.uniform(-450,450)
    if category==7:bx=side*rng.uniform(1840,1980);by=sy*rng.uniform(930,1170)
    if category==9:bx=-side*rng.uniform(1810,2050);by=sy*rng.uniform(30,250)
    ball=dict(x=round(bx),y=round(by),vx=0,vy=0)
    blue=[bot(0,-1920,rng.uniform(-340,340)),bot(1,bx-150,by,heading=0),bot(2,-850,rng.uniform(-1100,1100),vx=350 if category==3 else 0)]
    yellow=[bot(0,1920,rng.uniform(-340,340),heading=math.pi),bot(1,bx+150,by,heading=math.pi),bot(2,850,rng.uniform(-1100,1100),vx=-350 if category==3 else 0,heading=math.pi)]
    if category!=4:
        # One possession candidate, one opponent pressure player clear of the ball.
        enemies=yellow if side==1 else blue
        enemies[1]['x']=bx+side*rng.uniform(430,750)
        enemies[1]['y']=by+sy*rng.uniform(260,650)
    if category==0:
        (yellow if side==1 else blue)[1]['y']=-sy*1050
    if category==1:(yellow if side==1 else blue)[0]['y']=sy*350
    if category in (2,3):
        e=(yellow if side==1 else blue)[1];e['x']=bx+side*430;e['y']=by*.65
        p=(blue if side==1 else yellow)[2];p['x']=bx+side*500;p['y']=-sy*1000;p['vx']=side*450 if category==3 else 0
    if category==8:
        e=(yellow if side==1 else blue)[1];e['vx']=-side*450;e['vy']=-sy*700
    if category==9:
        team=blue if side==1 else yellow
        team[0]=bot(0,bx+side*170,by,heading=0 if side==1 else math.pi)
        team[1]=bot(1,-side*700,-850,heading=0 if side==1 else math.pi)
    # Clamp body centres, reject overlaps and illegal non-keeper penalty positions.
    placed=[]
    for color,team in [('blue',blue),('yellow',yellow)]:
        for robot in team:
            robot['x']=round(max(-2110,min(2110,robot['x'])));robot['y']=round(max(-1360,min(1360,robot['y'])))
            if robot['id'] and abs(robot['x'])>1610 and abs(robot['y'])<820:robot['y']=sy*950
            for attempt in range(200):
                if distance(robot,ball)>=120 and all(distance(robot,p)>=220 for p in placed):break
                robot['x']=rng.randint(-1580,1580);robot['y']=rng.randint(-1300,1300)
            else:raise ValueError('cannot place robot')
            placed.append(robot)
    return dict(id=f'{k+1:03}',category=CATEGORIES[category],ball=ball,blue=blue,yellow=yellow)

def evaluate(scene,color,profile):
    f=fld.Field(const.Color.BLUE if color=='blue' else const.Color.YELLOW)
    f.game_state=const.State.RUN;f.active_team=const.Color.ALL;f.detection_get_time=time.time()
    f.ball._pos=aux.Point(scene['ball']['x'],scene['ball']['y']);f.ball._vel=aux.Point(scene['ball']['vx'],scene['ball']['vy']);f.ball.last_update_=time.time()
    for name,team in ((color,f.allies),('yellow' if color=='blue' else 'blue',f.enemies)):
        for b,src in zip(team,scene[name]):
            b.used(1);b._pos=aux.Point(src['x'],src['y']);b._vel=aux.Point(src['vx'],src['vy']);b._angle=src['heading'];b.last_update_=time.time()
    f._active_allies=f.allies[1:3];f._active_enemies=f.enemies[1:3]
    strategy=Strategy(profile);actions=strategy.process(f)
    proposals=[]
    for i,a in enumerate(actions):
        if not isinstance(a,GroundKick):continue
        direction=a.direction(f,f.allies[i])
        target=a.target
        length=aux.dist(target,f.ball.get_pos())
        if direction is not None:
            # Direction preview ends at the first field/goal line; no arrow
            # suggests that the ball can pass through a solid board.
            for value,component,limit in ((f.ball.get_pos().x,direction.x,2250),(f.ball.get_pos().y,direction.y,1500)):
                if abs(component)>1e-6:
                    hit=((limit if component>0 else -limit)-value)/component
                    if hit>0:length=min(length,hit)
        actual=f.ball.get_pos()+direction*length if direction is not None else None
        proposals.append(dict(robot=i,target=[target.x,target.y],direction=[direction.x,direction.y] if direction is not None else None,
                              endpoint=[actual.x,actual.y] if actual is not None else None,allow_kick=a.allow_kick))
    return dict(profile=profile,phase=strategy.phase,decision=strategy.decision,roles=strategy.roles,proposals=proposals)

def main():
    cases=[]
    for k in range(60):
        scene=make_case(k);scene['decisions']={c:evaluate(scene,c,p) for c,p in [('blue','adaptive'),('yellow','baseline')]};cases.append(scene)
    OUT.mkdir(parents=True,exist_ok=True)
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'StrategyTemplate/bridge/strategy').glob('*.py')}
    payload=dict(version=1,dataset='ssl-shots-v1',kind='synthetic-strategy-snapshots',seed=93200,field_mm=[4500,3000],goal_mm=[800,180],board_margin_mm=0,
                 transform=dict(width=1100,height=800,origin=[550,420],scale=.2),profiles=dict(blue='adaptive',yellow='baseline'),source_sha256=hashes,cases=cases)
    (OUT/'cases.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2))
    print('60 layouts / 120 team decisions:',OUT/'cases.json')
    subprocess.run(['/usr/bin/python3',str(ROOT/'tools/render_shot_cases.py')],check=True)
if __name__=='__main__':main()
