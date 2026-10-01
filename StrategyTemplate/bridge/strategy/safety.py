"""Final command guard, independent of tactical profile."""
from math import isfinite
from time import time
from bridge import const
from bridge.auxiliary import aux


def guard(domain, values, commands_fresh=True):
    field,robot=domain.field,domain.robot
    state=domain.game_state
    stale = time()-field.detection_get_time>.3 or time()-robot.last_update()>.3
    if (stale or not commands_fresh or state in (const.State.HALT,const.State.TIMEOUT)
            or not all(isfinite(v) for v in (values.vel.x,values.vel.y,values.angle))):
        values.vel=aux.Point(0,0)
        values.angle=0
        values.beep=1
        values.auto_kick=0
        values.kick_forward=False
    values.dribbler_speed=0
    values.kick_up=False
    if values.auto_kick in (2,3):
        values.auto_kick=0
    values.kicker_voltage=max(0,min(7 if const.IS_SIMULATOR_USED else 6,values.kicker_voltage))
    permitted = state==const.State.RUN or (state in (const.State.KICKOFF,const.State.FREE_KICK,const.State.PENALTY) and field.active_team==field.ally_color)
    if not permitted:
        values.auto_kick=0
        values.kick_forward=False
    speed=800 if state==const.State.STOP else 1000
    if values.vel.mag()>speed:
        values.vel=values.vel.unity()*speed
    avoid = state in (const.State.STOP,const.State.BALL_PLACEMENT,const.State.PREPARE_KICKOFF) or (state in (const.State.KICKOFF,const.State.FREE_KICK) and not permitted)
    if avoid and not values.beep:
        away=robot.get_pos()-field.ball.get_pos()
        distance=away.mag()
        # Predict one guard horizon, preventing crossing the 500mm edge margin.
        radial=away.unity() if distance>1 else aux.Point(field.polarity,0)
        inward=values.vel.x*radial.x+values.vel.y*radial.y
        minimum=(620-distance)/.1
        if inward<minimum and distance<720:
            values.vel=values.vel+radial*(min(800,minimum)-inward)
        if values.vel.mag()>800:
            values.vel=values.vel.unity()*800
    return values
