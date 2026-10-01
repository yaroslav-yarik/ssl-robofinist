"""Flank support and a dynamic goalkeeper arc, millimetres."""
from math import hypot
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.trajectory import project_ball,trace_motion,BOARDS_ENABLED

def keeper_arc(field):
    ball=field.ball.get_pos();own=field.ally_goal.center.x;sign=-field.polarity
    depth=max(0,(ball.x-own)*sign);radius=max(180,min(950,220+hypot(depth,ball.y)*.32))
    threat=project_ball(field,own) if field.ball.get_vel().x*field.polarity>100 else None
    incoming=threat is not None and 0<threat[0]<3 and abs(threat[1])<const.GOAL_DY/2+const.BALL_R
    minimum=140
    if depth<700 and abs(ball.y)<700:
        radius=min(radius,max(80,hypot(depth,ball.y)-130))
        if abs(ball.y)<250:minimum=80
    if incoming:radius=min(radius,600)
    ray=aux.Point(depth,ball.y).unity();offset=max(minimum,radius*ray.x);y=radius*ray.y
    if incoming:
        # Meet the first intersection of the incoming trajectory with the arc.
        for _,point,_ in trace_motion(ball,field.ball.get_vel(),3,boards=BOARDS_ENABLED,deceleration=0):
            dx=(point.x-own)*sign
            if dx>=0 and hypot(dx,point.y)<=radius:
                offset=max(minimum,dx);y=point.y;break
    elif depth<900 and abs(ball.y)>const.FIELD_DY-300:
        # End of the arc may move out to the physical touch-line board.
        offset=max(160,min(550,depth+80));y=(1 if ball.y>0 else -1)*(const.FIELD_DY-const.ROBOT_R-30)
    point=aux.Point(own+sign*offset,max(-1370,min(1370,y)))
    return point,incoming

def flank_support(field,handler,wing_side=None):
    ball=field.ball.get_pos();sign=-field.polarity;enemies=[e for e in field.active_enemies(True) if e.r_id!=field.enemy_gk_id]
    carrier=min(enemies,key=lambda e:aux.dist(e.get_pos(),ball),default=None)
    other=next((e for e in enemies if e is not carrier),None)
    lost=(carrier is not None and aux.dist(carrier.get_pos(),ball)<280
          and aux.dist(handler.get_pos(),ball)>aux.dist(carrier.get_pos(),ball)+80)
    dangerous=(other is not None and other.get_pos().x*sign<-500
               and ball.x*sign<200 and aux.dist(other.get_pos(),ball)>450)
    if other is not None and (lost or dangerous):
        predicted=other.get_pos()+other.get_vel()*.25
        point=predicted+(field.ally_goal.center-predicted).unity()*220
        return aux.Point(max(-1500,min(1500,point.x)),max(-1200,min(1200,point.y))),'marker'
    side=wing_side if wing_side is not None else (1 if ball.y>180 else -1 if ball.y<-180 else (1 if handler.get_pos().y>=0 else -1))
    x=sign*max(-1200,min(1400,ball.x*sign+350))
    return aux.Point(x,-side*900),'flank'

def flank_cover(field,players):
    sign=-field.polarity;ball=field.ball.get_pos()
    x=sign*max(-850,min(1200,ball.x*sign+650))
    ordered=sorted(players,key=lambda b:b.get_pos().y)
    return {b.r_id:aux.Point(x,-850 if i==0 else 850) for i,b in enumerate(ordered)}
