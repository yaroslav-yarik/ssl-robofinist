"""Exclusive physical probes for the standalone football profile."""
import argparse,fcntl,json,math,os,signal,subprocess,time
import zmq
from train import ROOT,assert_idle,stop,send,grSim_Packet,SSL_WrapperPacket,code_version


def run():
    parser=argparse.ArgumentParser();parser.add_argument('--scenario');args=parser.parse_args()
    lock=open(ROOT/'.training.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);assert_idle()
    cases=[('relay',(1000,850,0,0),[(-300,450,17),(1140,890,-163),(1450,-850,90)],[(2000,0,180),(1276,-186,180),(1307,-639,180)]),('side-top',(700,1470,0,0),[(-2000,0,0),(890,1176,122),(-500,-800,0)],[(2050,0,180),(-1000,600,180),(1100,-900,180)]),
           ('side-bottom',(-700,-1470,0,0),[(-2000,0,0),(-890,-1176,-58),(500,800,0)],[(2050,0,180),(1000,600,180),(1000,-900,180)]),
           ('end-top',(2210,1000,0,0),[(-2000,0,0),(1916,1190,-33),(-500,-800,0)],[(2050,0,180),(-1000,600,180),(1100,-900,180)]),
           ('closed-pass',(1300,0,0,0),[(-2000,0,0),(1150,0,0),(1460.45,-675.24,62.27)],[(2000,0,180),(1650,-150,180),(1700,150,180)]),
           ('free-own',(-1900,100,0,0),[(-700,900,0),(600,-800,0),(-1750,100,180)],[(2050,0,180),(900,900,180),(900,-900,180)])]
    cases=[c for c in cases if c[0] in ('closed-pass','side-top')]
    if args.scenario:cases=[c for c in cases if c[0]==args.scenario]
    if not cases:raise ValueError('unknown scenario')
    out=ROOT/'runs'/time.strftime('%Y%m%d-%H%M%S-football');out.mkdir()
    ctx=zmq.Context();vision=ctx.socket(zmq.SUB);vision.setsockopt(zmq.SUBSCRIBE,b'');vision.connect('tcp://127.0.0.1:4242')
    tele=ctx.socket(zmq.SUB);tele.setsockopt(zmq.SUBSCRIBE,b'');tele.connect('ipc:///tmp/ether.telemetry.xpub');results=[]
    try:
        for name,ball,blue,yellow in cases:
            stop();p=grSim_Packet();p.replacement.ball.x=ball[0]/1000;p.replacement.ball.y=ball[1]/1000;p.replacement.ball.vx=ball[2];p.replacement.ball.vy=ball[3]
            for color,robots in [(False,blue),(True,yellow)]:
                for i,(x,y,a) in enumerate(robots):
                    r=p.replacement.robots.add();r.id=i;r.yellowteam=color;r.turnon=True;r.x=x/1000;r.y=y/1000;r.dir=a
            send(p)
            for sock in (vision,tele):
                while sock.poll(0):sock.recv()
            log=open(out/(name+'.log'),'w')
            runner=subprocess.Popen([str(ROOT/'StrategyTemplate/.venv/bin/python'),'main.py','--blue','football','--yellow','none'],cwd=ROOT/'StrategyTemplate',env=dict(os.environ,DEBUG_MODE='True',DEBUG_GAME_STATE='RUN',COLOR='BLUE',POLARITY='1'),stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            begin=time.monotonic();last_vision=begin;next_sample=0
            seen={}
            record={'scenario':name,'code':code_version(),'samples':[],'tactics':[],'keeper':[],'events':[],'one_touch':[],'own_goal':False,'ball_moved':0}
            try:
                while time.monotonic()-begin<(30 if name=='relay' else 18 if name=='closed-pass' else 10):
                    if runner.poll() is not None:raise RuntimeError('strategy exited')
                    if tele.poll(0):
                        payload=tele.recv_json()
                        keeper=payload.get('FREE_KEEPER');event=payload.get('TEAM_EVENTS_BLUE')
                        if keeper:record['keeper'].append(keeper)
                        if event:record['events'].append(event)
                        if payload.get('ONE_TOUCH'):record['one_touch'].append(payload['ONE_TOUCH'])
                        message=payload.get('FOOTBALL') or payload.get('TACTICS')
                        if message and (not record['tactics'] or message!=record['tactics'][-1]):record['tactics'].append(message)
                    if not vision.poll(10):
                        if time.monotonic()-last_vision>5:raise RuntimeError('missing vision')
                        continue
                    packet=SSL_WrapperPacket.FromString(vision.recv())
                    if not packet.HasField('detection'):continue
                    det=packet.detection;last_vision=time.monotonic()
                    for robot in det.robots_blue:seen[robot.robot_id]=(last_vision,[robot.robot_id,robot.x,robot.y,robot.orientation])
                    if not det.balls:continue
                    b=det.balls[0];elapsed=last_vision-begin
                    if elapsed<.15:continue
                    if b.x<-2272 and abs(b.y)<378:record['own_goal']=True
                    record['ball_moved']=max(record['ball_moved'],math.dist((b.x,b.y),ball[:2]))
                    if last_vision>=next_sample:
                        record['samples'].append({'t':elapsed,'ball':[b.x,b.y],'robots':[position for updated,position in seen.values() if last_vision-updated<.25]});next_sample=last_vision+.05
            finally:
                if runner.poll() is None:
                    os.killpg(runner.pid,signal.SIGINT)
                    try:runner.wait(timeout=4)
                    except subprocess.TimeoutExpired:os.killpg(runner.pid,signal.SIGKILL);runner.wait()
                stop();log.close()
            if name=='relay':
                record['received']=max((e.get('events',{}).get('received',0) for e in record['events']),default=0)
                record['passed']=record['received']>=1 and any('ids=[1, 0, 2]' in t for t in record['tactics']) and any('replans=1' in t for t in record['tactics'])
            elif name.startswith('side-'):
                record['inward_distance']=max((1500-abs(f['ball'][1]) for f in record['samples']),default=0)
                record['passed']=record['inward_distance']>400 and any('wall-clear' in t for t in record['tactics'])
            elif name=='end-top':
                record['inward_distance']=max((2250-abs(f['ball'][0]) for f in record['samples']),default=0)
                record['passed']=record['inward_distance']>400 and any('wall-clear' in t for t in record['tactics'])
            elif name=='closed-pass':
                record['received']=max((e.get('events',{}).get('received',0) for e in record['events']),default=0)
                record['passed']=record['received']>=1 and any('ids=' in t for t in record['tactics'])
            else:
                record['passed']=record['ball_moved']>350 and any('keeper=2' in k for k in record['keeper'])
            record['passed']=record['passed'] and not record['own_goal']
            results.append(record);(out/'results.json').write_text(json.dumps(results,indent=2))
            print({k:v for k,v in record.items() if k not in ('samples','tactics','code','keeper','events')},flush=True)
    finally:
        vision.close();tele.close();ctx.term()
    print(out,flush=True)
    if not all(r['passed'] for r in results):raise SystemExit('attack-map check failed')

if __name__=='__main__':run()
