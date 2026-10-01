import unittest
from time import time
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.strategy import Strategy,GroundKick
from bridge.strategy.tactics import shot_window,lane_margin,PassPlan
from bridge.router.actions.action import ActionDomain,ActionValues
from test_match import field

class TacticsTests(unittest.TestCase):
    def test_shot_avoids_shifted_keeper(self):
        f=field();f.ball._pos=aux.Point(700,0)
        f.enemies[0]._pos=aux.Point(2050,170)
        f.enemies[1]._pos=aux.Point(-500,1100);f.enemies[2]._pos=aux.Point(-500,-1100)
        target,margin=shot_window(f)
        self.assertLess(target.y,0);self.assertGreater(margin,180)
    def test_shot_follows_keeper_motion(self):
        f=field();f.ball._pos=aux.Point(700,0)
        for e in f.enemies[1:3]:e._pos=aux.Point(-500,1100)
        f.enemies[0]._pos=aux.Point(2050,0);f.enemies[0]._vel=aux.Point(0,300)
        self.assertLess(shot_window(f)[0].y,0)
    def test_moving_defender_blocks_future_lane(self):
        f=field()
        for e in f.enemies[:3]:e._pos=aux.Point(-500,1200)
        e=f.enemies[1];e._pos=aux.Point(900,-400);e._vel=aux.Point(0,900)
        self.assertLess(lane_margin(f,aux.Point(0,0),aux.Point(1800,0)),165)
        e._vel=aux.Point(0,0)
        self.assertGreater(lane_margin(f,aux.Point(0,0),aux.Point(1800,0)),300)
    def test_keeper_leaves_line_and_claims_wider_zone(self):
        f=field();f.ball._pos=aux.Point(-1500,450)
        s=Strategy();a=s.process(f)
        self.assertTrue(s.keeper_claim);self.assertIsInstance(a[f.gk_id],GroundKick)
        self.assertEqual(s.phase,'penalty-cover')
        f.ball._pos=aux.Point(0,0);a=s.process(f)
        self.assertGreater(a[f.gk_id].target_pos.x,-2000)
    def test_aligned_approach_does_not_crawl(self):
        f=field();f.ball._pos=aux.Point(0,0);b=f.allies[1];b._pos=aux.Point(-210,0);b._angle=0
        for e in f.enemies[:3]:e._pos=aux.Point(1000,1200)
        f.allies[2]._pos=aux.Point(-500,900)
        v=ActionValues();GroundKick(aux.Point(2200,0)).process(ActionDomain(f,const.State.RUN,True,b),v)
        self.assertGreater(v.vel.x,800);self.assertLessEqual(v.vel.mag(),1000)
    def test_precise_shot_keeps_selected_angle(self):
        f=field();f.ball._pos=aux.Point(0,0);b=f.allies[1];b._pos=aux.Point(-100,-40);b._angle=0
        target=aux.Point(2250,-300);v=ActionValues()
        GroundKick(target,precise=True).behavior(ActionDomain(f,const.State.RUN,True,b),v)
        # A side contact must not silently replace the chosen shooting lane.
        self.assertEqual(v.auto_kick,0)
    def test_pass_reception_and_interception_are_separate(self):
        f=field();origin=aux.Point(0,0);f.ball._pos=origin
        sender,receiver=f.allies[1:3];sender._pos=aux.Point(-100,0);receiver._pos=aux.Point(1000,700)
        now=time();p=PassPlan(sender.r_id,receiver.r_id,receiver.get_pos(),origin,now)
        f.ball._pos=aux.Point(500,350)
        for e in f.enemies[:3]:e._pos=aux.Point(-1000,-1000)
        self.assertEqual(p.update(f,[sender,receiver],now+.5),'flight')
        f.ball._pos=receiver.get_pos()-aux.Point(70,40)
        self.assertEqual(p.update(f,[sender,receiver],now+1),'flight')
        self.assertEqual(p.update(f,[sender,receiver],now+1.02),'received')
        f.enemies[1]._pos=f.ball.get_pos()
        self.assertEqual(p.update(f,[sender,receiver],now+1.04),'intercepted')
    def test_pass_preparation_has_timeout(self):
        f=field();p=PassPlan(1,2,aux.Point(1000,700),f.ball.get_pos(),0)
        self.assertEqual(p.update(f,f.allies[1:3],5),'abort')

if __name__=='__main__':unittest.main()
