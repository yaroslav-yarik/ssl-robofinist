"""Experimental football timing, triangle support and safe third-player routes."""
from dataclasses import dataclass, replace
from math import sqrt
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.tactics import (ball_arrival as legacy_arrival, receiver_arrival, lane_margin,
                                    ROLL_DECEL, MAX_PASS_LENGTH)
from bridge.strategy.pressure import shot_opportunity
from bridge.strategy.one_touch import FinishPassPlan, finish_geometry
from bridge.strategy.strategy import legal_contact_point
from bridge.strategy.shot_policy import choose_shot


# Isolated SIM estimate: early pass1645→1456mm/s in archived GAME20 trace.
# 1700mm/s at release; actual velocity replaces it after launch.
PASS_SPEED=1700.
def ball_arrival(distance):return legacy_arrival(distance,PASS_SPEED)

def turn_eta(robot, angle):
    delta=aux.wind_down_angle(angle-robot.get_angle())
    omega=robot.get_anglevel();along=omega*(1 if delta>=0 else -1)
    # Conservative initial model, rad/s and rad/s²; includes reverse rotation.
    return max(0,-along)/12+abs(delta)/4+abs(omega)/12


def ready_eta(robot, body, angle):
    return max(receiver_arrival(robot,body),turn_eta(robot,angle))+.12


def incoming_geometry(field,point,origin):
    direction=(point-origin).unity()
    speed=sqrt(max(0,PASS_SPEED**2-2*ROLL_DECEL*aux.dist(origin,point)))
    return finish_geometry(field,point,origin,direction*speed)


def launch_delay(sender,receiver,origin,point,geometry=None):
    flight=ball_arrival(aux.dist(origin,point))
    if flight==float('inf'):return float('inf')
    direction=(point-origin).unity()
    send=ready_eta(sender,origin-direction*120,direction.arg())
    body,angle=(geometry[0],geometry[1].arg()) if geometry else (point,(origin-point).arg())
    ready=ready_eta(receiver,body,angle)
    return max(send,ready-flight+.15)


def enemy_reach(field,point):
    return min((ready_eta(e,point,(point-e.get_pos()).arg()) for e in field.active_enemies(True)),default=10.)


def lane_ok(field,a,b,delay):
    length=aux.dist(a,b);flight=ball_arrival(length)
    if not 350<length<=MAX_PASS_LENGTH or flight==float('inf'):return None
    if lane_margin(field,a,b,length/flight,delay)<165:return None
    return flight


def safety_point(field,ball=None):
    ball=field.ball.get_pos() if ball is None else ball
    goal=field.ally_goal.center
    radius=min((aux.dist(e.get_pos(),goal) for e in field.active_enemies(True)),default=4500)*2/3
    distance=min(max(0,radius-100),max(0,aux.dist(ball,goal)-350))
    return goal+(ball-goal).unity()*distance


def safety_margin(field,cover,release=0,ball=None):
    ball=field.ball.get_pos() if ball is None else ball
    # Enemy time to control the lost ball and shoot at our goal.
    threat=enemy_reach(field,ball)+aux.dist(ball,field.ally_goal.center)/2600
    goal=field.ally_goal.center
    outer=safety_point(field,ball)
    distance=min(aux.dist(cover.get_pos(),goal),aux.dist(outer,goal))
    block=goal+(ball-goal).unity()*distance
    ours=release+receiver_arrival(cover,block)+.12
    return threat-ours


@dataclass
class FootballRoute:
    ids:list
    points:list
    goal:aux.Point
    score:float
    shot_time:float
    safety:float
    mode:str


def select_route(routes):
    direct=[r for r in routes if len(r.ids)==2]
    relay=[r for r in routes if len(r.ids)==3]
    # Goal quality is a tie breaker; an extra contact needs a real time gain.
    best=lambda rs:min(rs,key=lambda r:(r.shot_time,-r.score)) if rs else None
    a,b=best(direct),best(relay)
    if a and b:return b if b.shot_time+.2<=a.shot_time else a
    return a or b


def plan_football(field,handler,_finisher):
    ball=field.ball.get_pos();sign=-field.polarity;bots=field.active_allies(True)
    cells=[];routes=[]
    points=[aux.Point(sign*x,y) for x in (750,1050,1350,1500)
            for y in (-1000,-650,-300,-150,0,150,300,650,1000)]
    for point in points:
        shot=shot_opportunity(field,point)
        valid=shot.clearance>=165 and shot.opening>=.18 and shot.score>=.28
        cells.append((point,shot.score if valid else 0))
        if not valid:continue
        for finisher in bots:
            if finisher.r_id==handler.r_id or not legal_contact_point(field,finisher,point):continue
            spare=next((r for r in bots if r.r_id not in (handler.r_id,finisher.r_id)),None)
            if spare is None:continue
            geometry=incoming_geometry(field,point,ball)
            body=geometry[0] if geometry else point
            if lane_margin(field,finisher.get_pos(),body,1000)<180:continue
            delay=launch_delay(handler,finisher,ball,point,geometry)
            flight=lane_ok(field,ball,point,delay)
            margin=safety_margin(field,spare,ball=point)
            if flight is not None and delay<=2.5 and margin>=.2:
                arrival=delay+flight
                future=shot_opportunity(field,point,arrival)
                # Endpoint collapse is checked in addition to the moving lane.
                ready=enemy_reach(field,point)-ready_eta(finisher,body,geometry[1].arg() if geometry else (ball-point).arg())
                if future.clearance>=165 and ready>=.15:
                    after=.1 if geometry else turn_eta(finisher,(future.target-point).arg())+.25
                    total=arrival+after
                    routes.append(FootballRoute([handler.r_id,finisher.r_id],[ball,point],future.target,
                        future.score*250-total*100,total,margin,'pass-to-shot' if geometry else 'direct'))
            middle_points=[spare.get_pos()]+[aux.Point(sign*x,y) for x in (-300,300,750) for y in (-350,0,350)]
            for middle in middle_points:
                if not legal_contact_point(field,spare,middle):continue
                if aux.dist(middle,field.ally_goal.center)>min((aux.dist(e.get_pos(),field.ally_goal.center) for e in field.active_enemies(True)),default=4500)*2/3:continue
                if lane_margin(field,spare.get_pos(),middle,1000)<180:continue
                delay1=launch_delay(handler,spare,ball,middle)
                first=lane_ok(field,ball,middle,delay1)
                if first is None or delay1>2:continue
                geometry2=incoming_geometry(field,point,middle)
                second_dir=(point-middle).unity()
                # B receives facing A, then turns and stages the next kick.
                turn=abs(aux.wind_down_angle(second_dir.arg()-(ball-middle).arg()))/4+.3
                second_delay=delay1+first+turn
                second=lane_ok(field,middle,point,second_delay)
                if second is None:continue
                final_body=geometry2[0] if geometry2 else point
                final_angle=geometry2[1].arg() if geometry2 else (middle-point).arg()
                arrival=second_delay+second
                if ready_eta(finisher,final_body,final_angle)+.15>arrival:continue
                future=shot_opportunity(field,point,arrival)
                handoff=safety_margin(field,handler,delay1+first,point)
                initial=safety_margin(field,spare,ball=middle)
                if (future.clearance<165 or enemy_reach(field,middle)<delay1+first+.15
                        or enemy_reach(field,point)<ready_eta(finisher,final_body,final_angle)+.15 or min(handoff,initial)<.2):continue
                total=arrival+(.1 if geometry2 else turn_eta(finisher,(future.target-point).arg())+.25)
                routes.append(FootballRoute([handler.r_id,spare.r_id,finisher.r_id],
                    [ball,middle,point],future.target,future.score*250-total*100,total,min(handoff,initial),'third-player'))
    return select_route(routes),cells


def choose_football_shot(field,shooter):
    choice=choose_shot(field,shooter)
    # Unlike the saved attack-map, this variant can combine even in the final
    # third when the entire shooting window is closed (T04/T14).
    if choice.shoot and shot_opportunity(field).clearance<165:
        return replace(choice,shoot=False,follow=False,reason='combine-closed-goal')
    return choice


class TimedFinishPlan(FinishPassPlan):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.flight_time=ball_arrival(aux.dist(self.origin,self.point))
    def update(self,field,bots,now):
        result=super().update(field,bots,now)
        if self.launched is not None or result in ('abort','intercepted','received'):return result
        sender=next((b for b in bots if b.r_id==self.sender),None)
        receiver=next((b for b in bots if b.r_id==self.receiver),None)
        if sender is None or receiver is None:return 'abort'
        geometry=incoming_geometry(field,self.point,self.origin)
        self.one_touch=geometry is not None and legal_contact_point(field,receiver,geometry[0])
        body,angle=(geometry[0],geometry[1].arg()) if self.one_touch else (self.point,(self.origin-self.point).arg())
        ready=(aux.dist(receiver.get_pos(),body)<55 and receiver.get_vel().mag()<180
               and abs(aux.wind_down_angle(receiver.get_angle()-angle))<.15)
        delay=launch_delay(sender,receiver,field.ball.get_pos(),self.point,geometry if self.one_touch else None)
        self.ready_delay=delay
        self.phase='kick' if ready and lane_ok(field,field.ball.get_pos(),self.point,delay) is not None else 'prepare'
        if self.one_touch:self.finish_target=geometry[2]
        return self.phase
