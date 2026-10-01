"""Targeted GAME-02 grSim acceptance checks; exclusive simulation owner."""
import sys,os,time,signal,subprocess,json,math,fcntl,argparse
from pathlib import Path
from train import ROOT,assert_idle,stop,send,grSim_Packet,SSL_WrapperPacket,code_version
import zmq

def run():
    lock=open(ROOT/'.training.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);assert_idle()
    out=ROOT/'runs'/time.strftime('%Y%m%d-%H%M%S-tactics');out.mkdir()
    cases=[('keeper-angle',(700,0),[(-2050,0,0),(490,0,0),(-700,850,0)],[(2050,170,180),(-500,1100,180),(-500,-1100,180)]),
           ('keeper-exit',(-1500,450),[(-2050,0,0),(-700,-1000,0),(-700,1000,0)],[(2050,0,180),(500,1000,180),(500,-1000,180)]),
           ('lead-pass',(200,0),[(-2050,0,0),(107,-59,32.5),(650,700,237)],[(2050,0,180),(900,0,180),(1100,-400,180)]),
           ('pass-pressure',(200,0),[(-2050,0,0),(30,0,0),(1100,850,223)],[(2050,0,180),(900,0,180),(1100,-400,180)])]
    ap=argparse.ArgumentParser();ap.add_argument('--scenario');args=ap.parse_args()
    if args.scenario:cases=[c for c in cases if c[0]==args.scenario]
    if not cases:raise ValueError('unknown scenario')
    ctx=zmq.Context();vision=ctx.socket(zmq.SUB);vision.setsockopt(zmq.SUBSCRIBE,b'');vision.connect('tcp://127.0.0.1:4242')
    tele=ctx.socket(zmq.SUB);tele.setsockopt(zmq.SUBSCRIBE,b'');tele.connect('ipc:///tmp/ether.telemetry.xpub');results=[]
    for name,ball,blue,yellow in cases:
        stop();p=grSim_Packet();p.replacement.ball.x=ball[0]/1000;p.replacement.ball.y=ball[1]/1000;p.replacement.ball.vx=0;p.replacement.ball.vy=0
        for color,robots in [(False,blue),(True,yellow)]:
            for i,(x,y,a) in enumerate(robots):
                b=p.replacement.robots.add();b.id=i;b.yellowteam=color;b.turnon=True;b.x=x/1000;b.y=y/1000;b.dir=a
        send(p)
        for s in [vision,tele]:
            while s.poll(0):s.recv()
        log=open(out/(name+'.log'),'w');runner=subprocess.Popen([str(ROOT/'StrategyTemplate/.venv/bin/python'),'main.py','--blue','adaptive','--yellow','none'],cwd=ROOT/'StrategyTemplate',env=dict(os.environ,DEBUG_MODE='True',DEBUG_GAME_STATE='RUN'),stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        begin=time.monotonic();end=begin+20;record={'scenario':name,'ball_path_mm':0,'goal':False,'keeper_furthest_x':-3000,'max_ball_speed':0,'tactics':[],'samples':[],'commands':[],'tactical_times':[],'code':code_version()};previous=None;next_sample=0;last_vision=begin
        try:
            while time.monotonic()<end:
                if runner.poll() is not None:raise RuntimeError('strategy exited')
                if tele.poll(0):
                    d=tele.recv_json();v=d.get('TACTICS')
                    if d.get('COMMANDS TO ROBOTS') and time.monotonic()-begin<5:
                        record['commands'].append([time.monotonic()-begin,d['COMMANDS TO ROBOTS']])
                    if v and (not record['tactics'] or record['tactics'][-1]!=v):
                        record['tactics'].append(v);record['tactical_times'].append([time.monotonic()-begin,v])
                if not vision.poll(10):
                    if time.monotonic()-last_vision>5:raise RuntimeError('No fresh vision for 5s; check simulator services')
                    continue
                packet=SSL_WrapperPacket.FromString(vision.recv())
                if not packet.HasField('detection'):continue
                det=packet.detection;last_vision=time.monotonic()
                for b in det.robots_blue:
                    if b.robot_id==0:record['keeper_furthest_x']=max(record['keeper_furthest_x'],b.x)
                if not det.balls:continue
                b=det.balls[0];now=time.monotonic()
                if now-begin<.15:previous=None;continue
                if previous:
                    dt=det.t_capture-previous[2];ds=math.hypot(b.x-previous[0],b.y-previous[1])
                    if .002<dt<.2 and ds<500:
                        record['ball_path_mm']+=ds;record['max_ball_speed']=max(record['max_ball_speed'],ds/dt/1000)
                previous=(b.x,b.y,det.t_capture)
                if b.x>2272 and abs(b.y)<378:record['goal']=True
                if now>=next_sample:
                    record['samples'].append({'t':now-begin,'ball':[b.x,b.y],'robots':[[r.robot_id,r.x,r.y,r.orientation] for r in det.robots_blue]});next_sample=now+.1
        finally:
            if runner.poll() is None:
                os.killpg(runner.pid,signal.SIGINT)
                try:runner.wait(timeout=4)
                except subprocess.TimeoutExpired:os.killpg(runner.pid,signal.SIGKILL);runner.wait()
            stop();log.close()
        if name=='lead-pass':
            samples=record['samples'];launch=None
            for index,sample in enumerate(samples):
                if math.dist(sample['ball'],ball)>100:
                    launch=index;break
            if launch is not None and launch>0:
                before=samples[launch-1];at=samples[launch]
                position=next(r[1:3] for r in at['robots'] if r[0]==2)
                previous_position=next(r[1:3] for r in before['robots'] if r[0]==2)
                # At the first 100 mm of flight the receiver must still be
                # running and some way short of the ball's planned rendezvous.
                record['lead_launch']={'t':at['t'],
                    'receiver_speed_mm_s':math.dist(position,previous_position)/(at['t']-before['t']),
                    'receiver_advance_mm':position[0]-blue[2][0],
                    'distance_to_landing_mm':math.dist(position,(1300,700))}
        results.append(record);(out/'results.json').write_text(json.dumps(results,indent=2));print({k:v for k,v in record.items() if k not in ['tactics','samples','commands','code','tactical_times']},record['tactics'][-3:],flush=True)
    vision.close();tele.close();ctx.term();print(out)
    failures=[]
    for record in results:
        if record['scenario']=='keeper-angle' and not record['goal']:failures.append('keeper-angle: no goal')
        if record['scenario']=='keeper-exit' and (record['keeper_furthest_x']<-1850 or record['ball_path_mm']<1000):failures.append('keeper-exit: no clear')
        if record['scenario'] in ('pass-pressure','lead-pass') and not any("'received': 1" in t for t in record['tactics']):failures.append(record['scenario']+': no confirmed reception')
    for record in results:
        if record['scenario']=='lead-pass':
            if not record['goal']:failures.append('lead-pass: completion did not score')
            if not any('combine-finish' in t for t in record['tactics']):failures.append('lead-pass: no completion phase')
            if not any("'shots': 1" in t for t in record['tactics']):failures.append('lead-pass: no observed completion shot')
            launch=record.get('lead_launch',{})
            if launch.get('receiver_speed_mm_s',0)<200 or launch.get('receiver_advance_mm',0)<30 or launch.get('distance_to_landing_mm',0)<120:
                failures.append('lead-pass: receiver was not running ahead during launch')
    if failures:raise SystemExit('\n'.join(failures))
if __name__=='__main__':run()
