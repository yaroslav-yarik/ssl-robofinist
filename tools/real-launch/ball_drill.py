"""One real BLUE0 ball cycle, using the existing PAcmaCS FB4 config."""
import argparse
import fcntl
import json
import math
from pathlib import Path
import select
import signal
import socket
import sys
import time
from types import SimpleNamespace
from command_gate import stopped
from slow_drive import ramp_velocity


def wrap(a):return (a+math.pi)%(2*math.pi)-math.pi

def ball_local(robot,ball):
    dx,dy=ball[0]-robot[0],ball[1]-robot[1];c,s=math.cos(robot[2]),math.sin(robot[2])
    return dx*c+dy*s,-dx*s+dy*c

def held(robot,ball):
    f,l=ball_local(robot,ball)
    return 55<f<155 and abs(l)<55

def shoot_ready(robot,ball):
    return math.hypot(robot[0],robot[1])<100 and abs(wrap(robot[2]))<.07 and held(robot,ball)

def valid_ball_candidate(previous,candidate,now):
    if not all(math.isfinite(v) for v in candidate) or abs(candidate[0])>2050 or abs(candidate[1])>1250:return False
    return previous is None or math.hypot(candidate[0]-previous[0],candidate[1]-previous[1])<=250+6000*max(0,now-previous[2])

def bypass(robot,ball,target):
    dx,dy=target[0]-robot[0],target[1]-robot[1];n=dx*dx+dy*dy
    t=max(0,min(1,((ball[0]-robot[0])*dx+(ball[1]-robot[1])*dy)/max(n,1)))
    nearest=(robot[0]+t*dx,robot[1]+t*dy)
    if math.hypot(nearest[0]-ball[0],nearest[1]-ball[1])<180 and math.hypot(robot[0]-ball[0],robot[1]-ball[1])>180:
        side=1 if robot[1]>=ball[1] else -1
        if abs(ball[1]+side*350)>1200:side=-side
        return (ball[0]+(300 if robot[0]>ball[0] and abs(robot[1]-ball[1])<280 else -280),ball[1]+side*350)
    return target


def main():
    p=argparse.ArgumentParser();p.add_argument('--project',required=True);p.add_argument('--interface',required=True)
    p.add_argument('--observe-only',action='store_true');p.add_argument('--dribbler-only',action='store_true');p.add_argument('--carry-confirmed',action='store_true');p.add_argument('--kick-confirmed',action='store_true');p.add_argument('--motion-probe',action='store_true');p.add_argument('--probe-speed',type=float,default=150);p.add_argument('--kick-power',type=int,default=6);a=p.parse_args();root=Path(a.project)
    if not math.isfinite(a.probe_speed) or not 0<a.probe_speed<=600:p.error('Probe speed must be 0..600mm/s')
    if not 1<=a.kick_power<=6:p.error('Real lower kick setting must be 1..6 (existing real strategy limit)')
    manual_ball=a.dribbler_only or a.carry_confirmed or a.kick_confirmed or a.motion_probe
    sys.path.insert(0,str(root/'PAcmaCS'/'transnet'));sys.path.insert(0,str(root/'PAcmaCS'/'control_decoder'))
    from protopy.vision.ssl_vision_wrapper_pb2 import SSL_WrapperPacket
    from control_models.footbot4 import FB4Decoder
    import yaml
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    sock.bind(('',10006));sock.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,socket.inet_aton('224.5.23.2')+socket.inet_aton(a.interface));sock.setblocking(False)
    robots={};ball=None;geometry=None;frames={}
    def receive():
        nonlocal ball,geometry
        select.select([sock],[],[],.025)
        for _ in range(150):
            try:data,src=sock.recvfrom(65535)
            except BlockingIOError:break
            if src[0]!='10.0.120.47':continue
            packet=SSL_WrapperPacket()
            try:packet.ParseFromString(data)
            except Exception:continue
            now=time.monotonic()
            if packet.HasField('geometry'):geometry=(packet.geometry.field.field_length,packet.geometry.field.field_width)
            if not packet.HasField('detection'):continue
            d=packet.detection
            if d.frame_number<=frames.get(d.camera_id,-1):continue
            frames[d.camera_id]=d.frame_number
            for color,rs in [('BLUE',d.robots_blue),('YELLOW',d.robots_yellow)]:
                for r in rs:
                    if r.confidence>=.7 and r.HasField('robot_id') and r.HasField('orientation') and all(math.isfinite(v) for v in (r.x,r.y,r.orientation)):
                        robots[(color,r.robot_id)]=(r.x,r.y,r.orientation,now)
            bs=[b for b in d.balls if b.confidence>=.7 and valid_ball_candidate(ball,(b.x,b.y),now)]
            if bs:
                b=max(bs,key=lambda b:b.confidence) if ball is None else min(bs,key=lambda b:math.hypot(b.x-ball[0],b.y-ball[1]))
                ball=(b.x,b.y,now)
    start=time.monotonic()
    while time.monotonic()-start<6:
        receive()
        if geometry and ('BLUE',0) in robots and time.monotonic()-robots[('BLUE',0)][3]<.3 and (manual_ball or (ball and time.monotonic()-ball[2]<.3)):break
    now=time.monotonic();r=robots.get(('BLUE',0))
    if geometry!=(4500,3000) or not r or now-r[3]>.3 or (not manual_ball and (not ball or now-ball[2]>.3)):raise RuntimeError(f'No fresh robot/ball or wrong field: geometry={geometry}, robot={r}, ball={ball}')
    print(json.dumps({'robot':r[:3],'ball':ball[:2] if ball else None,'mode':'dribbler_only' if a.dribbler_only else ('observe' if a.observe_only else 'one_cycle')}),flush=True)
    if a.observe_only:return
    lock=open(root/'StrategyTemplate'/'.runner-BLUE.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    dec=FB4Decoder(yaml.safe_load((root/'PAcmaCS'/'config.yml').read_text()),lambda *unused:None)
    def send(wx=0,wy=0,w=0,drib=0,charge=0,kick=False):
        heading=robots[('BLUE',0)][2];c,s=math.cos(heading),math.sin(heading)
        # FB4 angular velocity is clockwise; vision/controller use counterclockwise.
        cmd=stopped(0);cmd.update(forward_vel=wx*c+wy*s,left_vel=-wx*s+wy*c,angular_vel=-w,dribbler_setting=drib,kicker_setting=charge,kick_forward=kick)
        dec.process(SimpleNamespace(robot_commands=[SimpleNamespace(**cmd)],isteamyellow=False))
    def interrupt(*unused):raise KeyboardInterrupt
    def lower_pulse():
        pulse_end=time.monotonic()+.1
        while time.monotonic()<pulse_end:
            send(drib=15,charge=a.kick_power,kick=True);time.sleep(.02)
        send()
    signal.signal(signal.SIGINT,interrupt);signal.signal(signal.SIGTERM,interrupt)
    state='ALIGN';state_at=time.monotonic();last=state_at;v=(0,0);omega=0;stable=None;lost=None;samples=[];fired=False;reason='interrupted'
    motion_anchor=r[:2];motion_at=state_at
    status_path=Path(__file__).with_name('motion-status.json')
    def state_change(new):
        nonlocal state,state_at,stable
        state=new;state_at=time.monotonic();stable=None;print('STATE '+state,flush=True)
    try:
        send();print('STATE ALIGN',flush=True)
        if a.motion_probe:
            probe_start=r[:2];probe_begin=time.monotonic();until=probe_begin+1
            while time.monotonic()<until:
                receive();now=time.monotonic();r=robots[('BLUE',0)]
                if now-r[3]>.3 or abs(r[0])>2000 or abs(r[1])>1250:raise RuntimeError('Probe pose/boundary')
                for key,other in robots.items():
                    if key!=('BLUE',0) and now-other[3]<.3 and math.hypot(other[0]-r[0],other[1]-r[1])<450:raise RuntimeError('Probe obstacle')
                send(wx=min(a.probe_speed,2400*(now-probe_begin)))
            print(f'PROBE displacement={math.hypot(r[0]-probe_start[0],r[1]-probe_start[1]):.0f}mm',flush=True)
            reason='motion_probe';return
        if a.kick_confirmed:
            if math.hypot(r[0],r[1])>130 or abs(wrap(r[2]))>.2:raise RuntimeError('Manual lower shot requires center and near +X alignment')
            print(f'CHARGING setting{a.kick_power} for 5seconds; one 100ms LOWER kick pulse',flush=True)
            until=time.monotonic()+5
            while time.monotonic()<until:
                receive();now=time.monotonic();r=robots[('BLUE',0)]
                if now-r[3]>.3 or math.hypot(r[0],r[1])>130 or abs(wrap(r[2]))>.2:raise RuntimeError('Shot pose lost')
                for key,other in robots.items():
                    if key!=('BLUE',0) and now-other[3]<.3 and r[0]<other[0]<2250 and abs(other[1]-r[1])<300:raise RuntimeError('Robot in shot corridor '+str(key))
                send(w=max(-.4,min(.4,-2*wrap(r[2]))),drib=15,charge=a.kick_power)
            if abs(wrap(r[2]))>.07:raise RuntimeError('Shot not aligned at firing time')
            lower_pulse();fired=True
            reason='human_confirmed_lower_kick_sent';print('LOWER KICK sent once',flush=True);return
        if a.carry_confirmed:
            if abs(wrap(r[2]))>.15:raise RuntimeError('Confirmed carry requires robot facing +X')
            state_change('CARRY_CONFIRMED')
        elif not manual_ball and held(r,ball):
            state_change('GRAB')
        if a.dribbler_only:
            print('STATIONARY DRIBBLER 15 for 3 seconds; no charge/kick/motion',flush=True)
            until=time.monotonic()+3
            while time.monotonic()<until:
                receive()
                if time.monotonic()-robots[('BLUE',0)][3]>.3:raise RuntimeError('BLUE0 vision lost')
                send(drib=15)
            reason='stationary_dribbler_test';return
        while True:
            receive();now=time.monotonic();r=robots[('BLUE',0)];dt=min(.05,now-last);last=now
            if now-r[3]>.3:raise RuntimeError('BLUE0 vision lost')
            if math.hypot(r[0]-motion_anchor[0],r[1]-motion_anchor[1])>25 or math.hypot(*v)<80:
                motion_anchor=r[:2];motion_at=now
            elif now-motion_at>3:raise RuntimeError('Motion command active but robot not moving')
            if now-start>100:raise RuntimeError('Cycle timeout')
            if abs(r[0])>2100 or abs(r[1])>1300:raise RuntimeError('Field boundary')
            if state not in ('VERIFY','CARRY_CONFIRMED') and (ball is None or now-ball[2]>.4):raise RuntimeError('Ball vision lost: stop rather than assume capture')
            target=(r[0],r[1]);heading=0.;speed=500.;acc=800.;drib=0;charge=0;kick=False
            if state=='CARRY_CONFIRMED':
                target=(0,0);speed=200;acc=300;drib=15
                if math.hypot(r[0],r[1])<70:
                    reason='center_reached_human_capture_confirmation_required';print('CENTER REACHED; no kick',flush=True);break
            elif state=='ALIGN':
                if abs(ball[0])>1900 or abs(ball[1])>1100:raise RuntimeError('Put ball away from boards for first capture')
                target=bypass(r,ball,(ball[0]-260,ball[1]))
                if math.hypot(r[0]-(ball[0]-260),r[1]-ball[1])<65 and abs(wrap(r[2]))<.12:state_change('GRAB')
            elif state=='GRAB':
                if math.hypot(ball[0]-r[0],ball[1]-r[1])>400:raise RuntimeError('Ball moved away during capture')
                target=(ball[0]-90,ball[1]);speed=160;drib=15
                if held(r,ball):
                    stable=stable or now
                    if now-stable>.5:state_change('CARRY')
                else:stable=None
                if now-state_at>12:raise RuntimeError('Capture timeout')
            elif state in ('CARRY','SETTLE','CHARGE'):
                drib=15;speed=200;acc=300;target=(0,0)
                if not held(r,ball):
                    lost=lost or now
                    if now-lost>.25:raise RuntimeError('Ball not retained at robot front')
                else:lost=None
                if state=='CARRY' and shoot_ready(r,ball):state_change('SETTLE')
                elif state=='SETTLE':
                    if shoot_ready(r,ball) and math.hypot(*v)<35:
                        stable=stable or now
                        if now-stable>.7:state_change('CHARGE')
                    else:stable=None
                elif state=='CHARGE':
                    charge=a.kick_power
                    if not shoot_ready(r,ball):raise RuntimeError('Lost shot alignment while charging')
                    if now-state_at>5:
                        # One lower-kick command. No upper/auto kick; no retry.
                        lower_pulse();fired=True;state_change('VERIFY');v=(0,0);omega=0
                        send();continue
            elif state=='VERIFY':
                send()
                if now-state_at>2:
                    reason='kick_command_sent';print(json.dumps({'fired':fired,'ball_after':ball[:2],'ball_age':now-ball[2]}),flush=True);break
                continue
            error=wrap(heading-r[2]);wanted=max(-1,min(1,2*error));omega+=max(-2*dt,min(2*dt,wanted-omega))
            if abs(error)>.3:speed=min(speed,100)
            distance=math.hypot(target[0]-r[0],target[1]-r[1])
            if distance<25:target=(r[0],r[1])
            v=ramp_velocity(target[0]-r[0],target[1]-r[1],v,dt,speed,acc)
            for key,other in robots.items():
                if key==('BLUE',0) or now-other[3]>.3:continue
                rx,ry=other[0]-r[0],other[1]-r[1];length=math.hypot(*v)
                lookahead=min(600,distance+150)
                if math.hypot(rx,ry)<300 or (length>1 and 0<(rx*v[0]+ry*v[1])/length<lookahead and abs(rx*v[1]-ry*v[0])/length<300):raise RuntimeError('Other robot blocks path '+str(key))
            send(*v,omega,drib,charge,kick)
            samples.append({'time':time.time(),'state':state,'robot':r[:3],'ball':ball[:2] if ball else None,'velocity':v,'omega':omega})
            tmp=status_path.with_suffix('.tmp');tmp.write_text(json.dumps({'state':'moving','target':target,'label':'BALL '+state,'speed':speed,'updated':time.time(),'dribbler':drib,'kicker':charge}));tmp.replace(status_path)
    except BaseException as e:
        reason=str(e) or type(e).__name__;raise
    finally:
        for _ in range(20):send();time.sleep(.02)
        status_path.write_text(json.dumps({'state':'paused','updated':time.time()}))
        out=Path(__file__).with_name('ball-cycle-'+time.strftime('%Y%m%d-%H%M%S')+'.json');out.write_text(json.dumps({'reason':reason,'fired':fired,'kick_setting':a.kick_power,'final_robot':robots[('BLUE',0)][:3],'final_ball':ball[:2] if ball else None,'samples':samples}))
        dec.s_outbound_real_low.close();dec.s_outbound_real_high.close();sock.close();lock.close()
        print('STOP sent; dribbler/charge/kick OFF. Result '+str(out),flush=True)

if __name__=='__main__':main()
