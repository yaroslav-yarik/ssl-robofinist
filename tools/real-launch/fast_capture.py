"""Real-only quick final pickup; no time gate and no keeper changes."""
import math

def pickup_velocity(pose,ball,aim,obstacles=()):
    x,y,heading=pose;dx,dy=ball[0]-x,ball[1]-y
    distance=math.hypot(dx,dy)
    error=(aim-heading+math.pi)%(2*math.pi)-math.pi
    forward=dx*math.cos(heading)+dy*math.sin(heading)
    lateral=-dx*math.sin(heading)+dy*math.cos(heading)
    if not 85<distance<350 or forward<=0 or abs(lateral)>18 or abs(error)>.12:return None
    # No minimum feed speed: taper continuously into the dribbler.
    speed=min(700.,6.*max(0.,distance-80.))
    for ox,oy in obstacles:
        rx,ry=ox-x,oy-y;gap=math.hypot(rx,ry)
        if gap<280 and rx*math.cos(heading)+ry*math.sin(heading)>0:
            speed*=max(0.,min(1.,(gap-190)/90))
    return speed*math.cos(heading),speed*math.sin(heading)


class ContactStop:
    """Apply the contact brake after acceleration smoothing, without a timer."""
    def __init__(self):self.held={}

    def reset(self,rid=None):
        if rid is None:self.held.clear()
        else:self.held.pop(rid,None)

    def apply(self,rid,pose,ball,desired,velocity,enabled=True):
        if not enabled:
            self.reset(rid);return velocity
        x,y,heading=pose;dx,dy=ball[0]-x,ball[1]-y
        distance=math.hypot(dx,dy)
        approach=desired[0]*dx+desired[1]*dy
        if rid in self.held:
            anchor=self.held[rid]
            if approach>=-1e-6 and distance<=185 and math.hypot(ball[0]-anchor[0],ball[1]-anchor[1])<=130:
                return (0.,0.)
            self.reset(rid)
        forward=dx*math.cos(heading)+dy*math.sin(heading)
        lateral=-dx*math.sin(heading)+dy*math.cos(heading)
        if forward>0 and abs(lateral)<=18 and distance<=90 and approach>=-1e-6:
            self.held[rid]=tuple(ball);return (0.,0.)
        # A requested stop must not retain the previous movement command.
        if math.hypot(*desired)<1e-6:return (0.,0.)
        if approach<0 and distance<170:
            return (0.,0.) if velocity[0]*dx+velocity[1]*dy>0 else velocity
        if approach>0 and forward>0 and abs(lateral)<=45 and distance<350:
            limit=min(math.sqrt(2.*2400.*max(0.,distance-90.)),
                      6.*max(0.,distance-80.))
            magnitude=math.hypot(*velocity)
            if magnitude>limit:return tuple(v*limit/magnitude for v in velocity)
        return velocity


def accelerate_actions(actions,ids,gk):
    from bridge.strategy.strategy import GroundKick,legal_contact_point
    from bridge.router.actions.action import Action
    from bridge.auxiliary import aux
    class QuickCapture(Action):
        capture_brake=True
        def __init__(self,inner):self.inner=inner;self.inner.rapid=True
        def behavior(self,domain,values):
            self.inner.process(domain,values)
            robot,field=domain.robot,domain.field
            if self.inner.bypass(domain) is not None:
                self.capture_brake=False;return
            pos=robot.get_pos();ball=field.ball.get_pos()
            obstacles=[(r.get_pos().x,r.get_pos().y) for r in field.active_allies(True)+field.active_enemies(True) if not (r.color==robot.color and r.r_id==robot.r_id)]
            proposal=pickup_velocity((pos.x,pos.y,robot.get_angle()),(ball.x,ball.y),values.angle,obstacles)
            if proposal is not None:
                velocity=aux.Point(*proposal)
                if legal_contact_point(field,robot,pos+velocity*.15):values.vel=velocity
    for rid in ids:
        if rid!=gk and isinstance(actions[rid],GroundKick):actions[rid]=QuickCapture(actions[rid])
    return actions
