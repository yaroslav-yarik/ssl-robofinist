"""Fixed keeper, one quick clearer, one shot-line screen; real adapter only."""
import math,time
from bridge import const
from bridge.auxiliary import aux
from bridge.router.actions import Actions
from bridge.strategy.strategy import Strategy,GroundKick
from bridge.router.actions.action import Action
from bridge.strategy.strategy import KeeperTrack
from bridge.strategy.formation import keeper_arc
from wall_pickup import WallPickup,wall_normal
KEEPER_RADIUS=600.
FIELD_KEEPER_CLEARANCE=KEEPER_RADIUS+100.


def field_keeper_target(field,point):
    goal=field.ally_goal.center;attack=-field.polarity
    delta=point-goal
    if delta.mag()>=FIELD_KEEPER_CLEARANCE and delta.x*attack>=0:return point
    delta=aux.Point(max(100.,delta.x*attack),delta.y)
    delta=delta.unity()*FIELD_KEEPER_CLEARANCE
    return aux.Point(goal.x+attack*delta.x,goal.y+delta.y)


def field_keeper_velocity(field,pos,velocity,dt=.15):
    """Keep the robot body outside the keeper's area, including crossed paths."""
    goal=field.ally_goal.center;attack=-field.polarity;delta=pos-goal
    if delta.mag()<FIELD_KEEPER_CLEARANCE:
        outward=field_keeper_target(field,pos)-pos
        return outward.unity()*min(600.,outward.mag()*4) if outward.mag()>0 else aux.Point(0,0)
    segment=velocity*dt;length2=segment.x*segment.x+segment.y*segment.y
    if length2<1e-9:return velocity
    start_x=delta.x*attack;end_x=(delta.x+segment.x)*attack
    if start_x<0 and end_x<0:return velocity
    low,high=0.,1.
    if start_x<0:low=-start_x/(end_x-start_x)
    elif end_x<0:high=-start_x/(end_x-start_x)
    t=max(low,min(high,-(delta.x*segment.x+delta.y*segment.y)/length2))
    nearest=delta+segment*t
    if nearest.mag()<FIELD_KEEPER_CLEARANCE:
        # Follow the circle tangent instead of repeatedly entering its interior.
        normal=delta.unity();inward=velocity.x*normal.x+velocity.y*normal.y
        if inward<0:return velocity-normal*inward
    return velocity


def arrival(robot,point,speed):
    delta=point-robot.get_pos()
    yaw=abs(aux.wind_down_angle(delta.arg()-robot.get_angle()))
    return max(delta.mag()/speed,yaw/2.4)+.12


def clearance(field):
    ball=field.ball.get_pos();attack=-field.polarity
    enemies=field.active_enemies(True)
    candidates=[aux.Point(field.enemy_goal.center.x,y) for y in (0,-220,220)]
    candidates.extend(aux.Point(attack*1500,y) for y in (-1050,1050))
    def margin(target):
        ray=target-ball;length=ray.mag();best=10000.
        for enemy in enemies:
            point=enemy.get_pos()
            along=max(0.,min(1.,((point-ball).x*ray.x+(point-ball).y*ray.y)/max(1.,length*length)))
            velocity=enemy.get_vel()
            if velocity.mag()>2000:velocity=velocity.unity()*2000
            point=point+velocity*min(.7,along*length/2600.)
            t=max(0.,min(1.,((point-ball).x*ray.x+(point-ball).y*ray.y)/max(1.,length*length)))
            best=min(best,aux.dist(point,ball+ray*t))
        return best
    if ball.x*attack>=0:return max(candidates[:3],key=margin)
    open_goals=[point for point in candidates[:3] if margin(point)>=220]
    if open_goals:return max(open_goals,key=margin)
    return max(candidates[3:],key=lambda p:margin(p)-abs(p.y-ball.y)*.04)


def keeper_contains(field,point):
    delta=point-field.ally_goal.center
    return delta.x*(-field.polarity)>=0 and delta.mag()<=KEEPER_RADIUS


def keeper_project(field,point):
    goal=field.ally_goal.center;attack=-field.polarity
    delta=aux.Point(max(100.,(point.x-goal.x)*attack),point.y)
    if delta.mag()>KEEPER_RADIUS:delta=delta.unity()*KEEPER_RADIUS
    return aux.Point(goal.x+attack*delta.x,delta.y)


class ImmediateKick(GroundKick):
    def behavior(self,domain,values):
        super().behavior(domain,values)
        delta=domain.field.ball.get_pos()-domain.robot.get_pos()
        yaw=abs(aux.wind_down_angle(values.angle-domain.robot.get_angle()))
        # Arm the lower sensor kick on the aligned approach, before contact.
        if self.allow_kick and delta.mag()<350 and (domain.robot.r_id!=domain.field.gk_id or yaw<.12):
            values.auto_kick=1


class KeeperCircle(Action):
    def __init__(self,inner):self.inner=inner
    def behavior(self,domain,values):
        self.inner.process(domain,values)
        pos=domain.robot.get_pos()
        if not keeper_contains(domain.field,pos):
            target=keeper_project(domain.field,pos)
            velocity=(target-pos)*3
            if velocity.mag()>600:velocity=velocity.unity()*600
            values.vel=velocity
        elif not values.beep:
            future=pos+values.vel*.15
            if not keeper_contains(domain.field,future):values.vel=(keeper_project(domain.field,future)-pos)/.15


class DefensiveClearStrategy(Strategy):
    def __init__(self):
        super().__init__('adaptive')
        self.clear_target=None;self.wall_job=None
    def process(self,field):
        previous_attacker=self.attacker
        actions=super().process(field)
        if field.game_state!=const.State.RUN:self.wall_job=None;return actions
        if self.wall_job and self.wall_job.done:self.wall_job=None
        if time.time()-field.ball.last_update()>.3:
            if self.wall_job and self.wall_job.allow_occlusion and field.allies[self.wall_job.rid].is_used():
                actions[self.wall_job.rid]=self.wall_job;self.attacker=self.wall_job.rid
                self.phase='wall-'+self.wall_job.phase;self.roles[self.attacker]='wall-'+self.wall_job.phase
            return actions
        ball=field.ball.get_pos();attack=-field.polarity;own=field.ally_goal.center
        players=[r for r in field.active_allies(True) if r.r_id!=field.gk_id]
        keeper=next((r for r in field.active_allies(True) if r.r_id==field.gk_id),None)
        self.pass_plan=None;self.finish_receiver=None
        target=clearance(field);self.clear_target=target
        own_half=ball.x*attack<0
        point,_=keeper_arc(field)
        if keeper:actions[keeper.r_id]=KeeperCircle(KeeperTrack(keeper_project(field,point)))
        keeper_ball=own_half and keeper_contains(field,ball)
        penalty=abs(ball.x)>1630 and abs(ball.y)<770
        if keeper_ball or penalty:
            self.phase='keeper-clear' if keeper_ball else 'zone-cover'
            if keeper_ball and keeper:
                actions[keeper.r_id]=KeeperCircle(ImmediateKick(target,power=6,rapid=True))
                self.roles[keeper.r_id]='goalkeeper-clear'
            for index,r in enumerate(sorted(players,key=lambda r:r.r_id)):
                actions[r.r_id]=self.go(field,field_keeper_target(field,aux.Point(attack*(-1450 if own_half else 1100),900 if index==0 else -900)))
                self.roles[r.r_id]='screen'
            return actions
        if not players:return actions
        best=min(players,key=lambda r:arrival(r,ball,1000.))
        previous=next((r for r in players if r.r_id==previous_attacker),None)
        if previous and arrival(previous,ball,1000.)<=arrival(best,ball,1000.)+.12:best=previous
        if self.wall_job:
            owner=next((r for r in players if r.r_id==self.wall_job.rid),None)
            if owner:best=owner
            else:self.wall_job=None
        self.attacker=best.r_id;self.roles[best.r_id]='clearer'
        if self.wall_job is None and wall_normal(ball) is not None:
            self.wall_job=WallPickup(best.r_id,ball,wall_normal(ball),target)
        if self.wall_job:
            self.wall_job.target=target;actions[best.r_id]=self.wall_job
            self.phase='wall-'+self.wall_job.phase;self.roles[best.r_id]=self.phase
        else:
            actions[best.r_id]=ImmediateKick(target,power=6,rapid=True)
            self.phase='clear-own-half' if own_half else 'quick-shot'
        for r in players:
            if r.r_id==best.r_id:continue
            # Stay goal-side and never follow the clearer to the same contact.
            x=attack*max(-1630.,min(-350.,ball.x*attack-650.))
            fraction=(x-own.x)/(ball.x-own.x) if abs(ball.x-own.x)>1 else 0.
            y=max(-900.,min(900.,ball.y*fraction))
            actions[r.r_id]=self.go(field,field_keeper_target(field,aux.Point(x,y)));self.roles[r.r_id]='shot-screen'
        return actions
