"""Tight contact gate for map passes; does not change ordinary shots/banks."""
from bridge.auxiliary import aux
from bridge.strategy.strategy import GroundKick

class PrecisionPass(GroundKick):
    def __init__(self,target,power=6,allow_kick=True):
        super().__init__(target,power,allow_kick,precise=True,rapid=True)
    def behavior(self,domain,values):
        super().behavior(domain,values)
        if not values.auto_kick:return
        robot=domain.robot;direction=self.direction(domain.field,robot)
        if direction is None:values.auto_kick=0;return
        yaw=abs(aux.wind_down_angle(robot.get_angle()-direction.arg()))
        delta=domain.field.ball.get_pos()-robot.get_pos()
        lateral=abs(delta.x*direction.y-delta.y*direction.x)
        rv=robot.get_vel();bv=domain.field.ball.get_vel()
        transverse=abs(rv.x*direction.y-rv.y*direction.x)
        ball_transverse=abs(bv.x*direction.y-bv.y*direction.x)
        # 0.03rad gives <68mm angular miss over the maximum2250mm pass.
        # Do not add chassis side drift or a still-rolling transverse ball.
        if yaw>.03 or lateral>10 or transverse>70 or ball_transverse>120:
            values.auto_kick=0;values.kick_forward=False
        else:
            values.vel=aux.Point(0,0)
