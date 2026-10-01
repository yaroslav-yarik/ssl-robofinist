"""Short-horizon boarded-field prediction (mm, seconds), simulator only."""
import math,os
from bridge import const
from bridge.auxiliary import aux

BOARDS_ENABLED=(const.IS_SIMULATOR_USED and const.DIV==const.Div.C
                and os.environ.get('FIELD_BOARDS','true').lower()=='true')
BOARD_MARGIN=0.
WALL_X=const.FIELD_DX+BOARD_MARGIN-const.BALL_R
WALL_Y=const.FIELD_DY+BOARD_MARGIN-const.BALL_R
RESTITUTION=.35  # Measured rolling speed ratio after wall impact in this grSim.


def trace_motion(position,velocity,horizon,boards=True,deceleration=650):
    x,y=position.x,position.y;vx,vy=velocity.x,velocity.y;t=0
    yield t,aux.Point(x,y),aux.Point(vx,vy)
    while t<horizon:
        dt=min(.01,horizon-t);speed=math.hypot(vx,vy)
        factor=max(0,1-deceleration*dt/max(1,speed))
        nx=x+vx*dt*(1+factor)/2;ny=y+vy*dt*(1+factor)/2
        vx*=factor;vy*=factor
        if boards:
            if abs(ny)>WALL_Y:
                sign=1 if ny>0 else -1;ny=sign*(2*WALL_Y-abs(ny));vy=-sign*abs(vy)*RESTITUTION
            # Goal entry is absorbing for tactical predictions: no imagined
            # bounce through the back net back into active play.
            for sign in (1,-1):
                plane=const.FIELD_DX+const.BALL_R
                if x*sign<=plane<nx*sign:
                    fraction=(plane-x*sign)/((nx-x)*sign)
                    goal_y=y+(ny-y)*fraction
                    if abs(goal_y)<const.GOAL_DY/2-const.BALL_R:
                        yield t+dt*fraction,aux.Point(sign*plane,goal_y),aux.Point(vx,vy)
                        return
            if abs(nx)>WALL_X and abs(ny)>=const.GOAL_DY/2-const.BALL_R:
                sign=1 if nx>0 else -1;nx=sign*(2*WALL_X-abs(nx));vx=-sign*abs(vx)*RESTITUTION
        x,y=nx,ny;t+=dt
        yield t,aux.Point(x,y),aux.Point(vx,vy)
        if math.hypot(vx,vy)<1:return


def predict_ball(field,horizon):
    if not BOARDS_ENABLED:return field.ball.get_pos()+field.ball.get_vel()*horizon
    result=field.ball.get_pos()
    for _,point,_ in trace_motion(result,field.ball.get_vel(),horizon):result=point
    return result


def project_ball(field,target_x,horizon=3):
    """Geometric threat projection, conservatively ignoring rolling loss."""
    before=None
    for t,point,_ in trace_motion(field.ball.get_pos(),field.ball.get_vel(),horizon,boards=BOARDS_ENABLED,deceleration=0):
        if before is not None:
            old_time,old=before
            if (old.x-target_x)*(point.x-target_x)<=0 and abs(point.x-old.x)>1e-6:
                fraction=(target_x-old.x)/(point.x-old.x)
                if 0<=fraction<=1:return old_time+(t-old_time)*fraction,old.y+(point.y-old.y)*fraction
        before=t,point
    return None
