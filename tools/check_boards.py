"""Exclusive physical-wall probe; stop demo first. No strategy runner."""
import sys,time,json,math,fcntl
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'tools'))
from train import send,stop,grSim_Packet,SSL_WrapperPacket,assert_idle
import zmq
lock=open(root/'.training.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);assert_idle();stop()
ctx=zmq.Context();s=ctx.socket(zmq.SUB);s.setsockopt(zmq.SUBSCRIBE,b'');s.connect('tcp://127.0.0.1:4242')
time.sleep(.3)
results=[]
for name,x,y,vx,vy in [('side',0,1300,0,2),('end',2100,900,2,0),('open-goal',2100,0,2,0)]:
 p=grSim_Packet();p.replacement.ball.x=x/1000;p.replacement.ball.y=y/1000;p.replacement.ball.vx=vx;p.replacement.ball.vy=vy
 for yellow in (False,True):
  for i in range(3):
   r=p.replacement.robots.add();r.id=i;r.yellowteam=yellow;r.turnon=True;r.x=(-1 if yellow else 1)*.7;r.y=(i-1)*.6;r.dir=0
 while s.poll(0):s.recv()
 send(p);begin=time.monotonic();samples=[];previous=None;velocities=[]
 while time.monotonic()-begin<2:
  if not s.poll(100):continue
  d=SSL_WrapperPacket.FromString(s.recv())
  if not d.HasField('detection') or not d.detection.balls:continue
  det=d.detection;b=det.balls[0]
  if (name=='side' and abs(b.x)>100) or (name=='end' and abs(b.y-900)>100) or (name=='open-goal' and abs(b.y)>100):continue
  point=(b.x,b.y);t=det.t_capture
  if previous:
   dt=t-previous[0]
   if .005<dt<.1:
    v=(point[1]-previous[1][1])/dt if name=='side' else (point[0]-previous[1][0])/dt
    if abs(v)<4000:velocities.append(v)
  previous=t,point;samples.append([t,b.x,b.y])
 limit=max(a[2] if name=='side' else a[1] for a in samples)
 result={'case':name,'max_position_mm':limit,'max_velocity_mm_s':max(velocities),'min_velocity_mm_s':min(velocities),'samples':samples}
 if name=='open-goal':
  assert limit>2300,result  # Physical ball crosses the whole goal line.
 else:
  assert max(velocities)>500 and min(velocities)<-100,result
  expected=1478.5 if name=='side' else 2228.5
  assert abs(limit-expected)<20,result
 results.append(result);print({k:v for k,v in result.items() if k!='samples'},flush=True)
(root/'.runtime/boards-probe.json').write_text(json.dumps(results,indent=2));s.close();ctx.term();stop()
