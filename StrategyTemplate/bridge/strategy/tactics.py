"""Predictive shot windows and explicit two-player passing decisions (mm, seconds)."""
from math import cos
from bridge import const
from bridge.auxiliary import aux


def lane_margin(field, start, end, ball_speed=2200):
    length=aux.dist(start,end)
    if length<1:return 0
    duration=length/ball_speed
    velocity=(end-start)/duration
    margin=10000.
    for enemy in field.active_enemies(True):
        ev=enemy.get_vel()
        if ev.mag()>1000:ev=ev.unity()*1000
        delta=start-enemy.get_pos();relative=velocity-ev
        t=max(0,min(duration,-(delta.x*relative.x+delta.y*relative.y)/max(1,relative.mag()**2)))
        margin=min(margin,(delta+relative*t).mag())
    return margin


def shot_window(field, ball=None):
    ball=ball if ball is not None else field.ball.get_pos()
    goal=field.enemy_goal.center
    # Stay clear of posts, sample the mouth and select the widest body-free lane.
    candidates=[aux.Point(goal.x,y) for y in range(-300,301,50)]
    target=max(candidates,key=lambda p:(lane_margin(field,ball,p),-aux.dist(ball,p)))
    return target,lane_margin(field,ball,target)


def support_point(field, receiver):
    ball=field.ball.get_pos();sign=-field.polarity
    candidates=[receiver.get_pos()]
    for advance in (500,850):
        x=max(-1500,min(1500,ball.x+sign*advance))
        for y in (-1050,-700,700,1050):candidates.append(aux.Point(x,y))
    def score(p):
        if abs(p.x)>1600 and abs(p.y)<800:return -10000
        clearance=min((aux.dist(p,e.get_pos()) for e in field.active_enemies(True)),default=2000)
        lane=lane_margin(field,ball,p,1800)
        _,shot=shot_window(field,p)
        progress=(p.x-ball.x)*sign
        travel=aux.dist(p,receiver.get_pos())
        return min(clearance,700)*.4+min(lane,600)*.5+min(shot,400)*.4+progress*.18-travel*.15
    return max(candidates,key=score)


class PassPlan:
    """Lock sender/receiver until reception, interception or timeout."""
    def __init__(self,sender,receiver,point,ball,now):
        self.sender=sender;self.receiver=receiver;self.point=point;self.origin=ball
        self.started=now;self.launched=None;self.phase='prepare';self.contacts=0
    def update(self,field,bots,now):
        sender=next((b for b in bots if b.r_id==self.sender),None)
        receiver=next((b for b in bots if b.r_id==self.receiver),None)
        ball=field.ball.get_pos()
        if sender is None or receiver is None:return 'abort'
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
                self.phase='kick' if ready and lane_margin(field,ball,self.point,1800)>165 else 'prepare'
        if self.launched is not None:
            if any(aux.dist(e.get_pos(),ball)<125 for e in field.active_enemies(True)):return 'intercepted'
            touching=aux.dist(receiver.get_pos(),ball)<135 and moved>250
            self.contacts=self.contacts+1 if touching else 0
            if self.contacts>=2:return 'received'
            if now-self.launched>aux.dist(self.origin,self.point)/1400+2:return 'abort'
        return self.phase
