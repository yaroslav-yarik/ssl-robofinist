"""Predictive shot windows and explicit two-player passing decisions (mm, seconds)."""
from math import sqrt
from bridge import const
from bridge.auxiliary import aux


def lane_margin(field, start, end, ball_speed=2200, time_offset=0):
    length=aux.dist(start,end)
    if length<1:return 0
    duration=length/ball_speed
    velocity=(end-start)/duration
    margin=10000.
    for enemy in field.active_enemies(True):
        ev=enemy.get_vel()
        if ev.mag()>1000:ev=ev.unity()*1000
        delta=start-(enemy.get_pos()+ev*min(1.5,max(0,time_offset)));relative=velocity-ev
        t=max(0,min(duration,-(delta.x*relative.x+delta.y*relative.y)/max(1,relative.mag()**2)))
        margin=min(margin,(delta+relative*t).mag())
    return margin


def shot_window(field, ball=None, time_offset=0):
    ball=ball if ball is not None else field.ball.get_pos()
    goal=field.enemy_goal.center
    # Stay clear of posts, sample the mouth and select the widest body-free lane.
    candidates=[aux.Point(goal.x,y) for y in range(-300,301,50)]
    target=max(candidates,key=lambda p:(lane_margin(field,ball,p,time_offset=time_offset),-aux.dist(ball,p)))
    return target,lane_margin(field,ball,target,time_offset=time_offset)


MAX_PASS_LENGTH = const.FIELD_DX  # Half of the full 4500 mm field.


def defender_point(field):
    ball=field.ball.get_pos();sign=-field.polarity
    x=sign*max(-1450,min(-650,ball.x*sign-1200))
    return aux.Point(x,max(-400,min(400,ball.y*.35)))


def forward_point(field):
    ball=field.ball.get_pos();sign=-field.polarity
    x=sign*max(650,min(1250,ball.x*sign+1100))
    return aux.Point(x,max(-450,min(450,ball.y*.35)))


def support_point(field, receiver):
    ball=field.ball.get_pos();sign=-field.polarity
    candidates=[receiver.get_pos()]
    for advance in (500,850):
        x=max(-1500,min(1500,ball.x+sign*advance))
        for y in (-1050,-700,700,1050):candidates.append(aux.Point(x,y))
    def score(p):
        if aux.dist(ball,p)>MAX_PASS_LENGTH:return -10000
        if abs(p.x)>1600 and abs(p.y)<800:return -10000
        clearance=min((aux.dist(p,e.get_pos()) for e in field.active_enemies(True)),default=2000)
        lane=lane_margin(field,ball,p,1800)
        _,shot=shot_window(field,p)
        progress=(p.x-ball.x)*sign
        travel=aux.dist(p,receiver.get_pos())
        return min(clearance,700)*.4+min(lane,600)*.5+min(shot,400)*.4+progress*.18-travel*.15
    return max(candidates,key=score)


# Conservative GAME-02 measurements: rolling ground pass ~1.4 m/s,
# deceleration ~0.65 m/s². Re-evaluate in flight using observed velocity.
PASS_SPEED = 1400.
ROLL_DECEL = 650.


def ball_arrival(distance, speed=PASS_SPEED):
    remaining = speed*speed-2*ROLL_DECEL*distance
    if distance < 0 or remaining < 0:
        return float('inf')
    return (speed-sqrt(remaining))/ROLL_DECEL


def receiver_arrival(receiver, point):
    """Translation ETA with acceleration, braking and sideways momentum."""
    delta=point-receiver.get_pos();distance=delta.mag()
    if distance<20:return 0.
    direction=delta.unity();v=receiver.get_vel()
    projected=v.x*direction.x+v.y*direction.y
    initial=max(0,min(1000,projected))
    reverse=max(0,-projected)/2000
    sideways=abs(v.x*direction.y-v.y*direction.x)/2000
    distance+=max(0,-projected)**2/4000
    accel=2000.;peak=min(1000,sqrt(accel*distance+initial*initial/2))
    accelerate=max(0,(peak*peak-initial*initial)/(2*accel))
    brake=peak*peak/(2*accel)
    return reverse+sideways+max(0,(peak-initial)/accel)+peak/accel+max(0,distance-accelerate-brake)/max(1,peak)


def lead_point(field, receiver):
    """Choose forward receiving space, rather than extrapolating into defenders."""
    ball=field.ball.get_pos();sign=-field.polarity;current=receiver.get_pos()
    candidates=[]
    for advance in (250,450,650):
        for lateral in (0,-200,200):
            point=aux.Point(current.x+sign*advance,current.y+lateral)
            if abs(point.x)>1500 or abs(point.y)>1120:continue
            distance=aux.dist(ball,point)
            if not 450<distance<1350 or (point.x-ball.x)*sign<200:continue
            direction=(point-ball).unity();body=point+direction*95
            flight=ball_arrival(distance)
            # Sender can prepare while the receiver starts running. Limit the
            # amount of waiting so a "lead pass" doesn't become a long relocation.
            if receiver_arrival(receiver,body)>flight+.7:continue
            margin=lane_margin(field,ball,point,distance/flight)
            if margin<210 or lane_margin(field,current,body,1000)<210:continue
            _,shot=shot_window(field,point)
            clearance=min((aux.dist(point,e.get_pos()) for e in field.active_enemies(True)),default=2000)
            if clearance<250:continue
            score=(point.x-ball.x)*sign*.35+min(shot,400)*.5+min(margin,500)*.25-aux.dist(current,body)*.18
            candidates.append((score,point))
    return max(candidates,key=lambda item:item[0])[1] if candidates else None


def combination_point(field, receiver, direct_clearance):
    """A feasible first pass ranked by the next shot, not just advancement.

    Human paths describe separate pass/reception/shot actions. We select the
    first reception only; the second action is recalculated on actual contact.
    """
    ball=field.ball.get_pos();sign=-field.polarity
    lead=lead_point(field,receiver)
    candidates=[(support_point(field,receiver),False),(receiver.get_pos(),False)]
    if lead is not None:candidates.append((lead,True))
    choices=[]
    for point,moving in candidates:
        distance=aux.dist(ball,point)
        if not 450<distance<=MAX_PASS_LENGTH:continue
        flight=ball_arrival(distance)
        if flight==float('inf'):continue
        if abs(point.x)>1500 or abs(point.y)>1120:continue
        if (point.x-ball.x)*sign<-150:continue
        direction=(point-ball).unity()
        body=point+direction*95 if moving else point
        if receiver_arrival(receiver,body)>flight+.7:continue
        if lane_margin(field,receiver.get_pos(),body,1000)<210:continue
        margin=lane_margin(field,ball,point,distance/flight)
        if margin<190:continue
        # Preview likely defender positions when the receiver can shoot.
        finish,window=shot_window(field,point,time_offset=flight+.2)
        if window<165:continue
        clearance=min((aux.dist(point,e.get_pos()+e.get_vel()*min(flight,1.5))
                       for e in field.active_enemies(True)),default=2000)
        if clearance<250:continue
        # An open direct shot must not be replaced by an ornamental pass.
        if direct_clearance>=190 and window<direct_clearance+110:continue
        progress=(point.x-ball.x)*sign
        score=min(window,500)*1.4+min(margin,500)*.3+progress*.15-aux.dist(receiver.get_pos(),body)*.18
        if moving:score+=60
        choices.append((score,point,moving,finish,window))
    if not choices:return None
    _,point,moving,finish,window=max(choices,key=lambda choice:choice[0])
    return point,moving,finish,window


class PassPlan:
    """Lock sender/receiver until reception, interception or timeout."""
    def __init__(self,sender,receiver,point,ball,now,lead=False,finish_target=None):
        self.sender=sender;self.receiver=receiver;self.point=point;self.origin=ball
        self.started=now;self.launched=None;self.phase='prepare';self.contacts=0
        self.finish_target=finish_target
        self.lead=lead;self.flight_time=ball_arrival(aux.dist(ball,point))
    def update(self,field,bots,now):
        sender=next((b for b in bots if b.r_id==self.sender),None)
        receiver=next((b for b in bots if b.r_id==self.receiver),None)
        ball=field.ball.get_pos()
        if sender is None or receiver is None:return 'abort'
        if aux.dist(self.origin,self.point)>MAX_PASS_LENGTH:return 'abort'
        moved=aux.dist(ball,self.origin)
        if self.launched is None:
            # A moving ball without a sender contact is not evidence of our pass.
            if moved>100:
                direction=(self.point-self.origin).unity();travel=ball-self.origin
                aligned=travel.x*direction.x+travel.y*direction.y
                if aligned<50 or abs(travel.x*direction.y-travel.y*direction.x)>180:return 'abort'
                self.launched=now;self.phase='flight'
            elif now-self.started>4:return 'abort'
            else:
                ready=(aux.dist(receiver.get_pos(),self.point)<80 and receiver.get_vel().mag()<180
                       and abs(aux.wind_down_angle(receiver.get_angle()-(ball-receiver.get_pos()).arg()))<.18)
                if self.lead:
                    direction=(self.point-ball).unity()
                    body=self.point+direction*95
                    aligned=abs(aux.wind_down_angle(receiver.get_angle()-(ball-receiver.get_pos()).arg()))<.35
                    run=(body-receiver.get_pos()).unity();velocity=receiver.get_vel()
                    moving=velocity.x*run.x+velocity.y*run.y>=350
                    ready=(aligned and (moving or aux.dist(receiver.get_pos(),body)<80)
                           and receiver_arrival(receiver,body)<=self.flight_time-.12)
                speed=aux.dist(ball,self.point)/self.flight_time if self.lead else 1800
                self.phase='kick' if ready and lane_margin(field,ball,self.point,speed)>165 else 'prepare'
        if self.launched is not None:
            if any(aux.dist(e.get_pos(),ball)<125 for e in field.active_enemies(True)):return 'intercepted'
            touching=aux.dist(receiver.get_pos(),ball)<135 and moved>250
            self.contacts=self.contacts+1 if touching else 0
            if self.contacts>=2:return 'received'
            if now-self.launched>aux.dist(self.origin,self.point)/1400+2:return 'abort'
        return self.phase
