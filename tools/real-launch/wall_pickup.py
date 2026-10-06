"""Front-first wall collection, measured inward retreat, then aligned sensor kick."""
import math,time
from bridge.auxiliary import aux
from bridge.router.actions.action import Action
from bridge.strategy.strategy import legal_contact_point


def wall_normal(ball):
    distances=[(2250-ball.x,aux.Point(1,0)),(2250+ball.x,aux.Point(-1,0)),(1500-ball.y,aux.Point(0,1)),(1500+ball.y,aux.Point(0,-1))]
    gap,normal=min(distances,key=lambda item:item[0])
    return normal if gap<180 else None


class WallPickup(Action):
    keep_dribbler=True
    def __init__(self,rid,ball,normal,target):
        self.rid=rid;self.ball=aux.Point(ball.x,ball.y);self.normal=normal;self.target=target
        self.phase='approach';self.started=time.time();self.heading=None;self.pull_origin=None;self.armed=None;self.done=False
        self.seat_origin=None;self.seat_started=None;self.close_grab=False
    @property
    def allow_occlusion(self):return self.phase in ('seat','pull','aim') or self.phase=='grab' and self.close_grab
    @property
    def angular_limit(self):return .6 if self.phase in ('seat','pull','aim') else None
    def behavior(self,domain,values):
        robot,field=domain.robot,domain.field;pos=robot.get_pos();now=time.time()
        values.auto_kick=0;values.kick_forward=False;values.kick_up=False
        if now-self.started>30:self.done=True;values.vel=aux.Point(0,0);values.angle=robot.get_angle();return
        fresh=now-field.ball.last_update()<.3
        if fresh:
            observed=field.ball.get_pos()
            if self.phase in ('seat','pull','aim') and aux.dist(observed,pos)>320:
                self.done=True;values.vel=aux.Point(0,0);values.angle=robot.get_angle();return
            self.ball=aux.Point(observed.x,observed.y)
        if self.phase=='approach':
            staging=self.ball-self.normal*200
            values.angle=self.normal.arg();velocity=(staging-pos)*3
            if velocity.mag()>600:velocity=velocity.unity()*600
            if aux.dist(pos,self.ball)<350 and abs(aux.wind_down_angle(values.angle-robot.get_angle()))>.35:velocity=aux.Point(0,0)
            values.vel=velocity
            if aux.dist(pos,staging)<55:self.phase='grab'
        elif self.phase=='grab':
            delta=self.ball-pos;values.angle=delta.arg()
            error=abs(aux.wind_down_angle(values.angle-robot.get_angle()))
            values.vel=aux.Point(0,0)
            if error<math.radians(4.5):
                self.close_grab=delta.mag()<=220
                front=aux.Point(math.cos(robot.get_angle()),math.sin(robot.get_angle()))
                values.vel=front*min(300.,max(0.,(delta.mag()-85)*5))
                if delta.mag()<=170:
                    self.heading=robot.get_angle();self.seat_origin=aux.Point(pos.x,pos.y)
                    self.seat_started=now;self.phase='seat';values.vel=front*150.
        elif self.phase=='seat':
            front=aux.Point(math.cos(self.heading),math.sin(self.heading))
            values.angle=self.heading;values.vel=front*150.
            delta=pos-self.seat_origin;moved=delta.x*front.x+delta.y*front.y
            if moved>=80 or now-self.seat_started>=1.:
                self.pull_origin=aux.Point(pos.x,pos.y);self.phase='pull';values.vel=aux.Point(0,0)
        elif self.phase=='pull':
            front=aux.Point(math.cos(self.heading),math.sin(self.heading))
            values.angle=self.heading;values.vel=front*(-250.)
            moved=(pos-self.pull_origin).x*(-front.x)+(pos-self.pull_origin).y*(-front.y)
            if moved>=280:self.phase='aim';values.vel=aux.Point(0,0)
        else:
            values.vel=aux.Point(0,0);values.angle=(self.target-pos).arg()
            if abs(aux.wind_down_angle(values.angle-robot.get_angle()))<.12:
                values.auto_kick=1
                if self.armed is None:self.armed=now
                if now-self.armed>=2:self.done=True
        # Never drive a field robot into a board or either protected penalty area.
        future=pos+values.vel*.15
        if abs(future.x)>2160 or abs(future.y)>1410 or not legal_contact_point(field,robot,future):values.vel=aux.Point(0,0)
        for obstacle in field.active_allies(True)+field.active_enemies(True):
            if obstacle.color==robot.color and obstacle.r_id==robot.r_id:continue
            delta=obstacle.get_pos()-pos
            if delta.mag()<210 and values.vel.x*delta.x+values.vel.y*delta.y>0:values.vel=aux.Point(0,0)
