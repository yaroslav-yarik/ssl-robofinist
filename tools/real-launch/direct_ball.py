"""Direct pickup, turn towards +X goal and ground kick; launch separately."""
import heapq
import argparse, fcntl, json, math, select, signal, socket, sys, time
from pathlib import Path
from types import SimpleNamespace
from auto_ball import approach_speed, valid_field_ball, retained
from ball_drill import wrap, ball_local
from command_gate import stopped
from slow_drive import ramp_velocity


def bounded(point):
    return max(-2150., min(2150., point[0])), max(-1400., min(1400., point[1]))


# Live SSL-Vision: depth500, width1300, robot radius90; extra30mm margin.
ZONE_X=1750.-120.
ZONE_Y=650.+120.

def in_zone(point, margin=True):
    x,y=point[:2]
    return abs(x)>=(ZONE_X if margin else 1750.) and abs(y)<=(ZONE_Y if margin else 650.)

def outside_zone(point):
    x,y=bounded(point)
    if not in_zone((x,y)):return x,y
    sx=1 if x>=0 else -1;sy=1 if y>=0 else -1
    candidates=[(sx*(ZONE_X-20),y),(x,sy*(ZONE_Y+20))]
    return min(candidates,key=lambda p:math.hypot(p[0]-x,p[1]-y))

def crosses_zone(a,b,extra=0.):
    # Slab intersection, including touching the expanded rectangle.
    for left,right in [(-10000.,-ZONE_X+extra),(ZONE_X-extra,10000.)]:
        lo,hi=0.,1.
        for start,delta,mn,mx in [(a[0],b[0]-a[0],left,right),(a[1],b[1]-a[1],-ZONE_Y-extra,ZONE_Y+extra)]:
            if abs(delta)<1e-9:
                if not mn<=start<=mx:lo=2.;break
            else:
                u,v=(mn-start)/delta,(mx-start)/delta
                lo=max(lo,min(u,v));hi=min(hi,max(u,v))
        if lo<=hi:return True
    return False

def zone_route(robot,target):
    target=outside_zone(target)
    if abs(target[0])>=ZONE_X-60 and abs(target[1])<=ZONE_Y+60:
        sx=1 if target[0]>=0 else -1;sy=1 if target[1]>=0 else -1
        target=min([(sx*(ZONE_X-160),target[1]),(target[0],sy*(ZONE_Y+160))],key=lambda p:math.dist(p,target))
    if abs(robot[0])>=ZONE_X-60 and abs(robot[1])<=ZONE_Y+60:
        sx=1 if robot[0]>=0 else -1;sy=1 if robot[1]>=0 else -1
        return min([(sx*(ZONE_X-160),robot[1]),(robot[0],sy*(ZONE_Y+160))],key=lambda p:math.dist(p,robot[:2]))
    if not crosses_zone(robot,target,60):return target
    nodes=[robot[:2],target]+[(sx*(ZONE_X-160),sy*(ZONE_Y+160)) for sx in (-1,1) for sy in (-1,1)]
    queue=[(0.,0,[])];visited=set()
    while queue:
        cost,i,path=heapq.heappop(queue)
        if i in visited:continue
        visited.add(i)
        if i==1:return nodes[path[1]]
        for j,node in enumerate(nodes):
            if j not in visited and not crosses_zone(nodes[i],node,60):
                heapq.heappush(queue,(cost+math.dist(nodes[i],node),j,path+[i]))
    return robot[:2]

def zone_clearance(point):
    return math.hypot(max(0.,ZONE_X-abs(point[0])),max(0.,abs(point[1])-ZONE_Y))


ARC_RADIUS=160.
ARC_SPEED=1000.
LOWER_PICKUP_CW=math.radians(15.)
CAPTURE_ANGLE=math.radians(4.5)  # Final pickup heading tolerance, radians.

def ball_bearing(robot,ball,polarity=1):
    bearing=math.atan2(ball[1]-robot[1],ball[0]-robot[0])
    return wrap(bearing-(LOWER_PICKUP_CW if ball[1]*polarity<0 else 0.))

def precise_contact(robot,ball,polarity=1):
    distance=math.dist(robot[:2],ball[:2])
    error=wrap(ball_bearing(robot,ball,polarity)-robot[2])
    return 55<distance*math.cos(error)<155 and abs(error)<CAPTURE_ANGLE


def near_board(ball):
    # Geometry max_robot_radius90mm: one robot width is180mm.
    return 2250.-abs(ball[0])<=180. or 1500.-abs(ball[1])<=180.


def pickup_heading(ball):
    goal=math.atan2(-ball[1],-ball[0]) if ball[0]<=0 and ball[1]<0 else math.atan2(-ball[1],2250.-ball[0])
    # Prefer facing the goal; at a board choose the closest reachable heading.
    for offset in (0.,.4,-.4,.8,-.8,1.2,-1.2,1.6,-1.6,math.pi):
        angle=wrap(goal+offset)
        rear=(ball[0]-ARC_RADIUS*math.cos(angle),ball[1]-ARC_RADIUS*math.sin(angle))
        if rear==bounded(rear) and not (abs(rear[0])>=ZONE_X-100 and abs(rear[1])<=ZONE_Y+100):return angle
    return goal

def arc_waypoint(robot,ball,heading,side=None):
    polar=math.atan2(robot[1]-ball[1],robot[0]-ball[0])
    rear=wrap(heading+math.pi);delta=wrap(rear-polar)
    if side is None:
        candidates=[]
        for direction in (-1,1):
            travel=(direction*(rear-polar))%(2*math.pi)
            score=travel
            for n in range(1,33):
                a=polar+direction*travel*n/32
                raw=(ball[0]+ARC_RADIUS*math.cos(a),ball[1]+ARC_RADIUS*math.sin(a))
                if raw!=bounded(raw) or in_zone(raw):score+=10
            candidates.append((score,direction))
        side=min(candidates)[1]
    remaining=(side*(rear-polar))%(2*math.pi)
    if abs(delta)<.4:
        return (ball[0]-ARC_RADIUS*math.cos(heading),ball[1]-ARC_RADIUS*math.sin(heading)),side,True
    angle=polar+side*min(.35,remaining)
    return bounded((ball[0]+ARC_RADIUS*math.cos(angle),ball[1]+ARC_RADIUS*math.sin(angle))),side,False


class Drill:
    def __init__(self,polarity=1):
        self.polarity=polarity
        self.state='WAIT';self.note='Waiting for ball';self.last=None
        self.velocity=(0.,0.);self.omega=0.;self.dribbler_level=0.
        self.contact=None;self.anchor=None;self.charging=None;self.at=0.
        self.cooldown=0.;self.cycles=0;self.arc_side=None;self.arc_ball=None;self.carry_heading=0.;self.hidden_goal=None;self.seat_start=None;self.seat_distance=100.;self.after_seat='AIM'

    def transition(self,state,now):
        self.state=state;self.note=state;self.at=now

    def step(self,now,robot,ball,others,geometry):
        dt=min(.05,max(0.,now-(self.last if self.last is not None else now)));self.last=now
        out=dict(vx=0.,vy=0.,w=0.,drib=0,charge=0,kick=False,autokick=False,target=None,speed=2000.)
        def finish():
            self.dribbler_level=min(15.,self.dribbler_level+15.*dt) if out['drib'] else 0.
            out['drib']=int(self.dribbler_level)
            out.update(state=self.state,note=self.note,cycles=self.cycles,
                       possession='estimated' if self.state in ('AIM','OCCLUDED_CHARGE','OCCLUDED_AUTOKICK') and not fresh else 'vision')
            return out
        fresh=ball is not None and now-ball[2]<.35
        # Only selected pose freshness and physical field limits gate every command.
        if not robot or now-robot[3]>.3 or not all(math.isfinite(v) for v in robot[:3]) or abs(robot[0])>2160 or abs(robot[1])>1410:
            self.transition('WAIT',now);self.note='Waiting for fresh robot inside field'
            self.velocity=(0.,0.);self.omega=0.;self.contact=None;self.charging=None
            return finish()
        if in_zone(robot):
            self.transition('EXIT_ZONE',now);self.note='Slow exit from goalkeeper zone'
            self.contact=None;self.charging=None
            sx=1 if robot[0]>=0 else -1;sy=1 if robot[1]>=0 else -1
            target=min([(sx*(ZONE_X-160),robot[1]),(robot[0],sy*(ZONE_Y+160))],key=lambda p:math.dist(p,robot[:2]))
            dx,dy=target[0]-robot[0],target[1]-robot[1]
            heading=math.atan2(dy,dx);error=wrap(heading-robot[2])
            self.omega=max(-.5,min(.5,2.*error))
            self.velocity=ramp_velocity(dx,dy,self.velocity,dt,200.,400.) if abs(error)<.2 else (0.,0.)
            out.update(vx=self.velocity[0],vy=self.velocity[1],w=self.omega,target=target,speed=200.)
            return finish()
        if self.state=='EXIT_ZONE':
            self.transition('WAIT',now);self.velocity=(0.,0.);self.omega=0.
        if self.state in ('WAIT','APPROACH','GRAB') and fresh and in_zone(ball,margin=False):
            self.transition('WAIT',now);self.note='Ball inside goalkeeper zone: waiting'
            self.velocity=(0.,0.);self.omega=0.;self.contact=None;self.charging=None
            return finish()
        # User-requested occlusion fallback: try sensor kick before abandoning play.
        if self.state in ('APPROACH','GRAB','CARRY','AIM') and not fresh and ball is not None:
            self.anchor=ball[:2]
            self.hidden_goal=math.atan2(-robot[1],2250.-robot[0]) if ball[0]>0 and ball[1]<0 else None
            if self.charging is None:self.charging=now
            self.transition('OCCLUDED_CHARGE',now)
            self.velocity=(0.,0.);self.omega=0.
        if self.state=='OCCLUDED_CHARGE':
            out.update(drib=15,charge=6)
            self.note='Ball hidden: charging for sensor kick'
            ready=True
            if self.hidden_goal is not None:
                error=wrap(self.hidden_goal-robot[2])
                wanted=max(-.25,min(.25,2.*error))
                self.omega+=max(-.4*dt,min(.4*dt,wanted-self.omega))
                out['w']=self.omega
                ready=abs(error)<.07
                self.note='Ball hidden: turn towards goal, then sensor kick'
            if now-self.charging>=5. and ready:
                out['w']=0.;self.omega=0.
                self.cycles+=1;self.transition('OCCLUDED_AUTOKICK',now)
                out['autokick']=True
            return finish()
        if self.state=='OCCLUDED_AUTOKICK':
            if now-self.at<1.:
                out.update(drib=15,charge=6,autokick=True);return finish()
            self.transition('WAIT',now);self.cooldown=now+2.
            self.velocity=(0.,0.);self.omega=0.;self.charging=None;self.contact=None
            return finish()
        if self.state=='AUTOKICK':
            shot_heading=math.atan2(-self.anchor[1],2250.-self.anchor[0])
            if abs(wrap(shot_heading-robot[2]))>.12:
                self.transition('AIM',now);return finish()
            if now-self.at<1.:
                out.update(drib=15,charge=6,autokick=True);return finish()
            self.transition('WAIT',now);self.cooldown=now+2.
            self.velocity=(0.,0.);self.omega=0.;self.charging=None;self.contact=None
            return finish()
        if self.state=='WAIT':
            if now<self.cooldown or not fresh:return finish()
            self.transition('APPROACH',now);self.arc_side=None;self.arc_ball=None
        target=robot[:2];heading=robot[2];speed=2000.;acc=2400.
        if self.state in ('APPROACH','GRAB'):
            if not fresh:
                self.transition('WAIT',now);self.note='Waiting for visible ball'
                self.velocity=(0.,0.);self.omega=0.;self.contact=None;self.charging=None
                return finish()
            dx,dy=ball[0]-robot[0],ball[1]-robot[1]
            distance=math.hypot(dx,dy);heading=pickup_heading(ball)
            speed=approach_speed(distance)
            out['drib']=15
            board=near_board(ball)
            if board:heading=ball_bearing(robot,ball,self.polarity)
            if self.state=='APPROACH' and board:
                target=bounded((ball[0]-105.*math.cos(heading),ball[1]-105.*math.sin(heading)))
                if distance<350. and abs(wrap(robot[2]-heading))<CAPTURE_ANGLE:
                    self.transition('GRAB',now);self.contact=None
            elif self.state=='APPROACH':
                if self.arc_ball is None or math.dist(ball[:2],self.arc_ball)>200.:
                    self.arc_side=None;self.arc_ball=ball[:2]
                target,self.arc_side,behind=arc_waypoint(robot,ball,heading,self.arc_side)
                # Face the ball while circling; align with the shot at the rear.
                facing=ball_bearing(robot,ball,self.polarity)
                heading=facing
                if distance<700.:speed=min(speed,ARC_SPEED) if behind else ARC_SPEED
                if behind and math.dist(robot[:2],target)<65. and abs(wrap(robot[2]-heading))<CAPTURE_ANGLE:
                    self.transition('GRAB',now);self.contact=None
            if self.state=='GRAB':
                heading=ball_bearing(robot,ball,self.polarity)
                target=bounded((ball[0]-105.*math.cos(heading),ball[1]-105.*math.sin(heading)))
                out.update(drib=15,charge=6);speed=300.;acc=800.
                if self.charging is None:self.charging=now
                if precise_contact(robot,ball,self.polarity):
                    self.contact=self.contact if self.contact is not None else now
                    if now-self.contact>=.25 and self.dribbler_level>=12:
                        self.anchor=ball[:2];self.carry_heading=robot[2]
                        self.after_seat='CARRY' if ball[0]<=0 and ball[1]<0 else 'AIM'
                        self.seat_start=robot[:2];self.seat_distance=0.
                        for advance in range(100,0,-1):
                            endpoint=(robot[0]+advance*math.cos(robot[2]),robot[1]+advance*math.sin(robot[2]))
                            if abs(endpoint[0])<=2150 and abs(endpoint[1])<=1400 and not crosses_zone(robot,endpoint):
                                self.seat_distance=float(advance);break
                        self.transition('SEAT',now)
                else:self.contact=None
                if distance>500.:
                    self.transition('APPROACH',now);self.charging=None;out.update(drib=15,charge=0)
        if self.state=='SEAT':
            c,s=math.cos(self.carry_heading),math.sin(self.carry_heading)
            progress=(robot[0]-self.seat_start[0])*c+(robot[1]-self.seat_start[1])*s
            remaining=max(0.,self.seat_distance-progress)
            if remaining<=5. or now-self.at>3.:
                self.velocity=(0.,0.);self.omega=0.;self.transition(self.after_seat,now)
                if ball is not None and fresh and retained(robot,ball):self.anchor=ball[:2]
            else:
                wanted=min(200.,max(0.,-60.+math.sqrt(3600.+800.*remaining)))
                previous=max(0.,self.velocity[0]*c+self.velocity[1]*s)
                forward=previous+max(-400.*dt,min(400.*dt,wanted-previous))
                self.velocity=(forward*c,forward*s);self.omega=0.
                endpoint=(robot[0]+forward*c*(.15+forward/800.),robot[1]+forward*s*(.15+forward/800.))
                if crosses_zone(robot,endpoint):self.velocity=(0.,0.)
                target=(self.seat_start[0]+self.seat_distance*c,self.seat_start[1]+self.seat_distance*s)
                out.update(vx=self.velocity[0],vy=self.velocity[1],drib=15,charge=6,target=target,speed=200.)
                self.note='Seat ball: 100mm straight forward'
                return finish()
        if self.state=='CARRY':
            # Negative-Y pickup withdraws into the field, keeping roller orientation.
            out.update(drib=15,charge=6);target=(0.,0.)
            heading=self.carry_heading;speed=600.;acc=800.
            if robot[0]*math.cos(heading)+robot[1]*math.sin(heading)>0:
                speed=300.;acc=400.
            if fresh and retained(robot,ball):self.anchor=ball[:2]
            elif fresh and math.dist(robot[:2],ball[:2])>350.:
                self.transition('APPROACH',now);self.contact=None;self.charging=None
                self.velocity=(0.,0.);self.omega=0.;return finish()
            if math.hypot(robot[0],robot[1])<100.:self.transition('AIM',now)
        if self.state=='AIM':
            out.update(drib=15,charge=6);speed=600.;acc=800.
            if fresh and retained(robot,ball):self.anchor=ball[:2]
            elif fresh and math.hypot(ball[0]-robot[0],ball[1]-robot[1])>350.:
                self.transition('APPROACH',now);self.contact=None;self.charging=None
                self.velocity=(0.,0.);self.omega=0.;out.update(drib=0,charge=0);return finish()
            # Orbit the captured ball instead of turning it away from the roller.
            heading=math.atan2(-self.anchor[1],2250.-self.anchor[0])
            error=wrap(heading-robot[2]);lead=max(-.04,min(.04,error))
            orbit=robot[2]+lead
            target=bounded((self.anchor[0]-105.*math.cos(orbit),self.anchor[1]-105.*math.sin(orbit)))
            if abs(error)<.07 and math.hypot(*self.velocity)<35. and now-self.charging>=5.:
                self.cycles+=1;self.transition('AUTOKICK',now)
                self.velocity=(0.,0.);self.omega=0.
                out.update(drib=15,charge=6,autokick=True);return finish()
        target=zone_route(robot,target)
        speed=min(speed,math.sqrt(2.*800.*max(0.,zone_clearance(robot)-30.)))
        error=wrap(heading-robot[2]);limit=.25 if self.state in ('CARRY','AIM') else (3. if self.state=='APPROACH' else 1.)
        angular_acc=.4 if self.state in ('CARRY','AIM') else (6. if self.state=='APPROACH' else 2.)
        wanted=max(-limit,min(limit,2.*error))
        self.omega+=max(-angular_acc*dt,min(angular_acc*dt,wanted-self.omega))
        if abs(error)>.3:speed=min(speed,100.)
        if self.state=='GRAB' and abs(error)>CAPTURE_ANGLE:
            self.velocity=(0.,0.);target=robot[:2]
        self.velocity=ramp_velocity(target[0]-robot[0],target[1]-robot[1],self.velocity,dt,speed,acc)
        if self.state=='GRAB':
            # Final contact is forward-only in the robot frame; rotate to correct lateral error.
            c,s=math.cos(robot[2]),math.sin(robot[2])
            forward=max(0.,self.velocity[0]*c+self.velocity[1]*s)
            self.velocity=(forward*c,forward*s)
        magnitude=math.hypot(*self.velocity)
        horizon=.15+magnitude/(2.*800.)
        stop_point=(robot[0]+self.velocity[0]*horizon,robot[1]+self.velocity[1]*horizon)
        if crosses_zone(robot,stop_point):
            self.velocity=(0.,0.);self.note='Braking before goalkeeper zone'
        out.update(vx=self.velocity[0],vy=self.velocity[1],w=self.omega,target=target,speed=speed)
        return finish()


class TeamDrill:
    """Same policy in an attack-to-+X frame, converted back to the physical field."""
    def __init__(self,team='BLUE',polarity=None):
        if team not in ('BLUE','YELLOW'):raise ValueError('Unknown team')
        self.team=team
        self.polarity=polarity if polarity is not None else (-1 if team=='BLUE' else 1)
        if self.polarity not in (-1,1):raise ValueError('polarity must be -1 or +1')
        self.policy=Drill(self.polarity)
    def point(self,point):
        return (self.polarity*point[0],self.polarity*point[1],*point[2:]) if point is not None else None
    def robot(self,robot):
        if robot is None:return None
        return (self.polarity*robot[0],self.polarity*robot[1],wrap(robot[2]+(math.pi if self.polarity<0 else 0)),robot[3])
    def step(self,now,robot,ball,others,geometry):
        a=self.policy.step(now,self.robot(robot),self.point(ball),[self.robot(r) for r in others],geometry)
        a['vx']*=self.polarity;a['vy']*=self.polarity
        if a['target'] is not None:a['target']=self.point(a['target'])
        return a

def main():
    p=argparse.ArgumentParser();p.add_argument('--project',required=True);p.add_argument('--interface',required=True);p.add_argument('--robot-id',type=int,default=6,choices=range(16));p.add_argument('--team',choices=('BLUE','YELLOW'),default='BLUE');p.add_argument('--polarity',type=int,choices=(-1,1));a=p.parse_args();root=Path(a.project);robot_key=(a.team,a.robot_id)
    sys.path.insert(0,str(root/'PAcmaCS'/'transnet'));sys.path.insert(0,str(root/'PAcmaCS'/'control_decoder'))
    from protopy.vision.ssl_vision_wrapper_pb2 import SSL_WrapperPacket
    from control_models.footbot4 import FB4Decoder
    import yaml
    lock=open(root/'StrategyTemplate'/'.runner-BLUE.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    dec=FB4Decoder(yaml.safe_load((root/'PAcmaCS'/'config.yml').read_text()),lambda *unused:None)
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);sock.bind(('',10006));sock.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,socket.inet_aton('224.5.23.2')+socket.inet_aton(a.interface));sock.setblocking(False)
    robots={};ball=None;geometry=None;frames={};drill=TeamDrill(a.team,a.polarity);directory=Path(__file__).parent;last_status=0;last_label=None;last_sample=0
    def send(action):
        r=robots.get(robot_key);heading=r[2] if r else 0.;c,s=math.cos(heading),math.sin(heading)
        cmd=stopped(a.robot_id);cmd.update(forward_vel=action['vx']*c+action['vy']*s,left_vel=-action['vx']*s+action['vy']*c,angular_vel=-action['w'],dribbler_setting=action['drib'],kicker_setting=action['charge'],kick_forward=False,auto_kick_forward=action['autokick'])
        dec.process(SimpleNamespace(robot_commands=[SimpleNamespace(**cmd)],isteamyellow=(a.team=='YELLOW')))
    def stop_signal(*unused):raise KeyboardInterrupt
    signal.signal(signal.SIGINT,stop_signal);signal.signal(signal.SIGTERM,stop_signal)
    log=(directory/'direct-ball-events.jsonl').open('a',buffering=1)
    zero=dict(vx=0,vy=0,w=0,drib=0,charge=0,kick=False,autokick=False)
    print(f'DIRECT {a.team}{a.robot_id}; attack {drill.polarity:+d}X; free2000/2400 direct shot; pickup300 turn0.25rad/s dribbler0->15 in1s lower autokick6 charge5s arm1s',flush=True)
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
                event={'time':time.time(),'robot_id':a.robot_id,'team':a.team,'polarity':drill.polarity,**action};log.write(json.dumps(event)+'\n');print(json.dumps(event),flush=True);last_label=label
            if now-last_status>.1:
                state={'robot_id':a.robot_id,'team':a.team,'polarity':drill.polarity,'state':'moving' if action['target'] is not None else action['state'].lower(),'label':'DIRECT '+action['state']+' '+action['note'],'target':action['target'],'speed':action['speed'],'updated':time.time(),'dribbler':action['drib'],'kicker':action['charge'],'autokick':action['autokick'],'cycles':action['cycles'],'possession':action['possession']}
                tmp=directory/'motion-status.tmp';tmp.write_text(json.dumps(state));tmp.replace(directory/'motion-status.json');last_status=now
            if now-last_sample>.1:
                sample={'time':time.time(),'robot':robot,'ball':ball,'action':action};log.write(json.dumps(sample)+'\n');last_sample=now
    except KeyboardInterrupt:print('Stopping DIRECT',flush=True)
    finally:
        for _ in range(20):send(zero);time.sleep(.02)
        (directory/'motion-status.json').write_text(json.dumps({'robot_id':a.robot_id,'team':a.team,'polarity':drill.polarity,'state':'paused','updated':time.time(),'label':'DIRECT STOPPED'}));log.close();sock.close();dec.s_outbound_real_low.close();dec.s_outbound_real_high.close();lock.close();print('STOP; all ball actuators OFF',flush=True)

if __name__=='__main__':main()
