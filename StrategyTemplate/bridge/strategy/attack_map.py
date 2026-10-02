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
        relay_points=[relay.get_pos()]+[aux.Point(sign*x,y) for x in (-900,-300,300,900) for y in (-900,-450,450,900)]
        relay_points=[p for p in relay_points if aux.dist(p,own)<=radius and legal_contact_point(field,relay,p)]
    for x in (750,1050,1350,1500):
        for y in (-1000,-650,-300,0,300,650,1000):
            point=aux.Point(sign*x,y);shot=shot_opportunity(field,point)
            valid=shot.clearance>=165 and shot.opening>=.18 and shot.score>=.28
            cells.append((point,shot.score if valid else 0))
            if handler.r_id==finisher.r_id or not valid or not legal_contact_point(field,finisher,point):continue
            # Penalise travel and route duration instead of maximising aperture alone.
            movement=receiver_arrival(finisher,point)
            first=pass_lane(field,ball,point)
            if first and movement<=first[0]+2.5 and lane_margin(field,finisher.get_pos(),point,1000)>=180:
                future=shot_opportunity(field,point,first[0]+movement*.3)
                if future.clearance>=165:
                    score=future.opening*800+future.score*250-first[0]*60-movement*35
                    routes.append(Route([handler.r_id,finisher.r_id],[ball,point],future.target,score))
            if relay:
                for middle in relay_points:
                    leg1=pass_lane(field,ball,middle)
                    if leg1 is None:continue
                    leg2=pass_lane(field,middle,point,leg1[0]+.4)
                    if leg2 is None:continue
                    eta=receiver_arrival(relay,middle)
                    if eta>leg1[0]+2 or movement>leg1[0]+leg2[0]+2.5:continue
                    if lane_margin(field,relay.get_pos(),middle,1000)<180:continue
                    future=shot_opportunity(field,point,leg1[0]+leg2[0]+.4)
                    if future.clearance<165:continue
                    score=future.opening*800+future.score*250-(leg1[0]+leg2[0]) *60-movement*35-100
                    routes.append(Route([handler.r_id,relay.r_id,finisher.r_id],[ball,middle,point],future.target,score))
    return max(routes,key=lambda r:r.score,default=None),cells


class AttackMapStrategy(FreeKeeperStrategy):
    def __init__(self):
        super().__init__();self.route=None;self.leg=0;self.route_started=0
        self.cells=[];self.map_updated=0;self.shooting_until=0
    def draw_map(self,field):
        from bridge import drawing
        image=field.strategy_image
        image.topic=drawing.ImageTopic.ATTACK_MAP
        for point,score in self.cells:
            image.draw_circle(point,(int(150*(1-score)),int(190*score),90),22)
        if self.route:
            for a,b in zip(self.route.points,self.route.points[1:]):image.draw_line(a,b,(50,210,255),3)
            image.draw_line(self.route.points[-1],self.route.goal,(255,100,180),4)
            image.draw_circle(self.route.points[-1],(255,255,255),65)
            for i,rid in enumerate(self.route.ids):
                image.print(self.route.points[i]+aux.Point(0,120),f'{rid}: '+('SHOT' if i==len(self.route.ids)-1 else 'PASS'),font_size=85)
            image.print(aux.Point(0,1250),'ATTACK MAP: '+('DIRECT' if len(self.route.ids)==2 else 'RELAY'),(80,230,255),100)
        else:image.print(aux.Point(0,1250),'ATTACK MAP: recovery / no safe route',(150,200,220),90)
    def fallback(self,field):
        if self.route is not None:
            self.pass_plan=None;self.finish_receiver=None
        self.route=None;self.shooting_until=0
        actions=super().process(field);self.draw_map(field);return actions
    def make_leg(self,field,now):
        route=self.route;last=self.leg==len(route.ids)-2
        cls=FinishPassPlan if last else PassPlan
        self.pass_plan=cls(route.ids[self.leg],route.ids[self.leg+1],route.points[self.leg+1],field.ball.get_pos(),now,finish_target=route.goal)
        self.pass_events['attempts']+=1
    def process(self,field):
        now=time();ball=field.ball.get_pos();bots=field.active_allies(True)
        if field.game_state!=const.State.RUN or not bots:return self.fallback(field)
        view=KeeperFieldView(field,-1)
        # Existing recovery handles own-half defence, penalty areas and banks.
        if ball.x*(-field.polarity)<0 or wall_clear_target(field,aggressive=True) is not None:return self.fallback(field)
        if self.route and (now-self.route_started>12 or any(not any(b.r_id==rid for b in bots) for rid in self.route.ids)):
            return self.fallback(field)
        if self.route is None:
            if self.pass_plan is not None and self.pass_plan.launched is not None:return self.fallback(field)
            handler=min(bots,key=lambda b:aux.dist(b.get_pos(),ball))
            finisher=min(bots,key=lambda b:(aux.dist(b.get_pos(),field.enemy_goal.center),b.r_id))
            if now-self.map_updated>.5:
                self.route,self.cells=plan_attack(view,handler,finisher);self.map_updated=now
            if self.route is None:return self.fallback(field)
            self.leg=0;self.route_started=now;self.make_leg(view,now)
        route=self.route
        self.roles={b.r_id:'support' for b in bots};self.finish_receiver=route.ids[-1]
        actions=[Actions.Stop() for _ in range(const.TEAM_ROBOTS_MAX_COUNT)]
        if self.shooting_until:
            finisher=next(b for b in bots if b.r_id==route.ids[-1]);self.attacker=finisher.r_id
            shot=shot_opportunity(view)
            if now>self.shooting_until or shot.clearance<165:return self.fallback(field)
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
                actions[sender.r_id]=self.kick(plan.point if one_touch else plan.point-direction*85,6,plan.phase=='kick',True)
                actions[receiver.r_id]=ReceiveShot(plan) if one_touch else self.go(view,plan.point)
            else:
                actions[sender.r_id]=NoTouch(self.cover(view,receiver,sender))
                actions[receiver.r_id]=ReceiveShot(plan) if one_touch else ReceivePass(plan.point,plan.origin)
            self.roles[sender.r_id]='map-passer';self.roles[receiver.r_id]='map-shooter' if last else 'map-relay'
            if not last:
                finisher=next(b for b in bots if b.r_id==route.ids[-1])
                preview=FinishPassPlan(plan.receiver,finisher.r_id,route.points[-1],plan.point,now)
                preview.update(view,bots,now)
                actions[finisher.r_id]=ReceiveShot(preview) if preview.one_touch else self.go(view,route.points[-1])
                self.roles[finisher.r_id]='map-shooter-run'
        self.protect_goal(view,actions)
        self.draw_map(field)
        field.strategy_image.send_telemetry('ATTACK_MAP',f'{field.ally_color.name}: ids={route.ids} leg={self.leg} score={route.score:.1f} roles={self.roles}')
        return [KeeperRoleAction(a,self.safety_id if i==self.safety_id else -1) for i,a in enumerate(actions)]
