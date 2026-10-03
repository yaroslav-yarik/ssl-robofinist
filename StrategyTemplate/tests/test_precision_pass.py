import unittest
from bridge.auxiliary import aux
from bridge.strategy.strategy import GroundKick
from bridge.strategy.precision_pass import PrecisionPass
from bridge.router.actions.action import ActionDomain,ActionValues
from test_match import field

class PrecisionPassTests(unittest.TestCase):
    def scene(self,angle=0):
        f=field();f.ball._pos=aux.Point(800,0);r=f.allies[1];r._pos=aux.Point(710,0);r._angle=angle
        return f,r,ActionDomain(f,f.game_state,True,r)
    def test_seven_degree_gate_is_too_wide_for_pass(self):
        f,r,d=self.scene(.07);old=ActionValues();new=ActionValues()
        GroundKick(aux.Point(1500,0),6,precise=True,rapid=True).behavior(d,old)
        PrecisionPass(aux.Point(1500,0)).behavior(d,new)
        self.assertEqual(old.auto_kick,1);self.assertEqual(new.auto_kick,0)
    def test_aligned_contact_fires_and_stops_chassis(self):
        f,r,d=self.scene(.02);v=ActionValues();PrecisionPass(aux.Point(1500,0)).behavior(d,v)
        self.assertEqual(v.auto_kick,1);self.assertEqual(v.vel.mag(),0)
    def test_sideways_ball_or_chassis_does_not_fire(self):
        for moving_ball in (False,True):
            f,r,d=self.scene()
            if moving_ball:f.ball._vel=aux.Point(0,200)
            else:r._vel=aux.Point(0,150)
            v=ActionValues();PrecisionPass(aux.Point(1500,0)).behavior(d,v)
            self.assertEqual(v.auto_kick,0)

    def test_map_recovery_passes_use_precision_without_changing_saved_profile(self):
        from bridge.strategy.strategy import create_strategy
        for profile in ('attack-map','adaptive-free'):
            s=create_strategy(profile);s.pass_plan=object()
            action=s.kick(aux.Point(1500,0),6,True,True)
            self.assertEqual(isinstance(action,PrecisionPass),profile=='attack-map')
