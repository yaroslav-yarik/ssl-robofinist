"""Separate football research profile; saved attack-map remains unchanged."""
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
from bridge.strategy.shot_policy import ShotRun
from bridge.strategy.football_tactics import (choose_football_shot as choose_shot, plan_football,
    TimedFinishPlan, incoming_geometry, safety_margin, safety_point, enemy_reach)
from bridge.strategy.trajectory import predict_ball

class FootballReceiveShot(ReceiveShot):
    """A preparing receiver keeps its rendezvous even if the shot window closes."""
    def geometry(self,field):
        if self.plan.launched is None:return incoming_geometry(field,self.plan.point,self.plan.origin)
        return super().geometry(field)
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
    from bridge.strategy.football_tactics import lane_ok
    flight=lane_ok(field,a,b,offset)
    return (flight,lane_margin(field,a,b,aux.dist(a,b)/flight,offset)) if flight is not None else None



class FootballStrategy(FreeKeeperStrategy):
    def __init__(self):
        super().__init__();self.route=None;self.leg=0;self.route_started=0
        self.cells=[];self.map_updated=0;self.shooting_until=0;self.route_checked=0;self.replans=0
        self.shot_run=None;self.policy_pass_only=False;self.shot_choice=None
        self.owner=None;self.loss_time=None;self.transition_mode=None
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
            image.print(aux.Point(0,1250),'FOOTBALL: '+('FOLLOW SHOT' if self.shot_run.launched and self.shot_run.follow else 'SHOOT'),(80,230,255),100)
        elif self.route:
            for a,b in zip(self.route.points,self.route.points[1:]):image.draw_line(a,b,(50,210,255),3)
            image.draw_line(self.route.points[-1],self.route.goal,(255,100,180),4)
            image.draw_circle(self.route.points[-1],(255,255,255),65)
            for i,rid in enumerate(self.route.ids):
                image.print(self.route.points[i]+aux.Point(0,120),f'{rid}: '+('SHOT' if i==len(self.route.ids)-1 else 'PASS'),font_size=85)
            image.print(aux.Point(0,1250),'FOOTBALL: '+('DIRECT' if len(self.route.ids)==2 else 'RELAY / CENTRE' if abs(self.route.points[1].y)<=200 else 'RELAY'),(80,230,255),100)
        else:image.print(aux.Point(0,1250),'FOOTBALL: recovery / no safe route',(150,200,220),90)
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
        cls=TimedFinishPlan if last else PassPlan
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
        if self.route and len(self.route.ids)==3 and self.leg>0:
            cover=next((b for b in bots if b.r_id==self.route.ids[0]),None)
            if cover is not None:
                actions[cover.r_id]=self.go(view,safety_point(view))
                self.roles[cover.r_id]='handoff-cover';self.safety_id=cover.r_id
        else:self.protect_goal(view,actions)
        if self.restart_released and self.restart_kicker is not None:
            actions[self.restart_kicker]=NoTouch(actions[self.restart_kicker])
        self.draw_map(field);self.draw_commands(field,actions)
        field.strategy_image.send_telemetry('SHOT_POLICY',f'{field.ally_color.name}: distance={aux.dist(run.origin,field.enemy_goal.center):.0f} shooter={run.shooter} actor={actor.r_id} launched={run.launched is not None} follow={run.follow} roles={self.roles}')
        return [KeeperRoleAction(a,self.safety_id if i==self.safety_id else -1) for i,a in enumerate(actions)]
    def cover(self,field,handler,partner):
        others=sorted((b for b in field.active_allies(True) if b.r_id!=handler.r_id),key=lambda b:b.r_id)
        sign=-field.polarity;ball=field.ball.get_pos()
        forward=bool(others and partner.r_id==others[-1].r_id)
        # Two diagonal depths rather than three robots following the same ball.
        side=-1 if ball.y>=0 else 1
        target=aux.Point(ball.x+sign*(450 if forward else -450),side*(600 if forward else -450))
        self.roles[partner.r_id]='triangle-forward' if forward else 'triangle-anchor'
        return self.go(field,target)
    def transition(self,field,bots,now):
        ball=field.ball.get_pos();enemies=field.active_enemies(True)
        if not enemies:return None
        ours=min(bots,key=lambda b:aux.dist(b.get_pos(),ball))
        enemy=min(enemies,key=lambda b:aux.dist(b.get_pos(),ball))
        our_dist=aux.dist(ours.get_pos(),ball);enemy_dist=aux.dist(enemy.get_pos(),ball)
        observed='ours' if our_dist<155 and our_dist+20<enemy_dist else 'theirs' if enemy_dist<155 and enemy_dist+20<our_dist else None
        if observed=='theirs' and self.owner=='ours':self.loss_time=now
        if observed is not None:self.owner=observed
        if observed=='ours':self.loss_time=None
        if self.loss_time is None or now-self.loss_time>2:return None
        eligible=[b for b in bots if not(self.restart_released and b.r_id==self.restart_kicker)]
        if len(eligible)<3:return None
        challenger=min(eligible,key=lambda b:aux.dist(b.get_pos(),ball))
        support=[b for b in eligible if b.r_id!=challenger.r_id]
        keeper=min(support,key=lambda b:aux.dist(b.get_pos(),field.ally_goal.center))
        screen=next(b for b in support if b.r_id!=keeper.r_id)
        from bridge.strategy.tactics import receiver_arrival
        press=(now-self.loss_time<=.7 and receiver_arrival(challenger,ball)<=enemy_reach(field,ball)+.15
               and safety_margin(field,keeper)>=.2)
        if self.pass_plan is not None:
            self.pass_events['intercepted' if self.pass_plan.launched is not None else 'aborted']+=1
        self.route=None;self.pass_plan=None;self.shot_run=None;self.shooting_until=0
        self.policy_pass_only=False;self.attacker=challenger.r_id;self.finish_receiver=None
        self.roles={};actions=[Actions.Stop() for _ in range(const.TEAM_ROBOTS_MAX_COUNT)]
        goal=field.ally_goal.center
        if press:
            actions[challenger.r_id]=self.kick(aux.Point(-field.polarity*700,ball.y*.5),rapid=True)
            self.roles[challenger.r_id]='counterpress'
        else:
            actions[challenger.r_id]=self.go(field,ball+(goal-ball).unity()*160)
            self.roles[challenger.r_id]='delay-shot-line'
        targets=[e for e in enemies if e.r_id!=enemy.r_id]
        receiver=min(targets,key=lambda e:aux.dist(e.get_pos(),goal),default=enemy)
        line=receiver.get_pos()-ball
        actions[screen.r_id]=self.go(field,ball+line.unity()*min(450,line.mag()*.5))
        self.roles[screen.r_id]='cover-shadow'
        actions[keeper.r_id]=self.go(field,safety_point(field))
        self.roles[keeper.r_id]='transition-cover';self.safety_id=keeper.r_id
        self.transition_mode='counterpress' if press else 'recover'
        self.draw_map(field);self.draw_commands(field,actions)
        field.strategy_image.print(aux.Point(0,1100),'LOSS: '+self.transition_mode,(255,180,70),95)
        field.strategy_image.send_telemetry('FOOTBALL',f'{field.ally_color.name}: transition={self.transition_mode} roles={self.roles}')
        return [KeeperRoleAction(a,self.safety_id if i==self.safety_id else -1) for i,a in enumerate(actions)]
    def process(self,field):
        now=time();ball=field.ball.get_pos();bots=field.active_allies(True)
        if field.game_state!=const.State.RUN or not bots:
            self.policy_pass_only=False
            self.owner=None;self.loss_time=None
            return self.fallback(field)
        view=KeeperFieldView(field,-1)
        self.restart_guard(field)
        if wall_clear_target(field,aggressive=True) is None:
            transition=self.transition(field,bots,now)
            if transition is not None:return transition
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
                self.route,self.cells=plan_football(view,handler,finisher);self.map_updated=now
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
            candidate,self.cells=plan_football(view,handler,finisher)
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
                actions[receiver.r_id]=FootballReceiveShot(plan) if one_touch else self.go(view,plan.point)
            else:
                actions[sender.r_id]=NoTouch(self.cover(view,receiver,sender))
                actions[receiver.r_id]=FootballReceiveShot(plan) if one_touch else ReceivePass(plan.point,plan.origin)
            self.roles[sender.r_id]='map-passer';self.roles[receiver.r_id]='map-shooter' if last else 'map-relay'
            if not last:
                finisher=next(b for b in bots if b.r_id==route.ids[-1])
                preview=TimedFinishPlan(plan.receiver,finisher.r_id,route.points[-1],plan.point,now)
                preview.update(view,bots,now)
                actions[finisher.r_id]=FootballReceiveShot(preview) if preview.one_touch else self.go(view,route.points[-1])
                self.roles[finisher.r_id]='map-shooter-run'
        if self.route and len(self.route.ids)==3 and self.leg>0:
            cover=next((b for b in bots if b.r_id==self.route.ids[0]),None)
            if cover is not None:
                actions[cover.r_id]=self.go(view,safety_point(view))
                self.roles[cover.r_id]='handoff-cover';self.safety_id=cover.r_id
        else:self.protect_goal(view,actions)
        if self.restart_released and self.restart_kicker is not None:
            actions[self.restart_kicker]=NoTouch(actions[self.restart_kicker])
        self.draw_map(field)
        self.draw_commands(field,actions)
        field.strategy_image.send_telemetry('FOOTBALL',f'{field.ally_color.name}: ids={route.ids} leg={self.leg} points={[(round(p.x),round(p.y)) for p in route.points]} score={route.score:.1f} timing={getattr(route,'shot_time',0):.2f}s replans={self.replans} roles={self.roles}')
        return [KeeperRoleAction(a,self.safety_id if i==self.safety_id else -1) for i,a in enumerate(actions)]
