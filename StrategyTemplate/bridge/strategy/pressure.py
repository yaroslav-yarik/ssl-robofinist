"""Geometric shot threat; a heuristic score, not a calibrated probability."""
from dataclasses import dataclass
from math import cos,sin,pi
from bridge import const
from bridge.auxiliary import aux

@dataclass(frozen=True)
class ShotThreat:
    score:float
    distance:float
    opening:float
    aim_error:float
    target:aux.Point

def shot_threat(field,enemy):
    ball=field.ball.get_pos();goal=field.ally_goal.center
    distance=aux.dist(ball,goal)
    half=const.GOAL_DY/2-const.BALL_R
    low=aux.Point(goal.x,-half);high=aux.Point(goal.x,half)
    opening=abs(aux.wind_down_angle((high-ball).arg()-(low-ball).arg()))
    wanted=(goal-ball).arg()
    aim_error=pi if enemy is None else abs(aux.wind_down_angle(enemy.get_angle()-wanted))
    proximity=0 if enemy is None else max(0,min(1,(280-aux.dist(enemy.get_pos(),ball))/180))
    facing=max(0,1-aim_error/(pi/2))
    near=max(0,min(1,(3500-distance)/3000))
    aperture=.2+.8*max(0,min(1,opening/.45))
    score=aperture*(.45*near+.35*facing+.2*proximity)
    target=goal
    # If the observed heading intersects the mouth, block that shot line.
    if enemy is not None:
        dx=cos(enemy.get_angle())
        if abs(dx)>.01:
            t=(goal.x-ball.x)/dx
            y=ball.y+sin(enemy.get_angle())*t
            if t>0 and abs(y)<=half:target=aux.Point(goal.x,y)
    velocity=field.ball.get_vel()
    if velocity.mag()>600 and abs(velocity.x)>.01:
        t=(goal.x-ball.x)/velocity.x;y=ball.y+velocity.y*t
        if 0<t<2 and abs(y)<=half:
            score=max(score,.9);target=aux.Point(goal.x,y)
    return ShotThreat(min(1,score),distance,opening,aim_error,target)


@dataclass(frozen=True)
class ShotOpportunity:
    score:float
    distance:float
    opening:float
    clearance:float
    keeper_gap:float
    target:aux.Point
    close_zone:bool


def shot_opportunity(field,ball=None,time_offset=0):
    """Rank a direct goal lane; score is a heuristic, not a measured success rate."""
    from bridge.strategy.tactics import shot_window
    ball=field.ball.get_pos() if ball is None else ball;goal=field.enemy_goal.center
    target,clearance=shot_window(field,ball,time_offset=time_offset)
    distance=aux.dist(ball,goal)
    half=const.GOAL_DY/2-const.BALL_R
    opening=abs(aux.wind_down_angle((aux.Point(goal.x,half)-ball).arg()
                                  -(aux.Point(goal.x,-half)-ball).arg()))
    sign=-field.polarity
    depth=(goal.x-ball.x)*sign
    close_zone=0<=depth<=2*const.FIELD_DX/3
    # Predicted corridor includes the keeper in shot_window. Report its gap
    # separately so a high score can be inspected rather than hiding blockers.
    keeper=next((e for e in field.active_enemies(True) if e.r_id==field.enemy_gk_id),None)
    keeper_gap=10000.
    if keeper is not None:
        lane=target-ball;length=lane.mag()
        velocity=keeper.get_vel()
        if velocity.mag()>1000:velocity=velocity.unity()*1000
        position=keeper.get_pos()+velocity*min(1.5,length/2200)
        t=max(0,min(1,((position-ball).x*lane.x+(position-ball).y*lane.y)/max(1,length**2)))
        keeper_gap=aux.dist(position,ball+lane*t)
    near=max(0,min(1,(4500-distance)/3500))
    aperture=max(0,min(1,opening/.55))
    corridor=max(0,min(1,(clearance-const.ROBOT_R-const.BALL_R)/240))
    score=(.35*near+.65*aperture)*(.1+.9*corridor)
    return ShotOpportunity(score,distance,opening,clearance,keeper_gap,target,close_zone)
