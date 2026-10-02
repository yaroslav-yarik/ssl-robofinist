"""Experimental simulator-only nearest-player keeper, no fixed goal area role."""
from bridge import const
from bridge.auxiliary import aux
from bridge.router.actions import Action
from bridge.strategy.strategy import Strategy

class KeeperFieldView:
    def __init__(self,field,keeper_id):self.source=field;self.gk_id=keeper_id
    def __getattr__(self,name):return getattr(self.source,name)
    def active_allies(self,include_gk):
        bots={b.r_id:b for b in self.source.active_allies(True)}
        return [b for b in bots.values() if include_gk or b.r_id!=self.gk_id]

class KeeperRoleAction(Action):
    """Carry the selected role into the separate command router process."""
    def __init__(self,movement,keeper_id):self.movement=movement;self.keeper_id=keeper_id;self.is_used=movement.is_used
    def process(self,domain,values):
        original=domain.field
        domain.field=KeeperFieldView(original,self.keeper_id)
        try:self.movement.process(domain,values)
        finally:domain.field=original

class FreeKeeperStrategy(Strategy):
    def __init__(self):
        if not const.IS_SIMULATOR_USED:raise ValueError('adaptive-free requires simulator')
        super().__init__('adaptive',free_keeper=True)
        self.keeper_id=None
    def cover(self,field,handler,partner):
        others=sorted((b for b in field.active_allies(True) if b.r_id!=handler.r_id),key=lambda b:b.r_id)
        if len(others)<2:return super().cover(field,handler,partner)
        sign=-field.polarity;ball=field.ball.get_pos()
        side=1 if partner is others[0] else -1
        self.roles[partner.r_id]='flank'
        return self.go(field,aux.Point(sign*max(-1200,min(1400,ball.x*sign+350)),side*900))
    def process(self,field):
        if field.game_state!=const.State.RUN:
            self.keeper_id=None
            return super().process(field)
        bots=field.active_allies(True);ball=field.ball.get_pos()
        closest=min(bots,key=lambda b:(aux.dist(b.get_pos(),ball),b.r_id),default=None)
        self.keeper_id=closest.r_id if closest is not None and ball.x*(-field.polarity)<0 else None
        keeper=-1 if self.keeper_id is None else self.keeper_id
        actions=super().process(KeeperFieldView(field,keeper))
        if self.keeper_id is not None:self.roles[self.keeper_id]='free-keeper'
        field.strategy_image.send_telemetry('FREE_KEEPER',f'{field.ally_color.name}: keeper={self.keeper_id} roles={self.roles}')
        return [KeeperRoleAction(action,keeper) for action in actions]
