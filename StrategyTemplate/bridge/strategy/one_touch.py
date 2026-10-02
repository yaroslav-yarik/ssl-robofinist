"""Optional one-touch reception for the new adaptive strategy only."""
from math import sqrt
from bridge.auxiliary import aux
from bridge.router.actions import Action,Actions
from bridge.strategy.tactics import PassPlan,lane_margin,ROLL_DECEL
from bridge.strategy.pressure import shot_opportunity


def finish_geometry(field,point,origin,velocity=None):
    from bridge.strategy.strategy import legal_contact_point
    opportunity=shot_opportunity(field,point)
    if not (opportunity.close_zone and opportunity.clearance>=165 and opportunity.opening>=.18 and opportunity.score>=.28):return None
    shot=(opportunity.target-point).unity();travel=(point-origin).unity()
    # A pass coming from behind the receiver cannot hit its front kicker.
    if travel.x*shot.x+travel.y*shot.y>.55:return None
    incoming=velocity if velocity is not None else travel*sqrt(max(0,2400**2-2*ROLL_DECEL*aux.dist(origin,point)))
    # grSim retains transverse incoming velocity: face across that component.
    transverse=incoming-shot*(incoming.x*shot.x+incoming.y*shot.y)
    direction=(shot*2600-transverse).unity()
    body=point-direction*85
    return body,direction,opportunity.target


class FinishPassPlan(PassPlan):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs);self.one_touch=False;self.touch_seen=None
    def update(self,field,bots,now):
        receiver=next((b for b in bots if b.r_id==self.receiver),None)
        if self.one_touch and self.launched is not None and receiver is not None:
            ball=field.ball.get_pos()
            if self.touch_seen is None and aux.dist(ball,receiver.get_pos())<135 and aux.dist(ball,self.origin)>250:self.touch_seen=now
            if self.touch_seen is not None and now-self.touch_seen<.5 and self.finish_target is not None:
                wanted=(self.finish_target-self.point).unity();velocity=field.ball.get_vel()
                if (aux.dist(ball,self.point)>150 and velocity.mag()>700
                        and velocity.unity().x*wanted.x+velocity.unity().y*wanted.y>.9):return 'received'
        result=super().update(field,bots,now)
        if (result=='received' and self.one_touch and self.touch_seen is not None
                and now-self.touch_seen<.35 and finish_geometry(field,self.point,self.origin,field.ball.get_vel()) is not None):
            # Let the contact action fire before switching to the ordinary
            # post-reception chase on the second close vision frame.
            return 'flight'
        if result in ('abort','intercepted','received'):return result
        if self.launched is None:
            geometry=finish_geometry(field,self.point,self.origin)
            receiver=next((b for b in bots if b.r_id==self.receiver),None)
            from bridge.strategy.strategy import legal_contact_point
            self.one_touch=geometry is not None and receiver is not None and legal_contact_point(field,receiver,geometry[0])
            if self.one_touch:
                body,direction,self.finish_target=geometry
                ready=(aux.dist(receiver.get_pos(),body)<55 and receiver.get_vel().mag()<180
                       and abs(aux.wind_down_angle(receiver.get_angle()-direction.arg()))<.15)
                self.phase='kick' if ready and lane_margin(field,field.ball.get_pos(),self.point)>165 else 'prepare'
                return self.phase
        return result


class ReceiveShot(Action):
    def __init__(self,plan):self.plan=plan
    def geometry(self,field):
        velocity=field.ball.get_vel() if self.plan.launched is not None else None
        if velocity is not None and velocity.mag()>1:
            remaining=aux.dist(field.ball.get_pos(),self.plan.point)
            velocity=velocity.unity()*sqrt(max(0,velocity.mag()**2-2*ROLL_DECEL*remaining))
        return finish_geometry(field,self.plan.point,self.plan.origin,velocity)
    def use_behavior_of(self,domain,values):
        geometry=self.geometry(domain.field)
        from bridge.strategy.strategy import ReceivePass,legal_contact_point
        if geometry is None or not legal_contact_point(domain.field,domain.robot,geometry[0]):
            return [ReceivePass(self.plan.point,self.plan.origin,lead=self.plan.lead,preparing=self.plan.launched is None)]
        body,direction,_=geometry
        if aux.dist(domain.robot.get_pos(),body)>430:return [Actions.GoToPoint(body,direction.arg())]
        return []
    def behavior(self,domain,values):
        from bridge.strategy.strategy import legal_contact_point
        field,robot=domain.field,domain.robot;geometry=self.geometry(field)
        if geometry is None or not legal_contact_point(field,robot,geometry[0]):return
        body,direction,target=geometry
        values.angle=direction.arg();values.auto_kick=0
        error=body-robot.get_pos()
        if error.mag()>430:return
        velocity=error*7-robot.get_vel()*.3
        if velocity.mag()>800:velocity=velocity.unity()*800
        if not legal_contact_point(field,robot,robot.get_pos()+velocity*.1):velocity=aux.Point(0,0)
        values.vel=velocity
        if self.plan.launched is None:return
        delta=field.ball.get_pos()-robot.get_pos()
        along=delta.x*direction.x+delta.y*direction.y
        lateral=abs(delta.x*direction.y-delta.y*direction.x)
        # Arm only at the receiving point, facing the live open shot lane.
        if (aux.dist(field.ball.get_pos(),self.plan.point)<220 and 45<along<145 and lateral<35
                and abs(aux.wind_down_angle(robot.get_angle()-direction.arg()))<.22):
            values.vel=aux.Point(0,0)
            incoming=field.ball.get_vel();longitudinal=incoming.x*direction.x+incoming.y*direction.y
            transverse=incoming.x*(-direction.y)+incoming.y*direction.x
            measured=max(0,robot.get_vel().x*direction.x+robot.get_vel().y*direction.y)
            room=sqrt(max(0,2900**2-transverse**2))+.2*longitudinal-measured
            voltage=min(7,int(max(0,room)/400))
            if voltage>=1:
                values.auto_kick=1;values.kicker_voltage=voltage
                field.router_image.send_telemetry('ONE_TOUCH',f'{field.ally_color.name}: armed robot={robot.r_id} target=({target.x:.0f},{target.y:.0f})')
