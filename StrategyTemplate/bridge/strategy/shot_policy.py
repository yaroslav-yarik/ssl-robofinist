"""Distance-based shot choice for the experimental attack-map profile only."""
from dataclasses import dataclass
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.pressure import shot_opportunity

@dataclass(frozen=True)
class ShotChoice:
    shoot: bool
    follow: bool
    distance: float
    nearest: bool
    blockers: tuple
    target: aux.Point
    reason: str


def choose_shot(field,shooter):
    ball=field.ball.get_pos();goal=field.enemy_goal.center;sign=-field.polarity
    distance=aux.dist(ball,goal);shot=shot_opportunity(field)
    others=[b for b in field.active_allies(True) if b.r_id!=shooter.r_id]+field.active_enemies(True)
    nearest=all(aux.dist(shooter.get_pos(),goal)<=aux.dist(b.get_pos(),goal) for b in others)
    # The whole aperture, expanded by robot/ball radius, counts as an obstacle.
    # A robot behind the ball or well outside this cone does not block a shot.
    depth=(goal.x-ball.x)*sign;blockers=[]
    if depth>0:
        for b in others:
            pos=b.get_pos();forward=(pos.x-ball.x)*sign
            if not 0<forward<depth+const.ROBOT_R:continue
            fraction=min(1,forward/depth)
            center=ball.y*(1-fraction)
            half=const.GOAL_DY/2*fraction+const.ROBOT_R+const.BALL_R
            if abs(pos.y-center)<=half:blockers.append((b.color.name,b.r_id))
    close=distance<=2*const.FIELD_DX/3
    open_run=nearest and not blockers and depth>0
    shoot=depth>0 and (open_run or close)
    return ShotChoice(shoot,shoot and not close,distance,nearest,tuple(blockers),shot.target,
                      'open-long-shot' if open_run and not close else 'near-goal-shot' if shoot else 'pass-blocked-far')

@dataclass
class ShotRun:
    shooter: int
    origin: aux.Point
    target: aux.Point
    started: float
    follow: bool
    launched: float | None = None
    last_contact: float | None = None

    def observe(self,field,robot,now):
        ball=field.ball.get_pos()
        if aux.dist(robot.get_pos(),ball)<160:self.last_contact=now
        direction=(self.target-self.origin).unity();travel=ball-self.origin;velocity=field.ball.get_vel()
        along=travel.x*direction.x+travel.y*direction.y
        aligned=velocity.x*direction.x+velocity.y*direction.y
        if (self.launched is None and self.last_contact is not None and now-self.last_contact<.6
                and along>100 and velocity.mag()>600 and aligned>velocity.mag()*.8):
            self.launched=now
