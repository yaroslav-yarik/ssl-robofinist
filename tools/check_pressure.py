"""Exclusive GAME-08 blue pressure versus frozen yellow checks. Saves raw trajectories and tactics."""
import argparse,fcntl,json,math,os,signal,subprocess,time
import zmq
from train import ROOT,assert_idle,stop,send,grSim_Packet,SSL_WrapperPacket,code_version


def run():
    parser=argparse.ArgumentParser();parser.add_argument('--scenario');args=parser.parse_args()
    lock=open(ROOT/'.training.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);assert_idle()
    cases=[('near',(-700,0,0,0),[(-2000,0,0),(-880,160,0),(100,-900,0)],[(2000,0,180),(-470,0,180),(1000,900,180)]),
           ('far',(700,0,0,0),[(-2000,0,0),(520,-150,0),(-800,900,0)],[(2000,0,180),(880,80,180),(1200,-1000,180)])]
    if args.scenario:cases=[c for c in cases if c[0]==args.scenario]
    if not cases:raise ValueError('unknown scenario')
    out=ROOT/'runs'/time.strftime('%Y%m%d-%H%M%S-pressure');out.mkdir()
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
            runner=subprocess.Popen([str(ROOT/'StrategyTemplate/.venv/bin/python'),'main.py','--blue','adaptive','--yellow','adaptive-old'],cwd=ROOT/'StrategyTemplate',env=dict(os.environ,DEBUG_MODE='True',DEBUG_GAME_STATE='RUN',COLOR='BLUE',POLARITY='1'),stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            begin=time.monotonic();last_vision=begin;next_sample=0
            seen={}
            record={'scenario':name,'code':code_version(),'samples':[],'tactics':[],'own_goal':False,'ball_moved':0,'orbit_radii':[],'keeper_min_y':1000,'block_reached':False}
            try:
                while time.monotonic()-begin<20:
                    if runner.poll() is not None:raise RuntimeError('strategy exited')
                    if tele.poll(0):
                        message=tele.recv_json().get('TACTICS')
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
                    for r in det.robots_blue:
                        if r.robot_id==0 and elapsed<2:record['keeper_min_y']=min(record['keeper_min_y'],r.y)
                        if r.robot_id==1:
                            if name=='orbit' and math.dist((b.x,b.y),ball[:2])<80:record['orbit_radii'].append(math.dist((r.x,r.y),(b.x,b.y)))
                            if name=='near' and elapsed<5 and math.dist((b.x,b.y),ball[:2])<150 and r.x<b.x-45 and abs(r.y-b.y)<115 and math.dist((r.x,r.y),(b.x,b.y))<230:record['block_reached']=True
                    if last_vision>=next_sample:
                        record['samples'].append({'t':elapsed,'ball':[b.x,b.y],'robots':[position for updated,position in seen.values() if last_vision-updated<.25]});next_sample=last_vision+.05
            finally:
                if runner.poll() is None:
                    os.killpg(runner.pid,signal.SIGINT)
                    try:runner.wait(timeout=4)
                    except subprocess.TimeoutExpired:os.killpg(runner.pid,signal.SIGKILL);runner.wait()
                stop();log.close()
            positions=[(sample['t'],robot) for sample in record['samples'] for robot in sample['robots']]
            record['inward_distance']=max((min(1500-abs(sample['ball'][1]),2250-abs(sample['ball'][0])) if abs(ball[0])>2100 else 1500-abs(sample['ball'][1]) for sample in record['samples']),default=0)
            record['passed']=(record['block_reached'] and any('threat-challenge' in t for t in record['tactics']) and not record['own_goal']) if name=='near' else (record['ball_moved']>350 and any('contest-play' in t for t in record['tactics']))
            results.append(record);(out/'results.json').write_text(json.dumps(results,indent=2))
            print({k:v for k,v in record.items() if k not in ('samples','tactics','orbit_radii','code')},'max orbit radius',max(record['orbit_radii'],default=0),flush=True)
    finally:
        vision.close();tele.close();ctx.term()
    print(out,flush=True)
    if not all(r['passed'] for r in results):raise SystemExit('flank check failed')

if __name__=='__main__':run()
