"""Exclusive GAME-08 board clearing checks. Saves raw trajectories and tactics."""
import argparse,fcntl,json,math,os,signal,subprocess,time
import zmq
from train import ROOT,assert_idle,stop,send,grSim_Packet,SSL_WrapperPacket,code_version


def run():
    parser=argparse.ArgumentParser();parser.add_argument('--scenario');args=parser.parse_args()
    lock=open(ROOT/'.training.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);assert_idle()
    cases=[]
    for index,(profile,color,ball) in enumerate([('adaptive','blue',(800,1470,0,0)),('baseline','yellow',(800,-1470,0,0)),('baseline','blue',(2210,1470,0,0)),('adaptive','yellow',(-2210,-1470,0,0))]):
        sx=1 if ball[0]>0 else -1;sy=1 if ball[1]>0 else -1
        direction=(-sx*.55,sy*.84) if abs(ball[0])<2100 else (sx*.707,sy*.707)
        angle=math.degrees(math.atan2(direction[1],direction[0]))
        robot=(ball[0]-direction[0]*350,ball[1]-direction[1]*350,angle)
        blue=[(-2000,0,0),(0,0,0),(-500,-800,0)]
        yellow=[(2000,0,180),(0,0,180),(500,800,180)]
        if color=='blue':blue[1]=robot;yellow[1]=(500,0,180)
        else:yellow[1]=robot;blue[1]=(-500,0,0)
        cases.append((profile+'-'+color+'-'+str(index),ball,blue,yellow))
    if args.scenario:cases=[c for c in cases if c[0]==args.scenario]
    if not cases:raise ValueError('unknown scenario')
    out=ROOT/'runs'/time.strftime('%Y%m%d-%H%M%S-wall-clear');out.mkdir()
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
            runner=subprocess.Popen([str(ROOT/'StrategyTemplate/.venv/bin/python'),'main.py','--blue',name.split('-')[0] if '-blue-' in name else 'none','--yellow',name.split('-')[0] if '-yellow-' in name else 'none'],cwd=ROOT/'StrategyTemplate',env=dict(os.environ,DEBUG_MODE='True',DEBUG_GAME_STATE='RUN',COLOR='BLUE' if '-blue-' in name else 'YELLOW',POLARITY='1'),stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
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
                    for robot in (det.robots_blue if '-blue-' in name else det.robots_yellow):seen[robot.robot_id]=(last_vision,[robot.robot_id,robot.x,robot.y,robot.orientation])
                    if not det.balls:continue
                    b=det.balls[0];elapsed=last_vision-begin
                    if elapsed<.15:continue
                    if (b.x<-2272 if '-blue-' in name else b.x>2272) and abs(b.y)<378:record['own_goal']=True
                    record['ball_moved']=max(record['ball_moved'],math.dist((b.x,b.y),ball[:2]))
                    for r in det.robots_blue:
                        if r.robot_id==0 and elapsed<2:record['keeper_min_y']=min(record['keeper_min_y'],r.y)
                        if r.robot_id==1:
                            if name=='orbit' and math.dist((b.x,b.y),ball[:2])<80:record['orbit_radii'].append(math.dist((r.x,r.y),(b.x,b.y)))
                            if name=='contest' and r.x<b.x-45 and abs(r.y-b.y)<105:record['block_reached']=True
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
            record['passed']=record['inward_distance']>250 and any('wall-clear' in t for t in record['tactics']) and not record['own_goal']
            results.append(record);(out/'results.json').write_text(json.dumps(results,indent=2))
            print({k:v for k,v in record.items() if k not in ('samples','tactics','orbit_radii','code')},'max orbit radius',max(record['orbit_radii'],default=0),flush=True)
    finally:
        vision.close();tele.close();ctx.term()
    print(out,flush=True)
    if not all(r['passed'] for r in results):raise SystemExit('flank check failed')

if __name__=='__main__':run()
