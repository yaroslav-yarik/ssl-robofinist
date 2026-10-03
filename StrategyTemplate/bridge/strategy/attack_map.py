"""Shared attacking route, isolated from the saved adaptive-free strategy."""
from dataclasses import dataclass
from time import time
from bridge import const
from bridge.auxiliary import aux
from bridge.router.actions import Actions
from bridge.strategy.free_keeper import FreeKeeperStrategy,KeeperFieldView,KeeperRoleAction
from bridge.strategy.strategy import GroundKick,ReceivePass,NoTouch,legal_contact_point,wall_clear_target
from bridge.strategy.one_touch import FinishPassPlan,ReceiveShot
from bridge.strategy.tactics import PassPlan,lane_margin,ball_arrival,receiver_arrival,MAX_PASS_LENGTH
from bridge.strategy.pressure import shot_opportunity
from bridge.strategy.precision_pass import PrecisionPass
from bridge.strategy.shot_policy import choose_shot,ShotRun
from bridge.strategy.trajectory import predict_ball

class MapReceiveShot(ReceiveShot):
    """A preparing receiver keeps its rendezvous even if the shot window closes."""
    def use_behavior_of(self,domain,values):
        geometry=self.geometry(domain.field)
        if self.plan.launched is None and (geometry is None or not legal_contact_point(domain.field,domain.robot,geometry[0])):
            return [Actions.GoToPoint(self.plan.point,(self.plan.origin-self.plan.point).arg())]
        return super().use_behavior_of(domain,values)

@dataclass
class Route:
    ids:list
    points:list
    goal:aux.Point
    score:float


def pass_lane(field,a,b,offset=0):
    distance=aux.dist(a,b);flight=ball_arrival(distance)
    if not 350<distance<=MAX_PASS_LENGTH or flight==float('inf'):return None
    margin=lane_margin(field,a,b,distance/flight,offset)
    return (flight,margin) if margin>=165 else None


def plan_attack(field,handler,finisher):
    """Score entire direct/two-pass routes, including predicted defender motion."""
    sign=-field.polarity;ball=field.ball.get_pos();cells=[];routes=[]
    relay=next((b for b in field.active_allies(True) if b.r_id not in (handler.r_id,finisher.r_id)),None)
    own=field.ally_goal.center
    radius=min((aux.dist(e.get_pos(),own) for e in field.active_enemies(True)),default=4500)*2/3-100
    relay_points=[]
    if relay:
        relay_points=[relay.get_pos()]+[aux.Point(sign*x,y) for x in (-900,-300,300,900) for y in (-900,-450,-200,0,200,450,900)]
        relay_points=[p for p in relay_points if aux.dist(p,own)<=radius and legal_contact_point(field,relay,p)]
    for x in (750,1050,1350,1500):
        for y in (-1000,-650,-300,-150,0,150,300,650,1000):
            point=aux.Point(sign*x,y);shot=shot_opportunity(field,point)
            valid=shot.clearance>=165 and shot.opening>=.18 and shot.score>=.28
            cells.append((point,shot.score if valid else 0))
            if handler.r_id==finisher.r_id or not valid or not legal_contact_point(field,finisher,point):continue
            # Penalise travel and route duration instead of maximising aperture alone.
            movement=receiver_arrival(finisher,point)
            first=pass_lane(field,ball,point,min(2.5,movement))
            if first and movement<=first[0]+2.5 and lane_margin(field,finisher.get_pos(),point,1000)>=180:
                future=shot_opportunity(field,point,first[0]+min(2.5,movement))
                if future.clearance>=165:
                    score=future.opening*800+future.score*250-first[0]*60-movement*35+180*max(0,1-abs(point.y)/650)
                    routes.append(Route([handler.r_id,finisher.r_id],[ball,point],future.target,score))
            if relay:
                for middle in relay_points:
                    eta=receiver_arrival(relay,middle)
                    leg1=pass_lane(field,ball,middle,min(2,eta))
                    if leg1 is None:continue
                    leg2=pass_lane(field,middle,point,min(2,eta)+leg1[0]+.4)
                    if leg2 is None:continue
                    eta=receiver_arrival(relay,middle)
                    if eta>leg1[0]+2 or movement>leg1[0]+leg2[0]+2.5:continue
                    if lane_margin(field,relay.get_pos(),middle,1000)<180:continue
                    future=shot_opportunity(field,point,leg1[0]+leg2[0]+.4)
                    if future.clearance<165:continue
                    score=future.opening*800+future.score*250-(leg1[0]+leg2[0]) *60-movement*35-100+180*max(0,1-abs(point.y)/650)+140*max(0,1-abs(middle.y)/650)
                    routes.append(Route([handler.r_id,relay.r_id,finisher.r_id],[ball,middle,point],future.target,score))
    return max(routes,key=lambda r:r.score,default=None),cells


class AttackMapStrategy(FreeKeeperStrategy):
    def __init__(self):
        super().__init__();self.route=None;self.leg=0;self.route_started=0
        self.cells=[];self.map_updated=0;self.shooting_until=0;self.route_checked=0;self.replans=0
        self.shot_run=None;self.policy_pass_only=False;self.shot_choice=None
    def kick(self,target,power=7,allow_kick=True,precise=False,rapid=False):
        if self.policy_pass_only and abs(target.x)>=const.FIELD_DX-10:
            allow_kick=False
        if self.pass_plan is not None and power==6 and precise:
            return PrecisionPass(target,power,allow_kick)
        return super().kick(target,power,allow_kick,precise,rapid)
    def draw_map(self,field):
        from bridge import drawing
        image=field.strategy_image
        image.topic=drawing.ImageTopic.ATTACK_MAP
        for point,score in self.cells:
            image.draw_circle(point,(int(150*(1-score)),int(190*score),90),22)
        if self.shot_run:
            image.draw_line(field.ball.get_pos(),self.shot_run.target,(255,100,180),4)
            image.print(aux.Point(0,1250),'ATTACK MAP: '+('FOLLOW SHOT' if self.shot_run.launched and self.shot_run.follow else 'SHOOT'),(80,230,255),100)
        elif self.route:
            for a,b in zip(self.route.points,self.route.points[1:]):image.draw_line(a,b,(50,210,255),3)
            image.draw_line(self.route.points[-1],self.route.goal,(255,100,180),4)
            image.draw_circle(self.route.points[-1],(255,255,255),65)
            for i,rid in enumerate(self.route.ids):
                image.print(self.route.points[i]+aux.Point(0,120),f'{rid}: '+('SHOT' if i==len(self.route.ids)-1 else 'PASS'),font_size=85)
            image.print(aux.Point(0,1250),'ATTACK MAP: '+('DIRECT' if len(self.route.ids)==2 else 'RELAY / CENTRE' if abs(self.route.points[1].y)<=200 else 'RELAY'),(80,230,255),100)
        else:image.print(aux.Point(0,1250),'ATTACK MAP: recovery / no safe route',(150,200,220),90)
    def draw_commands(self,field,actions):
        image=field.strategy_image
        for robot in field.active_allies(True):
            action=actions[robot.r_id];keeper=-1
            while hasattr(action,'movement'):
                if isinstance(action,KeeperRoleAction):keeper=action.keeper_id
                action=action.movement
            view=KeeperFieldView(field,keeper);target=None
            if isinstance(action,Actions.GoToPoint):target=action.target_pos
            elif isinstance(action,ReceiveShot):
                geometry=action.geometry(view)
                if geometry is not None:target=geometry[0]
                elif action.plan.launched is None:target=action.plan.point
                else:target=ReceivePass(action.plan.point,action.plan.origin).target(view)[0]
            elif isinstance(action,ReceivePass):target=action.target(view)[0]
            elif isinstance(action,GroundKick):
                direction=action.direction(view,robot)
                if direction is not None:target=field.ball.get_pos()-direction*175
            if target is not None:
                image.draw_line(robot.get_pos(),target,(255,170,30),2)
                image.draw_circle(target,(255,170,30),35)
                image.print(target+aux.Point(0,-100),f'R{robot.r_id} MOVE', (255,170,30),75)
    def fallback(self,field):
        if self.route is not None:
            self.pass_plan=None;self.finish_receiver=None
        self.route=None;self.shooting_until=0;self.shot_run=None
        actions=super().process(field);self.draw_map(field);self.draw_commands(field,actions);return actions
    def make_leg(self,field,now):
        route=self.route;last=self.leg==len(route.ids)-2
        cls=FinishPassPlan if last else PassPlan
        self.pass_plan=cls(route.ids[self.leg],route.ids[self.leg+1],route.points[self.leg+1],field.ball.get_pos(),now,finish_target=route.goal)
        self.pass_events['attempts']+=1
    def restart_guard(self,field):
        if self.restart_kicker is None:return
        ball=field.ball.get_pos()
        if self.restart_ball and aux.dist(ball,self.restart_ball)>50:self.restart_released=True
        if self.restart_released and (any(b.r_id!=self.restart_kicker and aux.dist(b.get_pos(),ball)<145
                for b in field.active_allies(True)) or any(aux.dist(b.get_pos(),ball)<145 for b in field.active_enemies(True))):
            self.restart_kicker=None
    def shot_actions(self,field,view,bots,now):
        run=self.shot_run;ball=field.ball.get_pos()
        shooter=next((b for b in bots if b.r_id==run.shooter),None)
        if shooter is None:
            self.shot_run=None;return None
        run.observe(field,shooter,now)
        if run.launched is None:
            choice=choose_shot(view,shooter)
            if not choice.shoot:
                self.shot_run=None;return None
            run.target=choice.target
        if ((ball.x-field.enemy_goal.center.x)*(-field.polarity)>0
                or now-run.started>7 or (run.launched is None and now-run.started>2.5)
                or (run.launched is not None and now-run.launched>(5 if run.follow else .7))):
            self.shot_run=None;return None
        actor=shooter
        if self.restart_released and actor.r_id==self.restart_kicker:
            actor=min((b for b in bots if b.r_id!=self.restart_kicker),key=lambda b:aux.dist(b.get_pos(),ball),default=None)
            if actor is None:self.shot_run=None;return None
        self.attacker=actor.r_id;self.finish_receiver=None
        self.roles={b.r_id:'support' for b in bots}
        actions=[Actions.Stop() for _ in range(const.TEAM_ROBOTS_MAX_COUNT)]
        for b in bots:actions[b.r_id]=self.cover(view,actor,b)
        if run.launched is None:
            actions[actor.r_id]=self.kick(run.target,precise=True,rapid=True)
            self.roles[actor.r_id]='distance-shooter'
        elif run.follow:
            choice=choose_shot(view,actor)
            if aux.dist(actor.get_pos(),ball)<260 and choice.shoot:
                actions[actor.r_id]=self.kick(choice.target,precise=True,rapid=True)
            else:
                horizon=min(.8,max(.15,aux.dist(actor.get_pos(),ball)/1800))
                target=predict_ball(view,horizon)
                actions[actor.r_id]=self.go(view,target)
            self.roles[actor.r_id]='shot-follow'
        self.protect_goal(view,actions)
        if self.restart_released and self.restart_kicker is not None:
            actions[self.restart_kicker]=NoTouch(actions[self.restart_kicker])
        self.draw_map(field);self.draw_commands(field,actions)
        field.strategy_image.send_telemetry('SHOT_POLICY',f'{field.ally_color.name}: distance={aux.dist(run.origin,field.enemy_goal.center):.0f} shooter={run.shooter} actor={actor.r_id} launched={run.launched is not None} follow={run.follow} roles={self.roles}')
        return [KeeperRoleAction(a,self.safety_id if i==self.safety_id else -1) for i,a in enumerate(actions)]
    def process(self,field):
        now=time();ball=field.ball.get_pos();bots=field.active_allies(True)
        if field.game_state!=const.State.RUN or not bots:
            self.policy_pass_only=False
            return self.fallback(field)
        view=KeeperFieldView(field,-1)
        self.restart_guard(field)
        # Detect a launched pass before choosing a shot; complete its reception.
        if self.pass_plan is not None and self.pass_plan.launched is None:
            travel=ball-self.pass_plan.origin;direction=(self.pass_plan.point-self.pass_plan.origin).unity()
            if (travel.mag()>100 and travel.x*direction.x+travel.y*direction.y>50
                    and abs(travel.x*direction.y-travel.y*direction.x)<180):
                self.pass_plan.launched=now;self.pass_plan.phase='flight'
        if wall_clear_target(field,aggressive=True) is not None:
            self.policy_pass_only=False
            return self.fallback(field)
        if self.shot_run is not None:
            actions=self.shot_actions(field,view,bots,now)
            if actions is not None:return actions
        eligible=[b for b in bots if not (self.restart_released and b.r_id==self.restart_kicker)]
        handler=min(eligible,key=lambda b:aux.dist(b.get_pos(),ball),default=None)
        if handler is None:return self.fallback(field)
        self.shot_choice=choose_shot(view,handler)
        self.policy_pass_only=self.shot_choice is not None and not self.shot_choice.shoot
        in_flight=self.pass_plan is not None and self.pass_plan.launched is not None
        if self.shot_choice and self.shot_choice.shoot and not in_flight:
            self.route=None;self.pass_plan=None;self.shooting_until=0;self.policy_pass_only=False
            self.shot_run=ShotRun(handler.r_id,ball,self.shot_choice.target,now,self.shot_choice.follow)
            return self.shot_actions(field,view,bots,now)
        # Existing recovery handles own-half defence, penalty areas and banks.
        if ball.x*(-field.polarity)<0:return self.fallback(field)
        if self.route and (now-self.route_started>12 or any(not any(b.r_id==rid for b in bots) for rid in self.route.ids)):
            return self.fallback(field)
        if self.route is None:
            if self.pass_plan is not None and self.pass_plan.launched is not None:return self.fallback(field)
            finishers=[b for b in bots if b.r_id!=handler.r_id] if self.policy_pass_only else bots
            finisher=min(finishers or bots,key=lambda b:(aux.dist(b.get_pos(),field.enemy_goal.center),b.r_id))
            if now-self.map_updated>.15:
                self.route,self.cells=plan_attack(view,handler,finisher);self.map_updated=now
            if self.route is None:return self.fallback(field)
            self.leg=0;self.route_started=now;self.route_checked=now;self.make_leg(view,now)
        # Reconsider the map while receivers prepare, never redirect a ball
        # already in flight. Protect valid routes against small score noise.
        if (not self.shooting_until and self.pass_plan is not None
                and self.pass_plan.launched is None and now-self.route_checked>=.15):
            self.route_checked=now
            receiver=next(b for b in bots if b.r_id==self.pass_plan.receiver)
            wait=min(2.5,receiver_arrival(receiver,self.pass_plan.point))
            blocked=pass_lane(view,ball,self.pass_plan.point,wait) is None
            final_blocked=shot_opportunity(view,self.route.points[-1],wait+.5).clearance<165
            handler=next(b for b in bots if b.r_id==self.pass_plan.sender)
            finisher=next(b for b in bots if b.r_id==self.route.ids[-1])
            candidate,self.cells=plan_attack(view,handler,finisher)
            committed=self.pass_plan.phase=='kick' and aux.dist(handler.get_pos(),ball)<180
            if blocked or final_blocked or (not committed and candidate and candidate.score>self.route.score+100):
                if candidate is None:return self.fallback(field)
                changed=(candidate.ids!=self.route.ids[self.leg:] or aux.dist(candidate.points[-1],self.route.points[-1])>100
                         or (len(candidate.points)>2 and aux.dist(candidate.points[1],self.pass_plan.point)>100))
                if changed or blocked or aux.dist(ball,self.pass_plan.origin)>80:
                    self.pass_events['aborted']+=1;self.replans+=1
                    self.route=candidate;self.leg=0;self.route_started=now;self.make_leg(view,now)
        route=self.route
        self.roles={b.r_id:'support' for b in bots};self.finish_receiver=route.ids[-1]
        actions=[Actions.Stop() for _ in range(const.TEAM_ROBOTS_MAX_COUNT)]
        if self.shooting_until:
            finisher=next(b for b in bots if b.r_id==route.ids[-1]);self.attacker=finisher.r_id
            shot=shot_opportunity(view)
            if now>self.shooting_until or self.policy_pass_only:return self.fallback(field)
            actions[finisher.r_id]=self.kick(shot.target,precise=True,rapid=True)
            self.roles[finisher.r_id]='map-shooter'
            for b in bots:
                if b.r_id!=finisher.r_id:actions[b.r_id]=self.cover(view,finisher,b)
        else:
            plan=self.pass_plan;outcome=plan.update(view,bots,now)
            if outcome in ('abort','intercepted'):
                self.pass_events['aborted' if outcome=='abort' else 'intercepted']+=1
                return self.fallback(field)
            if outcome=='received':
                self.pass_events['received']+=1;self.leg+=1
                if self.leg==len(route.ids)-1:
                    self.shooting_until=now+1.6;self.pass_plan=None
                    return self.process(field)
                self.make_leg(view,now);plan=self.pass_plan;plan.update(view,bots,now)
            sender=next(b for b in bots if b.r_id==plan.sender);receiver=next(b for b in bots if b.r_id==plan.receiver)
            self.attacker=sender.r_id
            for b in bots:actions[b.r_id]=self.cover(view,sender,b)
            last=self.leg==len(route.ids)-2;one_touch=last and getattr(plan,'one_touch',False)
            if plan.launched is None:
                direction=(plan.point-ball).unity()
                actions[sender.r_id]=PrecisionPass(plan.point if one_touch else plan.point-direction*85,6,plan.phase=='kick')
                actions[receiver.r_id]=MapReceiveShot(plan) if one_touch else self.go(view,plan.point)
            else:
                actions[sender.r_id]=NoTouch(self.cover(view,receiver,sender))
                actions[receiver.r_id]=MapReceiveShot(plan) if one_touch else ReceivePass(plan.point,plan.origin)
            self.roles[sender.r_id]='map-passer';self.roles[receiver.r_id]='map-shooter' if last else 'map-relay'
            if not last:
                finisher=next(b for b in bots if b.r_id==route.ids[-1])
                preview=FinishPassPlan(plan.receiver,finisher.r_id,route.points[-1],plan.point,now)
                preview.update(view,bots,now)
                actions[finisher.r_id]=MapReceiveShot(preview) if preview.one_touch else self.go(view,route.points[-1])
                self.roles[finisher.r_id]='map-shooter-run'
        self.protect_goal(view,actions)
        if self.restart_released and self.restart_kicker is not None:
            actions[self.restart_kicker]=NoTouch(actions[self.restart_kicker])
        self.draw_map(field)
        self.draw_commands(field,actions)
        field.strategy_image.send_telemetry('ATTACK_MAP',f'{field.ally_color.name}: ids={route.ids} leg={self.leg} points={[(round(p.x),round(p.y)) for p in route.points]} score={route.score:.1f} replans={self.replans} roles={self.roles}')
        return [KeeperRoleAction(a,self.safety_id if i==self.safety_id else -1) for i,a in enumerate(actions)]
