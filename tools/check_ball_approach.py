import sys,os,subprocess,signal,time,json,math,argparse
from pathlib import Path
r=Path(__file__).resolve().parents[1];sys.path.insert(0,str(r/'tools'))
from train import assert_idle,stop,send,grSim_Packet,SSL_WrapperPacket,code_version
import zmq
assert_idle();out=r/'runs'/time.strftime('%Y%m%d-%H%M%S-approach-fix');out.mkdir()
ctx=zmq.Context();v=ctx.socket(zmq.SUB);v.setsockopt(zmq.SUBSCRIBE,b'');v.connect('tcp://localhost:4242')
cases=[('center-behind',(0,0),(-500,0,0)),('center-front',(0,0),(180,0,0)),('reported-corner',(-2086,-1068),(-2171,-1159,.24)),('keeper-post',(-2164,403),(-1500,1000,0)),('keeper-near-post',(-2212,-371),(-1500,1000,0)),('keeper-outer-post',(-2090,-634),(-1500,1000,0)),('overlap-invalid',(-2086,-1068),(-2130,-1115,.24))]
ap=argparse.ArgumentParser();ap.add_argument('--scenario');args=ap.parse_args()
if args.scenario:cases=[c for c in cases if c[0]==args.scenario]
if not cases:raise ValueError('unknown scenario')
results=[]
for name,ball,start in cases:
 stop();p=grSim_Packet();p.replacement.ball.x=ball[0]/1000;p.replacement.ball.y=ball[1]/1000;p.replacement.ball.vx=0;p.replacement.ball.vy=0
 for yellow in (False,True):
  for i in range(3):
   b=p.replacement.robots.add();b.id=i;b.yellowteam=yellow;b.turnon=True
   pos=([{'keeper-post':(-2340,310,.23),'keeper-near-post':(-2009,-411,0),'keeper-outer-post':(-2070,-439,0)}.get(name,(-2050,0,0)),start,((-1500,-1000,0) if name in ("keeper-post","keeper-near-post","keeper-outer-post") else (-1500,1000,0))] if not yellow else [(2050,1200,math.pi),(1500,1100,math.pi),(1500,-1200,math.pi)])[i]
   b.x=pos[0]/1000;b.y=pos[1]/1000;b.dir=pos[2]*180/math.pi
 send(p);log=open(out/(name+'.log'),'w')
 runner=subprocess.Popen([str(r/'StrategyTemplate/.venv/bin/python'),'main.py','--blue','adaptive','--yellow','none'],cwd=r/'StrategyTemplate',env=dict(os.environ,DEBUG_MODE='True',DEBUG_GAME_STATE='RUN'),stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
 end=time.monotonic()+15;prev=None;maxspeed=0;maxdistance=0;pathdistance=0;samples=[];next_sample=0;begin=time.monotonic()
 try:
  while time.monotonic()<end:
   if runner.poll() is not None:raise RuntimeError('runner exited')
   if not v.poll(100):continue
   det=SSL_WrapperPacket.FromString(v.recv()).detection
   if not det.balls:continue
   b=det.balls[0]
   if time.monotonic()-begin<1:prev=None;continue
   maxdistance=max(maxdistance,math.hypot(b.x-ball[0],b.y-ball[1]))
   if prev:
    dt=det.t_capture-prev[2];ds=math.hypot(b.x-prev[0],b.y-prev[1])
    if .002<dt<.2 and ds<500:
     maxspeed=max(maxspeed,ds/dt/1000);pathdistance+=ds
   prev=(b.x,b.y,det.t_capture)
   if time.monotonic()>next_sample:samples.append([time.monotonic()-begin,b.x,b.y]);next_sample=time.monotonic()+.1
 finally:
  os.killpg(runner.pid,signal.SIGINT)
  try:runner.wait(timeout=4)
  except subprocess.TimeoutExpired:os.killpg(runner.pid,signal.SIGKILL);runner.wait()
  stop();log.close()
 result={'scenario':name,'max_ball_displacement_mm':round(maxdistance),'ball_path_mm':round(pathdistance),'max_ball_speed_m_s':round(maxspeed,3),'samples':samples,'code':code_version()};results.append(result)
 (out/'results.json').write_text(json.dumps(results,indent=2));print(name,'distance',round(maxdistance),'speed',round(maxspeed,3),flush=True)
print('RESULTS',out)
v.close();ctx.term()

for case in results:
 if case['scenario']=='overlap-invalid':
  if case['max_ball_displacement_mm']>100:raise SystemExit('FAIL: invalid overlap was dragged through the field')
 elif case['max_ball_speed_m_s']<1.5 or case['ball_path_mm']<1000:
  raise SystemExit('FAIL: '+case['scenario']+' did not produce a ground kick')
