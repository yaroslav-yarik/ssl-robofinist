"""Continuous SSL-Vision-driven selected BLUE robot; existing FB4 decoder/config."""
import argparse, fcntl, json, math, select, signal, socket, sys, time
from pathlib import Path
from types import SimpleNamespace
from ball_drill import wrap, held, bypass
from command_gate import stopped
from slow_drive import ramp_velocity

def approach_speed(distance):
    # Reserve 350mm for the final slow pickup; begin braking well beforehand.
    return min(2000.,math.sqrt(300.**2+2*1800.*max(0.,distance-350.)))

def valid_field_ball(previous,candidate,now):
    if not all(math.isfinite(v) for v in candidate) or abs(candidate[0])>2230 or abs(candidate[1])>1480:return False
    return previous is None or math.hypot(candidate[0]-previous[0],candidate[1]-previous[1])<=250+6000*max(0,now-previous[2])

def pickup_pose(ball,offset):
    radial=math.atan2(ball[1],ball[0])
    angle=wrap(radial+math.pi) if math.hypot(ball[0],ball[1])>300 else 0.
    align=(ball[0]-260*math.cos(angle),ball[1]-260*math.sin(angle))
    if abs(align[0])>2150 or abs(align[1])>1400:angle=radial
    for _ in range(3):
        grab=(max(-2150,min(2150,ball[0]-105*math.cos(angle))),max(-1400,min(1400,ball[1]-105*math.sin(angle))))
        angle=math.atan2(ball[1]-grab[1],ball[0]-grab[0])
    target=(max(-2150,min(2150,ball[0]-offset*math.cos(angle))),max(-1400,min(1400,ball[1]-offset*math.sin(angle))))
    return angle,target

def pickup_route(robot,ball,angle,target):
    c,s=math.cos(angle),math.sin(angle)
    def local(point):return (point[0]*c+point[1]*s,-point[0]*s+point[1]*c)
    waypoint=bypass((*local(robot),robot[2]),local(ball),local(target))
    return (max(-2150,min(2150,waypoint[0]*c-waypoint[1]*s)),max(-1400,min(1400,waypoint[0]*s+waypoint[1]*c)))

def retained(robot,ball):
    # Slightly broader than pickup contact: tolerate visual lag while rolling.
    c,s=math.cos(robot[2]),math.sin(robot[2]);dx,dy=ball[0]-robot[0],ball[1]-robot[1]
    return 45<dx*c+dy*s<210 and abs(-dx*s+dy*c)<90

class Drill:
    def __init__(self):
        self.state='WAIT';self.at=0.;self.stable=None;self.contact=None;self.captured=None;self.drop_since=None;self.cycles=0;self.cooldown=0.;self.velocity=(0.,0.);self.omega=0.;self.last=None;self.note='Waiting for ball';self.anchor=None;self.motion_at=0.;self.dribbler_level=0.;self.pickup_angle=0.
    def transition(self,state,now):
        self.state=state;self.at=now;self.stable=None;self.note=state
    def pause(self,reason,now):
        self.transition('PAUSE',now);self.note=reason;self.velocity=(0.,0.);self.omega=0.;self.contact=None;self.captured=None;self.cooldown=now+5
    def step(self,now,robot,ball,others,geometry):
        dt=min(.05,max(0,now-(self.last if self.last is not None else now)));self.last=now
        out={'vx':0.,'vy':0.,'w':0.,'drib':0,'charge':0,'kick':False,'target':None,'state':self.state,'note':self.note,'speed':2000}
        def finish():
            desired=out['drib']
            if desired<=0 or self.state in ('WAIT','PAUSE'):
                self.dribbler_level=0.
            else:
                self.dribbler_level=min(float(desired),self.dribbler_level+15*dt)
            out['drib']=int(self.dribbler_level)
            out.update(state=self.state,note=self.note,cycles=self.cycles,possession='estimated' if self.captured is not None and (ball is None or now-ball[2]>.35) else 'vision')
            return out
        if not robot or now-robot[3]>.3 or geometry!=(4500,3000):
            self.pause('Waiting for fresh selected robot / field',now);return finish()
        if abs(robot[0])>2160 or abs(robot[1])>1410:
            self.pause('Field boundary: reposition robot',now);return finish()
        if self.state=='PAUSE':
            if now<self.cooldown:return finish()
            self.transition('WAIT',now)
        fresh=ball is not None and now-ball[2]<.35
        safe_ball=fresh and abs(ball[0])<=2230 and abs(ball[1])<=1480
        if self.state=='WAIT':
            self.velocity=(0.,0.);self.omega=0.;self.contact=None;self.captured=None;self.anchor=robot[:2];self.motion_at=now
            if now<self.cooldown:return finish()
            if safe_ball:
                self.stable=self.stable if self.stable is not None else now
                if now-self.stable>.4:self.transition('GRAB' if held(robot,ball) else 'ALIGN',now)
            else:self.stable=None;self.note='Waiting for visible ball on field'
            if self.state=='WAIT':return finish()
        target=robot[:2];speed=2000.;acc=2400.;drib=0;charge=0;kick=False;heading=0.
        if self.state in ('ALIGN','GRAB'):
            # Ball may disappear under the front only after fresh contact evidence.
            occluded_contact=(self.state=='GRAB' and self.contact is not None and ball is not None and now-ball[2]<.8 and 55<math.hypot(ball[0]-robot[0],ball[1]-robot[1])<175 and abs(wrap(robot[2]-self.pickup_angle))<.12)
            if not fresh and not occluded_contact:
                self.pause('Ball lost before capture',now);return finish()
            if self.state=='ALIGN':
                if not safe_ball:self.pause('Ball outside field',now);return finish()
                speed=approach_speed(math.hypot(ball[0]-robot[0],ball[1]-robot[1]))
                heading,align=pickup_pose(ball,260);self.pickup_angle=heading
                target=pickup_route(robot,ball,heading,align)
                if math.hypot(robot[0]-align[0],robot[1]-align[1])<65 and abs(wrap(robot[2]-heading))<.12:
                    self.transition('GRAB',now);self.contact=None
            if self.state=='GRAB':
                heading,target=pickup_pose(ball,105);self.pickup_angle=heading;speed=300.;drib=15
                if held(robot,ball) and (fresh or occluded_contact):
                    self.contact=self.contact if self.contact is not None else now
                    if now-self.contact>.4 and self.dribbler_level>=12:
                        self.captured=now;self.transition('CARRY',now)
                else:self.contact=None
                if now-self.at>12:self.pause('Capture timeout',now);return finish()
        if self.state in ('CARRY','SETTLE','CHARGE'):
            target=(0.,0.);drib=15;speed=600.;acc=800.
            # Verified dribbler operation permits a bounded occlusion estimate.
            # A freshly visible displaced ball cancels possession immediately.
            if fresh and self.captured is not None and ball[2]>self.captured and not retained(robot,ball):
                self.drop_since=self.drop_since if self.drop_since is not None else now
                if now-self.drop_since>.2:self.pause('Ball dropped: reacquire',now);return finish()
            else:self.drop_since=None
            if self.captured is None or now-self.captured>12+abs(wrap(self.pickup_angle))/.25:
                self.pause('Capture estimate expired',now);return finish()
            ready=math.hypot(robot[0],robot[1])<100 and abs(wrap(robot[2]))<.07
            if self.state=='CARRY':
                # Withdraw from the ball's original location without rotating it off the roller.
                heading=self.pickup_angle
                if robot[0]*math.cos(heading)+robot[1]*math.sin(heading)>0:
                    speed=300.;acc=400.
                if math.hypot(robot[0],robot[1])<100:self.transition('SETTLE',now)
            if self.state=='SETTLE':
                heading=0.
                speed=150.
                if ready and math.hypot(*self.velocity)<35:
                    if now-self.at>.7:self.transition('CHARGE',now)
                else:self.at=now
            if self.state=='CHARGE':
                speed=100.;charge=6
                if abs(wrap(robot[2]))>.2 or math.hypot(robot[0],robot[1])>130:
                    self.pause('Shot pose lost',now);return finish()
                if now-self.at>=5 and ready:
                    self.cycles+=1;self.transition('PULSE',now);self.velocity=(0.,0.);self.omega=0.
        if self.state=='PULSE':
            if now-self.at<.1:
                out.update(drib=15,charge=6,kick=True);return finish()
            self.transition('WAIT',now);self.cooldown=now+2.;self.captured=None;self.contact=None;self.velocity=(0.,0.);return finish()
        if now-self.at>25:self.pause('Stage timeout',now);return finish()
        error=wrap(heading-robot[2]);with_ball=self.state in ('CARRY','SETTLE','CHARGE')
        rotation_limit=.25 if with_ball else 1.;rotation_acc=.4 if with_ball else 2.
        wanted=max(-rotation_limit,min(rotation_limit,2*error));self.omega+=max(-rotation_acc*dt,min(rotation_acc*dt,wanted-self.omega))
        if abs(error)>.3:speed=min(speed,100.)
        distance=math.hypot(target[0]-robot[0],target[1]-robot[1])
        self.velocity=ramp_velocity(target[0]-robot[0],target[1]-robot[1],self.velocity,dt,speed,acc)
        length=math.hypot(*self.velocity)
        if self.anchor is None or math.hypot(robot[0]-self.anchor[0],robot[1]-self.anchor[1])>25 or length<80:
            self.anchor=robot[:2];self.motion_at=now
        elif now-self.motion_at>3:self.pause('No movement response',now);return finish()
        # Other robots do not block this drill, explicitly requested by user.
        out.update(vx=self.velocity[0],vy=self.velocity[1],w=self.omega,drib=drib,charge=charge,kick=kick,target=target,speed=speed)
        return finish()


def main():
    p=argparse.ArgumentParser();p.add_argument('--project',required=True);p.add_argument('--interface',required=True);p.add_argument('--robot-id',type=int,default=0,choices=range(16));a=p.parse_args();root=Path(a.project);robot_key=('BLUE',a.robot_id)
    sys.path.insert(0,str(root/'PAcmaCS'/'transnet'));sys.path.insert(0,str(root/'PAcmaCS'/'control_decoder'))
    from protopy.vision.ssl_vision_wrapper_pb2 import SSL_WrapperPacket
    from control_models.footbot4 import FB4Decoder
    import yaml
    lock=open(root/'StrategyTemplate'/'.runner-BLUE.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    dec=FB4Decoder(yaml.safe_load((root/'PAcmaCS'/'config.yml').read_text()),lambda *unused:None)
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);sock.bind(('',10006));sock.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,socket.inet_aton('224.5.23.2')+socket.inet_aton(a.interface));sock.setblocking(False)
    robots={};ball=None;geometry=None;frames={};drill=Drill();directory=Path(__file__).parent;last_status=0;last_label=None;last_sample=0
    def send(action):
        r=robots.get(robot_key);heading=r[2] if r else 0.;c,s=math.cos(heading),math.sin(heading)
        cmd=stopped(a.robot_id);cmd.update(forward_vel=action['vx']*c+action['vy']*s,left_vel=-action['vx']*s+action['vy']*c,angular_vel=-action['w'],dribbler_setting=action['drib'],kicker_setting=action['charge'],kick_forward=action['kick'])
        dec.process(SimpleNamespace(robot_commands=[SimpleNamespace(**cmd)],isteamyellow=False))
    def stop_signal(*unused):raise KeyboardInterrupt
    signal.signal(signal.SIGINT,stop_signal);signal.signal(signal.SIGTERM,stop_signal)
    log=(directory/'auto-ball-events.jsonl').open('a',buffering=1)
    zero=dict(vx=0,vy=0,w=0,drib=0,charge=0,kick=False)
    print(f'AUTO BLUE{a.robot_id}; free2000/2400 carry600/800 pickup300 dribbler0->15 in1s lower6 charge5s pulse100ms',flush=True)
    try:
        while True:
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
                bs=[b for b in d.balls if b.confidence>=.7 and valid_field_ball(ball,(b.x,b.y),now)]
                if bs:
                    b=max(bs,key=lambda b:b.confidence) if ball is None else min(bs,key=lambda b:math.hypot(b.x-ball[0],b.y-ball[1]));ball=(b.x,b.y,now)
            now=time.monotonic();robot=robots.get(robot_key);action=drill.step(now,robot,ball,[v for k,v in robots.items() if k!=robot_key],geometry);send(action)
            label=(action['state'],action['note'],action['cycles'])
            if label!=last_label:
                event={'time':time.time(),'robot_id':a.robot_id,**action};log.write(json.dumps(event)+'\n');print(json.dumps(event),flush=True);last_label=label
            if now-last_status>.1:
                state={'robot_id':a.robot_id,'state':'moving' if action['target'] is not None else action['state'].lower(),'label':'AUTO '+action['state']+' '+action['note'],'target':action['target'],'speed':action['speed'],'updated':time.time(),'dribbler':action['drib'],'kicker':action['charge'],'cycles':action['cycles'],'possession':action['possession']}
                tmp=directory/'motion-status.tmp';tmp.write_text(json.dumps(state));tmp.replace(directory/'motion-status.json');last_status=now
            if now-last_sample>.1:
                sample={'time':time.time(),'robot':robot,'ball':ball,'action':action};log.write(json.dumps(sample)+'\n');last_sample=now
    except KeyboardInterrupt:print('Stopping AUTO',flush=True)
    finally:
        for _ in range(20):send(zero);time.sleep(.02)
        (directory/'motion-status.json').write_text(json.dumps({'robot_id':a.robot_id,'state':'paused','updated':time.time(),'label':'AUTO STOPPED'}));log.close();sock.close();dec.s_outbound_real_low.close();dec.s_outbound_real_high.close();lock.close();print('STOP; all ball actuators OFF',flush=True)

if __name__=='__main__':main()
