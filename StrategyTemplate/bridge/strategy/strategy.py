"""Original divC tactics. Positions in mm; separate memory for each color."""
from time import time
from math import pi, sqrt
from bridge import const
from bridge.auxiliary import aux
from bridge.router.actions import Action, Actions
from bridge.strategy.trajectory import BOARDS_ENABLED, BOARD_MARGIN, predict_ball, project_ball
from bridge.strategy.pressure import shot_threat,shot_opportunity
from bridge.strategy.attack_selection import finish_combination
from bridge.strategy.formation import keeper_arc,flank_support,flank_cover
from bridge.strategy.tactics import lane_margin, shot_window, support_point, lead_point, combination_point, PassPlan, ROLL_DECEL, MAX_PASS_LENGTH, defender_point, forward_point


def segment_distance(p, a, b):
    d = b - a
    t = max(0., min(1., ((p.x-a.x)*d.x + (p.y-a.y)*d.y) / max(1., d.mag()**2)))
    return aux.dist(p, a + d*t)


def lane_clear(field, a, b):
    # Conservative static lane test; moving-opponent ETA is a later improvement.
    return all(segment_distance(e.get_pos(), a, b) > 220 for e in field.active_enemies(True))


def legal_contact_point(field, robot, point, board_radius=const.ROBOT_R):
    if BOARDS_ENABLED:
        if abs(point.y)>const.FIELD_DY-board_radius:return False
        # Only the open mouth permits a body to cross the end line.
        half=const.GOAL_DY/2
        for sign in (-1,1):
            x=sign*const.FIELD_DX
            for a,b in ((aux.Point(x,half),aux.Point(x,const.FIELD_DY)),(aux.Point(x,-half),aux.Point(x,-const.FIELD_DY))):
                if segment_distance(point,a,b)<board_radius:return False
    if abs(point.x)>const.FIELD_DX+180 or abs(point.y)>const.FIELD_DY+180:
        return False
    # Model posts/side walls as segments; the open goal mouth is traversable.
    # A rectangle across the whole mouth incorrectly blocks a vertical clear
    # from a ball beside a post, even while the keeper is still inside the field.
    half=const.GOAL_DY/2
    for sign in (-1,1):
        front=sign*const.FIELD_DX;back=sign*(const.FIELD_DX+180)
        walls=[(aux.Point(front,y),aux.Point(back,y)) for y in (-half,half)]
        walls.append((aux.Point(back,-half),aux.Point(back,half)))
        if any(segment_distance(point,a,b)<100 for a,b in walls):return False
    if robot.r_id != field.gk_id:
        if abs(point.x)>const.FIELD_DX-const.GOAL_PEN_DX-120 and abs(point.y)<const.GOAL_PEN_DY/2+120:
            return False
    return True


def kick_direction(field, robot, target, precise=False, bank=False):
    """Select a reachable staging point, rather than silently clipping behind the ball."""
    ball=field.ball.get_pos()
    wanted=(target-ball).unity()
    if wanted.mag()<.1:
        wanted=aux.Point(-field.polarity,0)
    # If the ball already touches the front-side of the body, face the ball
    # and clear it inward rather than rotating away and sweeping it with the rim.
    to_ball=ball-robot.get_pos()
    if not precise and 45<to_ball.mag()<(145 if bank else 130):
        immediate=to_ball.unity()
        landing=ball+immediate*700
        alignment=immediate.x*wanted.x+immediate.y*wanted.y
        if ((bank and alignment>.8) or (alignment>.5 and abs(landing.x)<const.FIELD_DX-40
                and abs(landing.y)<const.FIELD_DY-40
                and legal_contact_point(field,robot,ball-immediate*65))):
            wanted=immediate
    candidates=[]
    samples=512 if robot.r_id==field.gk_id and abs(ball.x)>const.FIELD_DX-200 else 128
    for i in range(samples):
        direction=aux.rotate(wanted,i*2*pi/samples)
        if precise and direction.x*wanted.x+direction.y*wanted.y<.999:
            continue
        stage=ball-direction*175
        contact=ball-direction*(125 if bank else 110)
        if not legal_contact_point(field,robot,stage) or not legal_contact_point(field,robot,contact):
            continue
        landing=ball+direction*700
        # A keeper beside a post may clear along the painted side of the
        # goal; the ball need not finish 40mm inside the end line.
        end_margin=5 if robot.r_id==field.gk_id else 40
        inside=abs(landing.x)<=const.FIELD_DX-end_margin and abs(landing.y)<=const.FIELD_DY-40
        goal_shot=abs(target.x)>=const.FIELD_DX and abs(target.y)<const.GOAL_DY/2-50
        if bank and BOARDS_ENABLED:
            # Bank shots are intentional: validate the reflected path rather
            # than rejecting its unreflected endpoint outside the pitch.
            from bridge.strategy.trajectory import trace_motion
            path=list(trace_motion(ball,direction*2400,.65))
            # A wall within 200mm must be hit before a possible goal entry.
            hit_y=direction.y*ball.y>0 and abs(ball.y)>const.FIELD_DY-200
            hit_x=direction.x*ball.x>0 and abs(ball.x)>const.FIELD_DX-200 and abs(ball.y)>const.GOAL_DY/2+100
            inside=(hit_x or hit_y) and path and abs(path[-1][1].x)<const.FIELD_DX and abs(path[-1][1].y)<const.FIELD_DY
        if not inside and not goal_shot:
            continue
        score=direction.x*wanted.x+direction.y*wanted.y
        candidates.append((score,direction))
    return max(candidates,key=lambda v:v[0])[1] if candidates else None


def wall_clear_target(field,aggressive=False):
    """Clear a slow ball off a nearby board, including double-bank corners."""
    ball=field.ball.get_pos()
    if not BOARDS_ENABLED:return None
    velocity=field.ball.get_vel()
    limit=1000 if aggressive else 500
    if velocity.mag()>limit:return None
    if aggressive:
        # A ball already escaping inward can be intercepted normally. A ball
        # rolling along a board still needs a reachable, decisive bank contact.
        inward_y=-velocity.y*(1 if ball.y>=0 else -1)
        inward_x=-velocity.x*(1 if ball.x>=0 else -1)
        if abs(ball.y)>const.FIELD_DY-180 and inward_y>300:return None
        if abs(ball.x)>const.FIELD_DX-180 and inward_x>300:return None
    side=abs(ball.y)>const.FIELD_DY-180
    end=abs(ball.x)>const.FIELD_DX-180 and abs(ball.y)>const.GOAL_DY/2+150
    if not side and not end:return None
    sx=1 if ball.x>=0 else -1;sy=1 if ball.y>=0 else -1
    gap_x=const.FIELD_DX-abs(ball.x);gap_y=const.FIELD_DY-abs(ball.y)
    if side and end and gap_x<110 and gap_y<110:
        direction=aux.Point(sx,sy).unity()
    elif side and (not end or gap_y<=gap_x):
        tangent=max(0,min(.55,(gap_x-const.ROBOT_R)/175-.01))
        direction=aux.Point(-sx*tangent,sy*sqrt(1-tangent*tangent))
    else:
        tangent=max(0,min(.55,(gap_y-const.ROBOT_R)/175-.01))
        direction=aux.Point(sx*sqrt(1-tangent*tangent),-sy*tangent)
    return ball+direction*700


class GroundKick(Action):
    """Reachable staging, stable near-ball approach, then an aligned ground kick."""
    def __init__(self,target,power=7,allow_kick=True,precise=False,orbit=False,bank=False,rapid=False):
        self.target=target
        self.power=power
        self.allow_kick=allow_kick
        self.precise=precise
        self.orbit=orbit
        self.bank=bank
        self.rapid=rapid

    def direction(self,field,robot):
        direction=kick_direction(field,robot,self.target,self.precise or self.orbit,self.bank)
        if direction is None and self.orbit and not self.precise:
            direction=kick_direction(field,robot,self.target,False,self.bank)
        return direction

    def bypass(self,domain):
        remembered=getattr(domain.robot,'post_bypass',None)
        if remembered is None:return None
        target,origin=remembered
        if aux.dist(origin,domain.field.ball.get_pos())>200 or aux.dist(target,domain.robot.get_pos())<80:
            domain.robot.post_bypass=None
            domain.robot.kick_orbit_sign=1 if origin.y>0 else -1
            return None
        return target

    def use_behavior_of(self,domain,values):
        bypass=self.bypass(domain)
        if bypass is not None:return [Actions.GoToPoint(bypass,domain.robot.get_angle())]
        # Use the existing obstacle router for travel; near the ball do not run its
        # tangent planner against a target inside the ball's inflated obstacle.
        ball=domain.field.ball.get_pos()
        pos=domain.robot.get_pos()
        if (abs(pos.x)>const.FIELD_DX and abs(pos.y)<const.GOAL_DY/2+100
                and not legal_contact_point(domain.field,domain.robot,pos)):
            return []
        direction=self.direction(domain.field,domain.robot)
        if direction is not None and aux.dist(domain.robot.get_pos(),ball)>430:
            return [Actions.GoToPoint(ball-direction*175,direction.arg())]
        return []

    def behavior(self,domain,values):
        robot,field=domain.robot,domain.field
        if self.bypass(domain) is not None:return
        ball=field.ball.get_pos()
        pos=robot.get_pos()
        if (abs(pos.x)>const.FIELD_DX and abs(pos.y)<const.GOAL_DY/2+100
                and not legal_contact_point(field,robot,pos)):
            # Leave the goal mouth forward before routing around its posts.
            values.vel=aux.Point(-350 if pos.x>0 else 350,0)
            values.angle=robot.get_angle()
            return
        direction=self.direction(field,robot)
        if direction is None:
            Actions.Stop().behavior(domain,values)
            return
        values.angle=direction.arg()
        delta=robot.get_pos()-ball
        if self.orbit and delta.mag()<85:
            values.vel=aux.Point(0,0);values.angle=robot.get_angle()
            return
        if delta.mag()>430:
            return
        normal=aux.Point(-direction.y,direction.x)
        along=delta.x*direction.x+delta.y*direction.y
        lateral=delta.x*normal.x+delta.y*normal.y
        yaw=abs(aux.wind_down_angle(robot.get_angle()-direction.arg()))
        # Continuous contact corridor, wide enough to tolerate noisy detections.
        if along < -45 and abs(lateral)<60:
            # Align sideways while holding the current distance. Switching
            # between 175mm staging and 65mm contact makes a noisy lateral
            # threshold alternate forward/backward commands indefinitely.
            distance=65 if abs(lateral)<18 else max(95,-along)
            goal=ball-direction*distance
            robot.kick_orbit_sign=None
        elif along < -80:
            goal=ball-direction*175
            robot.kick_orbit_sign=None
        else:
            # A robot on the wrong side must go around, not through, the ball.
            sign=getattr(robot,"kick_orbit_sign",None)
            if sign is None:
                preferred=1 if lateral>=0 else -1
                signs=[preferred,-preferred]
                sign=next((v for v in signs if legal_contact_point(field,robot,ball-direction*110+normal*(v*185))),preferred)
                robot.kick_orbit_sign=sign
            goal=ball-direction*110+normal*(sign*185)
        goal=aux.Point(max(-const.FIELD_DX-180,min(const.FIELD_DX+180,goal.x)),max(-const.FIELD_DY-180,min(const.FIELD_DY+180,goal.y)))
        velocity=(goal-robot.get_pos())*6-robot.get_vel()*.25
        if velocity.mag()>1000:
            velocity=velocity.unity()*1000
        contact_corridor=along < -45 and abs(lateral)<60
        orbiting=self.orbit and 85<=delta.mag()<300 and (not contact_corridor or yaw>.25)
        if orbiting:
            radial=delta.unity();tangent=aux.Point(-radial.y,radial.x)
            turn=aux.wind_down_angle((-direction).arg()-delta.arg())
            radius=(110 if delta.mag()<145 else 125) if self.rapid else (125 if delta.mag()<145 else 145)
            velocity=radial*((radius-delta.mag())*6)+tangent*max(-750,min(750,turn*900))
            values.angle=(-delta).arg()
            if delta.mag()<(100 if self.rapid else 112):
                velocity=radial*max(0,((110 if self.rapid else 125)-delta.mag())*6)
                values.angle=robot.get_angle()
        if not orbiting and not contact_corridor and 1<delta.mag()<230:
            radial=delta/delta.mag()
            inward=velocity.x*radial.x+velocity.y*radial.y
            minimum=max(0,((110 if self.rapid else 185)-delta.mag())*3)
            if self.bank and self.rapid:
                # A bank approach from the side must converge to staging,
                # not discard every inward component inside a 230mm ring.
                minimum=(110-delta.mag())*6
            if inward<minimum:
                velocity=velocity+radial*(minimum-inward)
        retreating=delta.mag()<125 and (yaw>.25 or
                    (abs(lateral)>18 and (not contact_corridor or delta.mag()<95)))
        if retreating and delta.mag()<85:
            # An overlapping simulator replacement can trap the ball inside
            # the chassis. Hold safely; the demo stall watchdog resets it.
            values.vel=aux.Point(0,0)
            values.angle=robot.get_angle()
            return
        if retreating and not orbiting:
            # Rotating a chassis while the ball touches its side sweeps the ball
            # away. Make space first, keeping the current body orientation.
            velocity=delta.unity()*350
            values.angle=robot.get_angle()
        elif not orbiting and yaw>.4 and delta.mag()<190:
            velocity=velocity*.45
        # Bound approaching speed near other bodies; never solve a jam by ramming.
        for obstacle in field.active_allies(True)+field.active_enemies(True):
            if obstacle.color==robot.color and obstacle.r_id==robot.r_id:
                continue
            away=robot.get_pos()-obstacle.get_pos()
            distance=away.mag()
            if 1<distance<250:
                radial=away/distance
                closing=velocity.x*radial.x+velocity.y*radial.y
                minimum=-max(0,distance-(180 if self.rapid and obstacle.color!=robot.color else 190))/(.08 if self.rapid else .15)
                if closing<minimum:
                    velocity=velocity+radial*(minimum-closing)
        # Brake before checking the predicted board contact. Otherwise a
        # full-speed prediction crosses the wall and becomes Stop 125mm out,
        # beyond the simulator's kicker reach.
        if contact_corridor and delta.mag()<(100 if self.rapid else 145) and velocity.mag()>80:
            velocity=velocity.unity()*80
        # Project inward at the pitch limits instead of allowing target clipping
        # to leave an outward feed-forward velocity.
        if self.bank or (self.rapid and (abs(ball.y)>const.FIELD_DY-250 or abs(ball.x)>const.FIELD_DX-250)):
            # grSim's physical body radius is 90mm. Use that radius
            # at board contact; retain the usual 100mm staging allowance.
            # Clip the velocity, not the entire command, so a wall-limited
            # component cannot cancel travel along the wall.
            margin=90
            future=robot.get_pos()+velocity*.15
            velocity.x=(max(-const.FIELD_DX+margin,min(const.FIELD_DX-margin,future.x))-robot.get_pos().x)/.15
            velocity.y=(max(-const.FIELD_DY+margin,min(const.FIELD_DY-margin,future.y))-robot.get_pos().y)/.15
        future=robot.get_pos()+velocity*.15
        if abs(future.x)>const.FIELD_DX+180:
            velocity.x=(max(-const.FIELD_DX-180,min(const.FIELD_DX+180,future.x))-robot.get_pos().x)/.15
        if abs(future.y)>const.FIELD_DY+180:
            velocity.y=(max(-const.FIELD_DY-180,min(const.FIELD_DY+180,future.y))-robot.get_pos().y)/.15
        if robot.r_id!=field.gk_id and not legal_contact_point(field,robot,robot.get_pos()+velocity*.15,board_radius=90 if self.bank or self.rapid and (abs(ball.y)>const.FIELD_DY-250 or abs(ball.x)>const.FIELD_DX-250) else const.ROBOT_R):
            velocity=aux.Point(0,0)
        if not legal_contact_point(field,robot,robot.get_pos()+velocity*.15,board_radius=90 if self.bank or self.rapid and (abs(ball.y)>const.FIELD_DY-250 or abs(ball.x)>const.FIELD_DX-250) else const.ROBOT_R):
            # Approach the post via a point in front of the goal, then around.
            bypass_y=goal.y
            if robot.r_id==field.gk_id and abs(ball.y)>const.GOAL_DY/2+100:
                bypass_y=(1 if ball.y>0 else -1)*min(const.FIELD_DY-200,abs(ball.y)+220)
                robot.post_bypass=(aux.Point((const.FIELD_DX-220)*(1 if ball.x>0 else -1),bypass_y),ball)
            bypass=aux.Point((const.FIELD_DX-180)*(1 if ball.x>0 else -1),bypass_y)
            velocity=(bypass-robot.get_pos())*3
            if velocity.mag()>650:
                velocity=velocity.unity()*650
        # Brake only at contact distance; keep the 200mm approach fast.
        if contact_corridor and delta.mag()<(100 if self.rapid else 145) and velocity.mag()>80:
            velocity=velocity.unity()*80
        values.vel=velocity
        if (self.allow_kick and delta.mag()<145 and along < -45 and abs(lateral)<18 and yaw<.12):
            # grSim adds chassis motion to the launch. Budget that contribution
            # below the ball-speed limit; fire only after braking at contact.
            if delta.mag()<145:
                # Continue the last centimeters at low speed: stopping at
                # 115mm may leave the ball outside grSim's physical kick zone.
                values.vel=velocity.unity()*min(250 if self.rapid and delta.mag()>100 else 80,velocity.mag())
                if delta.mag()<95:values.vel=aux.Point(0,0)
                measured=max(0,robot.get_vel().x*direction.x+robot.get_vel().y*direction.y)
                if measured<=(450 if self.rapid else 100):
                    incoming=field.ball.get_vel()
                    longitudinal=incoming.x*direction.x+incoming.y*direction.y
                    transverse=incoming.x*(-direction.y)+incoming.y*direction.x
                    # grSim retains transverse ball motion and damps normal
                    # incoming motion by0.2; account for both before kicking.
                    room=sqrt(max(0,2900**2-transverse**2))+.2*longitudinal-measured
                    voltage=min(self.power,int(max(0,room)/400))
                    if voltage>=1:
                        values.auto_kick=1
                        values.kicker_voltage=voltage


class KeeperTrack(Action):
    """React to a new interception point immediately, without waypoint routing."""
    def __init__(self,target,avoid_ball=False):self.target_pos=target;self.avoid_ball=avoid_ball
    def behavior(self,domain,values):
        robot=domain.robot;target=self.target_pos;ball=domain.field.ball.get_pos()
        if self.avoid_ball and domain.field.ball.get_vel().mag()<500:
            if segment_distance(ball,robot.get_pos(),target)<min(145,max(110,aux.dist(ball,target)-15)) and aux.dist(robot.get_pos(),ball)>120:
                normal=aux.rotate((target-ball).unity(),pi/2)
                candidates=[ball+normal*side*240+(target-ball).unity()*180 for side in (-1,1)]
                candidates=[p for p in candidates if legal_contact_point(domain.field,robot,p) and (p.x-domain.field.ally_goal.center.x)*(-domain.field.polarity)>=80]
                if candidates:
                    target=max(candidates,key=lambda p:min((segment_distance(e.get_pos(),robot.get_pos(),p) for e in domain.field.active_enemies(True)),default=10000)-aux.dist(robot.get_pos(),p)*.1)
        error=target-robot.get_pos()
        velocity=error*10-robot.get_vel()*.25
        if velocity.mag()>1000:velocity=velocity.unity()*1000
        values.vel=velocity;values.angle=(domain.field.ball.get_pos()-robot.get_pos()).arg()


class BlockShot(Action):
    """Occupy the ball-to-own-goal line when the opponent wins the contact."""
    def __init__(self,target):self.target_pos=target
    def behavior(self,domain,values):
        field,robot=domain.field,domain.robot
        velocity=(self.target_pos-robot.get_pos())*6-robot.get_vel()*.25
        if velocity.mag()>1000:velocity=velocity.unity()*1000
        obstacles=[(field.ball.get_pos(),115)]+[(b.get_pos(),195) for b in field.active_enemies(True)]
        for position,radius in obstacles:
            away=robot.get_pos()-position;distance=away.mag()
            if 1<distance<radius+150:
                radial=away.unity();closing=velocity.x*radial.x+velocity.y*radial.y
                minimum=-max(0,distance-radius)/.15
                if closing<minimum:velocity+=radial*(minimum-closing)
        if not legal_contact_point(field,robot,robot.get_pos()+velocity*.1):velocity=aux.Point(0,0)
        values.vel=velocity;values.angle=(field.ball.get_pos()-robot.get_pos()).arg()


class ReceivePass(Action):
    """Meet the rolling ball with the front plate, without auto-kicking it."""
    def __init__(self,landing,origin,lead=False,preparing=False):
        self.landing=landing;self.origin=origin;self.lead=lead;self.preparing=preparing
    def target(self,field):
        ball=field.ball.get_pos();direction=(self.landing-self.origin).unity()
        speed=field.ball.get_vel()
        # grSim ground passes slow sharply. Meet their observed stopping point
        # instead of waiting beyond it at the original opening position.
        intercept=predict_ball(field,min(.4,speed.mag()/5000))
        if self.lead:
            # Run to the locked rendezvous, shortening it only if measured ball
            # energy cannot reach there. Do not chase a constantly moving aim.
            remaining=max(0,(self.landing-ball).x*direction.x+(self.landing-ball).y*direction.y)
            roll=speed.mag()**2/(2*ROLL_DECEL)
            intercept=self.landing if self.preparing or roll>=remaining else predict_ball(field,min(2,speed.mag()/ROLL_DECEL))
        if speed.mag()<100 and not self.preparing:intercept=ball
        return intercept+direction*95,(-direction).arg()
    def use_behavior_of(self,domain,values):
        target,angle=self.target(domain.field)
        if not self.lead and aux.dist(domain.robot.get_pos(),target)>430:return [Actions.GoToPoint(target,angle)]
        return []
    def behavior(self,domain,values):
        target,angle=self.target(domain.field)
        values.angle=angle;values.auto_kick=0;values.kick_forward=False
        error=target-domain.robot.get_pos()
        if not self.lead and error.mag()>430:return
        velocity=error*5-domain.robot.get_vel()*.3
        limit=1000 if self.lead else 800
        if velocity.mag()>limit:velocity=velocity.unity()*limit
        if not legal_contact_point(domain.field,domain.robot,domain.robot.get_pos()+velocity*.1):
            velocity=aux.Point(0,0)
        values.vel=velocity


class NoTouch(Action):
    """A former restart kicker retreats instead of intercepting the returning ball."""
    def __init__(self, movement):
        self.movement=movement

    def use_behavior_of(self, domain, values):
        return [self.movement]

    def behavior(self, domain, values):
        values.auto_kick=0
        values.kick_forward=False
        away=domain.robot.get_pos()-domain.field.ball.get_pos()
        if away.mag()<220 and not values.beep:
            radial=away.unity() if away.mag()>1 else aux.Point(domain.field.polarity,0)
            inward=values.vel.x*radial.x+values.vel.y*radial.y
            minimum=max(0,(180-away.mag())*5)
            if inward<minimum:
                values.vel=values.vel+radial*(minimum-inward)


class Strategy:
    def __init__(self, profile="adaptive",free_keeper=False):
        if profile not in ("adaptive", "baseline"):
            raise ValueError(profile)
        self.profile = profile
        self.free_keeper=free_keeper
        self.attacker = None
        self.phase = "halt"
        self.last_state = None
        self.restart_kicker = None
        self.restart_ball = None
        self.restart_released = False
        self.decision = "idle"
        self.polarity = None
        self.aims = {}
        self.pass_plan = None
        self.pass_cooldown = 0
        self.pass_events = {"attempts":0,"received":0,"intercepted":0,"aborted":0,"shots":0}
        self.finish_receiver=None;self.finish_until=0;self.finish_origin=None;self.finish_aim=None
        self.previous_ball = None
        self.keeper_claim = False
        self.roles = {}
        self.flank_side=None
        self.shot_threat=None
        self.shot_opportunity=None

    def kick(self,target,power=7,allow_kick=True,precise=False,rapid=False):
        return GroundKick(target,power,allow_kick,precise,orbit=self.profile=="adaptive",rapid=rapid)

    def close_goal_shot(self,field,best,support,actions,now):
        opportunity=self.shot_opportunity
        if self.pass_plan:self.pass_events['aborted']+=1
        self.pass_plan=None;self.pass_cooldown=now+.7
        self.phase='close-goal-shot';self.decision='shoot'
        self.aims.pop(best.r_id,None)
        target=opportunity.target
        if self.finish_receiver==best.r_id:self.finish_aim=target
        actions[best.r_id]=self.kick(target,precise=True,rapid=True)
        for b in support:actions[b.r_id]=self.cover(field,best,b)
        field.strategy_image.send_telemetry('TACTICS',f'{field.ally_color.name}: close-goal-shot score={opportunity.score:.2f} distance={opportunity.distance:.0f} opening={opportunity.opening:.2f} clearance={opportunity.clearance:.0f} keeper_gap={opportunity.keeper_gap:.0f} target=({target.x:.0f},{target.y:.0f}) roles={self.roles}')
        return actions

    def cover(self,field,handler,partner):
        ball=field.ball.get_pos()
        if ball.y>250:self.flank_side=1
        elif ball.y<-250:self.flank_side=-1
        elif self.flank_side is None:self.flank_side=1 if handler.get_pos().y>=0 else -1
        point,role=flank_support(field,handler,self.flank_side)
        self.roles[partner.r_id]=role
        return self.go(field,point)

    def go(self, field, target):
        target = aux.Point(max(-2120, min(2120, target.x)), max(-1370, min(1370, target.y)))
        return Actions.GoToPoint(target, (field.ball.get_pos()-target).arg())

    def process(self, field):
        actions = [Actions.Stop() for _ in range(const.TEAM_ROBOTS_MAX_COUNT)]
        state, ball = field.game_state, field.ball.get_pos()
        bots = field.active_allies(True)
        now=time()
        if self.previous_ball is not None and aux.dist(ball,self.previous_ball)>700:
            self.pass_plan=None;self.aims={};self.attacker=None;self.finish_receiver=None;self.flank_side=None
        self.previous_ball=ball
        if state!=const.State.RUN:
            self.pass_plan=None;self.finish_receiver=None
        if self.polarity != field.polarity:
            self.polarity=field.polarity
            self.restart_kicker=None
            self.last_state=None
            self.attacker=None
        allowed=field.referee_meta.get("blue_allowed" if field.ally_color==const.Color.BLUE else "yellow_allowed",3)
        bots=sorted(bots,key=lambda b:(b.r_id!=field.gk_id,b.r_id))[:max(0,min(3,int(allowed)))]
        if state in (const.State.HALT, const.State.TIMEOUT, const.State.BALL_PLACEMENT):
            self.phase = "halt"
            self.restart_kicker = None
            self.last_state = state
            return actions
        if time()-field.ball.last_update() > .3:
            self.finish_receiver=None
            self.phase = "lost-ball"
            return actions
        # Penalty preparation and execution are separate from ordinary RUN tactics.
        if state in (const.State.PREPARE_PENALTY,const.State.PENALTY):
            self.phase="penalty"
            attacking=field.active_team==field.ally_color
            kicker=min((b for b in bots if b.r_id!=field.gk_id),key=lambda b:aux.dist(b.get_pos(),ball),default=None) if attacking else None
            sign=-field.polarity if attacking else field.polarity
            if state != self.last_state and kicker:
                self.restart_kicker=kicker.r_id
                self.restart_ball=ball
                self.restart_released=False
            if self.restart_ball and aux.dist(ball,self.restart_ball)>50:
                self.restart_released=True
            for i,b in enumerate(bots):
                if b is kicker:
                    target=ball-aux.Point(sign*220,0)
                    actions[b.r_id]=self.go(field,target) if state==const.State.PREPARE_PENALTY else (Actions.Stop() if self.restart_released else GroundKick(field.enemy_goal.center))
                elif not attacking and b.r_id==field.gk_id:
                    actions[b.r_id]=self.go(field,aux.Point(field.ally_goal.center.x-field.polarity*90,0))
                else:
                    actions[b.r_id]=self.go(field,aux.Point(ball.x-sign*1120,(-1 if i%2 else 1)*1000))
            self.last_state=state
            return actions
        own = field.ally_goal.center.x
        attack_sign = -field.polarity
        keeper = next((b for b in bots if b.r_id == field.gk_id), None)
        players = bots if self.free_keeper and state==const.State.RUN else [b for b in bots if b.r_id != field.gk_id]
        self.keeper_claim=False
        self.roles={b.r_id:("keeper" if b.r_id==field.gk_id else "defender") for b in bots}
        if keeper and not (self.free_keeper and state==const.State.RUN):
            y = max(-280, min(280, ball.y*.3))
            # Project a fast incoming shot onto the keeper's x line.
            vx = field.ball.get_vel().x
            depth=max(0,(ball.x-own)*attack_sign)
            offset=320+min(280,depth*.15) if self.profile=="adaptive" else 160
            gx = own+attack_sign*offset
            incoming=False
            if self.profile=="adaptive":
                point,incoming=keeper_arc(field)
                actions[keeper.r_id]=KeeperTrack(point,avoid_ball=not incoming)
            else:
                if vx*field.polarity>100:
                    t=(gx-ball.x)/vx
                    if 0<t<2:y=max(-280,min(280,ball.y+field.ball.get_vel().y*t))
                actions[keeper.r_id]=self.go(field,aux.Point(gx,y))
            reach=850 if self.profile=="adaptive" else 540
            width=1370 if self.profile=="adaptive" else 700
            self.keeper_claim=(state==const.State.RUN and abs(ball.x-own)<reach and abs(ball.y)<width
                               and not incoming
                               and (field.ball.get_vel().x*attack_sign<400 or aux.dist(keeper.get_pos(),ball)<220))
            if self.keeper_claim and self.profile=='adaptive':
                nearest_enemy=min((aux.dist(e.get_pos(),ball) for e in field.active_enemies(True)),default=10000)
                self.keeper_claim=nearest_enemy>max(350,aux.dist(keeper.get_pos(),ball)+80)
            if self.keeper_claim:
                bank_target=wall_clear_target(field,aggressive=self.profile=="adaptive")
                actions[keeper.r_id] = GroundKick(bank_target,bank=True,rapid=self.profile=="adaptive") if bank_target is not None else self.kick(aux.Point(attack_sign*600, 900 if ball.y>=0 else -900))
        if not players:
            return actions
        if state != self.last_state:
            if state in (const.State.STOP, const.State.PREPARE_KICKOFF, const.State.PREPARE_PENALTY):
                self.restart_kicker = None
                self.restart_released = False
            if state in (const.State.KICKOFF, const.State.FREE_KICK, const.State.PENALTY):
                if field.active_team == field.ally_color:
                    self.restart_kicker = min(players, key=lambda b: aux.dist(b.get_pos(),ball)).r_id
                    self.restart_ball = ball
                    self.restart_released = False
            self.last_state = state
        if self.restart_kicker is not None:
            if self.restart_ball and aux.dist(ball,self.restart_ball)>50:
                self.restart_released = True
            if self.restart_released and any(b.r_id != self.restart_kicker and aux.dist(b.get_pos(),ball)<145 for b in bots+field.active_enemies(True)):
                self.restart_kicker = None
        can_play = state == const.State.RUN or (state in (const.State.KICKOFF,const.State.FREE_KICK,const.State.PENALTY) and field.active_team == field.ally_color)
        if not can_play:
            self.phase = "restart-wait"
            for i,b in enumerate(players):
                actions[b.r_id] = self.go(field, aux.Point(-attack_sign*700, (-1 if i%2 else 1)*850))
            return actions
        # No field player touches either penalty area, including ball radius at edge.
        if (abs(ball.x)>1720 and abs(ball.y)<700) or self.keeper_claim:
            self.phase = "penalty-cover"
            if self.free_keeper and keeper is not None and ball.x*attack_sign<0 and not self.keeper_claim:
                target=wall_clear_target(field,aggressive=True)
                actions[keeper.r_id]=GroundKick(target,bank=True,rapid=True) if target is not None else self.kick(aux.Point(attack_sign*600,900 if ball.y>=0 else -900),rapid=True)
                players=[b for b in players if b.r_id!=keeper.r_id]
                self.keeper_claim=True
                self.roles[keeper.r_id]='free-keeper'
            if self.profile=="adaptive":
                positions=flank_cover(field,players)
                for b in players:
                    self.roles[b.r_id]='flank'
                    actions[b.r_id]=self.go(field,positions[b.r_id])
                field.strategy_image.send_telemetry("TACTICS",f"{field.ally_color.name}: {self.phase} roles={self.roles}")
            else:
                for i,b in enumerate(players):
                    actions[b.r_id]=self.go(field,aux.Point(field.polarity*1100 if ball.x*field.polarity>0 else attack_sign*1450,(-1 if i%2 else 1)*850))
            return actions
        eligible = [b for b in players if not (self.restart_released and b.r_id==self.restart_kicker)]
        if not eligible:
            return actions
        predict = predict_ball(field,.18)
        cost = lambda b: aux.dist(b.get_pos(),predict)/1000 + abs(aux.wind_down_angle((predict-b.get_pos()).arg()-b.get_angle()))*.12
        best = min(eligible, key=cost if self.profile=="adaptive" else lambda b: aux.dist(b.get_pos(),ball))
        current = next((b for b in eligible if b.r_id==self.attacker),None)
        if self.profile=="adaptive" and current and cost(current)<cost(best)+.3:
            best=current
        if self.restart_kicker is not None and not self.restart_released:
            best=next((b for b in eligible if b.r_id==self.restart_kicker),best)
        if self.profile=='adaptive' and self.finish_receiver is not None:
            finisher=next((b for b in eligible if b.r_id==self.finish_receiver),None)
            if now>self.finish_until or finisher is None:
                self.finish_receiver=None
            elif self.finish_aim is not None and aux.dist(ball,self.finish_origin)>220:
                velocity=field.ball.get_vel();direction=(self.finish_aim-self.finish_origin).unity()
                if velocity.mag()>500 and velocity.unity().x*direction.x+velocity.unity().y*direction.y>.92:
                    self.pass_events['shots']+=1
                self.finish_receiver=None
            elif aux.dist(finisher.get_pos(),ball)<450:
                best=finisher
        if self.free_keeper and keeper is not None and not (self.pass_plan and self.pass_plan.launched is not None):
            best=keeper
        self.attacker = best.r_id
        deep_defence=False  # Ball handler remains attacker; partner covers a wing or opponent.
        self.roles[best.r_id]="defender" if deep_defence else "attacker"
        support = [b for b in players if b.r_id != best.r_id]
        if deep_defence:
            for b in support:self.roles[b.r_id]="attacker"
        self.phase = "attack" if ball.x*attack_sign > -500 else "defend"
        target = field.enemy_goal.center
        self.decision = "shoot"
        bank_target=wall_clear_target(field,aggressive=self.profile=="adaptive") if state==const.State.RUN else None
        if bank_target is not None and kick_direction(field,best,bank_target,bank=True) is not None:
            if self.pass_plan:self.pass_events['aborted']+=1
            self.pass_plan=None;self.finish_receiver=None;self.pass_cooldown=now+.7
            self.phase='wall-clear';self.decision='bank';self.aims.pop(best.r_id,None)
            # Both profiles share this recovery; keep orbit disabled next to
            # boards so it cannot demand a circle outside the playable area.
            actions[best.r_id]=GroundKick(bank_target,bank=True,rapid=self.profile=="adaptive")
            for b in support:
                actions[b.r_id]=self.cover(field,best,b) if self.profile=='adaptive' else self.go(field,aux.Point(-attack_sign*500,-800 if ball.y>=0 else 800))
            field.strategy_image.send_telemetry('TACTICS',f'{field.ally_color.name}: wall-clear bank roles={self.roles}')
            return actions
        if self.profile=="adaptive" and state==const.State.RUN:
            nearest=min(field.active_enemies(True),key=lambda e:aux.dist(e.get_pos(),ball),default=None)
            enemy_distance=aux.dist(nearest.get_pos(),ball) if nearest is not None else 10000
            own_distance=aux.dist(best.get_pos(),ball)
            contested=enemy_distance<280 and own_distance<450
            self.shot_threat=shot_threat(field,nearest)
            if contested and self.shot_threat.score>=.60:
                if self.pass_plan:self.pass_events['aborted']+=1
                self.pass_plan=None;self.finish_receiver=None;self.pass_cooldown=now+.7
                self.phase='threat-challenge';self.decision='block-clear'
                self.roles[best.r_id]='challenge-block'
                line=(self.shot_threat.target-ball).unity()
                # Stand between ball and own mouth, then release it away from
                # that mouth. This blocks and plays instead of waiting in Stop.
                actions[best.r_id]=self.kick(ball-line*1000,rapid=True)
                for b in support:actions[b.r_id]=self.cover(field,best,b)
                field.strategy_image.send_telemetry('TACTICS',f'{field.ally_color.name}: threat-challenge risk={self.shot_threat.score:.2f} distance={self.shot_threat.distance:.0f} opening={self.shot_threat.opening:.2f} aim_error={self.shot_threat.aim_error:.2f} roles={self.roles}')
                return actions
            self.shot_opportunity=shot_opportunity(field)
            target=self.shot_opportunity.target;clearance=self.shot_opportunity.clearance
            in_flight=self.pass_plan is not None and self.pass_plan.launched is not None
            goal_available=(clearance>=165 and self.shot_opportunity.opening>=.18
                            and self.shot_opportunity.score>=.28
                            and kick_direction(field,best,target,True) is not None)
            if self.shot_opportunity.close_zone and goal_available and not in_flight:
                return self.close_goal_shot(field,best,support,actions,now)
            if contested and not in_flight and not (self.shot_opportunity.close_zone and not goal_available):
                if self.pass_plan:self.pass_events['aborted']+=1
                self.pass_plan=None;self.finish_receiver=None;self.pass_cooldown=now+.7
                self.phase='contest-play';self.decision='shoot' if clearance>=165 else 'clear'
                if clearance<165 or kick_direction(field,best,target,True) is None:
                    target=aux.Point(attack_sign*1400,-1050 if ball.y>=0 else 1050)
                actions[best.r_id]=self.kick(target,rapid=True)
                for b in support:actions[b.r_id]=self.cover(field,best,b)
                field.strategy_image.send_telemetry('TACTICS',f'{field.ally_color.name}: contest-play {self.decision} roles={self.roles}')
                return actions
            if self.pass_plan:
                outcome=self.pass_plan.update(field,players,now)
                if outcome in ('received','intercepted','abort'):
                    key={'received':'received','intercepted':'intercepted','abort':'aborted'}[outcome]
                    self.pass_events[key]+=1
                    if outcome=='received':
                        self.attacker=self.pass_plan.receiver
                        self.finish_receiver=self.attacker;self.finish_until=now+1.6
                        self.finish_origin=aux.Point(ball.x,ball.y);self.finish_aim=None
                        self.aims.pop(self.attacker,None)
                        best=next(b for b in players if b.r_id==self.attacker)
                        support=[b for b in players if b.r_id!=best.r_id]
                        for b in players:self.roles[b.r_id]=("defender" if b is best else "attacker") if deep_defence else ("attacker" if b is best else "defender")
                    self.pass_plan=None;self.pass_cooldown=now+1.5
            if self.shot_opportunity.close_zone and goal_available and self.pass_plan is None:
                return self.close_goal_shot(field,best,support,actions,now)
            if self.pass_plan is None and support and now>self.pass_cooldown:
                choices=[]
                for receiver in support:
                    choice=finish_combination(field,receiver) if self.shot_opportunity.close_zone and not goal_available else combination_point(field,receiver,clearance)
                    if choice is not None:
                        point,lead,finish,window=choice
                        preview=shot_opportunity(field,point)
                        choices.append((preview.opening,window,receiver,choice))
                if choices:
                    _,_,receiver,choice=max(choices,key=lambda c:(c[0],c[1]))
                    point,lead,finish,window=choice
                    from bridge.strategy.one_touch import FinishPassPlan
                    self.pass_plan=FinishPassPlan(best.r_id,receiver.r_id,point,ball,now,lead=lead,finish_target=finish)
                    self.pass_events['attempts']+=1
                    self.pass_plan.update(field,players,now)
            if self.pass_plan:
                plan=self.pass_plan;self.phase=('lead-pass-' if plan.lead else 'pass-')+plan.phase;self.decision='pass'
                sender=next(b for b in players if b.r_id==plan.sender)
                receiver=next(b for b in players if b.r_id==plan.receiver)
                from bridge.strategy.one_touch import ReceiveShot
                one_touch=getattr(plan,'one_touch',False)
                if one_touch:self.phase='one-touch-'+plan.phase
                if plan.launched is not None:
                    actions[sender.r_id]=NoTouch(self.cover(field,receiver,sender))
                    self.roles[receiver.r_id]="attacker"
                    actions[receiver.r_id]=ReceiveShot(plan) if one_touch else ReceivePass(plan.point,plan.origin,lead=plan.lead)
                else:
                    direction=(plan.point-ball).unity()
                    pass_target=plan.point if one_touch else plan.point-direction*85
                    actions[sender.r_id]=self.kick(pass_target,6,plan.phase=='kick',True)
                    self.roles[sender.r_id]="attacker";self.roles[receiver.r_id]="defender-run"
                    actions[receiver.r_id]=ReceiveShot(plan) if one_touch else (ReceivePass(plan.point,plan.origin,lead=True,preparing=True) if plan.lead else self.go(field,plan.point))
                self.attacker=plan.sender
                field.strategy_image.send_telemetry('TACTICS',f'{field.ally_color.name}: {self.phase} {self.pass_events} roles={self.roles}')
                return actions
            self.decision='shoot' if goal_available else 'clear'
            if not goal_available:
                self.decision='clear'
                target=aux.Point(attack_sign*1400,-1050 if ball.y>=0 else 1050)
        if self.profile=='adaptive' and self.finish_receiver==best.r_id and self.decision=='shoot':
            self.phase='combine-finish';self.finish_aim=target
        old=self.aims.get(best.r_id)
        if old and now-old[0]<.2 and aux.dist(ball,old[2])<80 and lane_margin(field,ball,old[1])>=165:
            target=old[1]
        else:self.aims[best.r_id]=(now,target,ball)
        actions[best.r_id] = self.kick(target,precise=self.profile=='adaptive' and self.decision=='shoot',rapid=self.profile=='adaptive')
        for b in support:
            if self.profile=='adaptive':actions[b.r_id]=self.cover(field,best,b)
            else:actions[b.r_id]=self.go(field,aux.Point(-attack_sign*500,-800 if ball.y>=0 else 800))
        if self.restart_released and self.restart_kicker is not None:
            actions[self.restart_kicker]=NoTouch(actions[self.restart_kicker])
        field.strategy_image.send_telemetry("TACTICS",f"{field.ally_color.name}: {self.profile} {self.phase} attacker={self.attacker} {self.decision} passes={self.pass_events} roles={self.roles}")
        return actions


def create_strategy(profile):
    if profile=='football':
        from bridge.strategy.football import FootballStrategy
        return FootballStrategy()
    if profile=='attack-map':
        from bridge.strategy.attack_map import AttackMapStrategy
        return AttackMapStrategy()
    if profile=='adaptive-free':
        from bridge.strategy.free_keeper import FreeKeeperStrategy
        return FreeKeeperStrategy()
    if profile=='adaptive-old':
        from bridge.strategy.strategy_game09 import Strategy as FrozenStrategy
        return FrozenStrategy('adaptive')
    return Strategy(profile)
