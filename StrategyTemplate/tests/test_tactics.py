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


class ReceiveTests(unittest.TestCase):
    def test_receiver_meets_stopped_pass_without_kicking(self):
        from bridge.strategy.strategy import ReceivePass
        f=field();f.ball._pos=aux.Point(600,400);f.ball._vel=aux.Point(0,0)
        r=f.allies[2];r._pos=aux.Point(800,500)
        action=ReceivePass(aux.Point(1100,850),aux.Point(200,0));v=ActionValues()
        action.process(ActionDomain(f,const.State.RUN,True,r),v)
        self.assertLess(v.vel.x,0);self.assertLess(v.vel.y,0)
        self.assertEqual(v.auto_kick,0);self.assertFalse(v.kick_forward)
    def test_boundary_shot_degrades_to_reachable_clear(self):
        f=field();f.ball._pos=aux.Point(-2280,-1410)
        f.allies[1]._pos=aux.Point(-2120,-1300)
        f.allies[2]._pos=aux.Point(-1500,1000)
        s=Strategy();a=s.process(f)
        self.assertEqual(s.decision,'clear')
        self.assertFalse(a[s.attacker].precise)


class KeeperMouthTests(unittest.TestCase):
    def test_near_post_clear_has_reachable_direction(self):
        from bridge.strategy.strategy import kick_direction,legal_contact_point
        f=field();f.ball._pos=aux.Point(-2212,-371);r=f.allies[f.gk_id];r._pos=aux.Point(-2009,-411)
        direction=kick_direction(f,r,aux.Point(600,-900))
        self.assertIsNotNone(direction)
        self.assertTrue(legal_contact_point(f,r,f.ball.get_pos()-direction*175))
        self.assertLess(direction.y,-.5)
    def test_open_mouth_is_not_a_wall(self):
        from bridge.strategy.strategy import legal_contact_point
        f=field();r=f.allies[f.gk_id]
        self.assertTrue(legal_contact_point(f,r,aux.Point(-2212,-196)))
        self.assertFalse(legal_contact_point(f,r,aux.Point(-2330,-371)))
    def test_kick_power_budgets_chassis_speed(self):
        f=field();f.ball._pos=aux.Point(0,0);r=f.allies[1];r._pos=aux.Point(-110,0);r._angle=0;r._vel=aux.Point(900,0)
        v=ActionValues();GroundKick(aux.Point(2250,0)).process(ActionDomain(f,const.State.RUN,True,r),v)
        self.assertEqual(v.auto_kick,0)
        self.assertLessEqual(v.vel.mag(),250)

    def test_stationary_contact_fires_with_ball_speed_budget(self):
        f=field();f.ball._pos=aux.Point(0,0);r=f.allies[1]
        r._pos=aux.Point(-110,0);r._angle=0;r._vel=aux.Point(0,0)
        v=ActionValues();GroundKick(aux.Point(2250,0)).process(ActionDomain(f,const.State.RUN,True,r),v)
        self.assertEqual(v.auto_kick,1);self.assertLessEqual(v.vel.mag(),80)
        self.assertLessEqual(v.kicker_voltage*400,2900)

    def test_near_aligned_keeper_advances_instead_of_orbiting(self):
        from bridge.strategy.strategy import kick_direction
        f=field();f.ball._pos=aux.Point(-2199.42,-380.4)
        r=f.allies[f.gk_id];r._pos=aux.Point(-2252.86,-204.75);r._angle=-1.163
        direction=kick_direction(f,r,aux.Point(600,-900))
        v=ActionValues();GroundKick(aux.Point(600,-900)).process(ActionDomain(f,const.State.RUN,True,r),v)
        delta=r.get_pos()-f.ball.get_pos();normal=aux.Point(-direction.y,direction.x)
        lateral=delta.x*normal.x+delta.y*normal.y
        self.assertLess((v.vel.x*normal.x+v.vel.y*normal.y)*lateral,0)
        from bridge.strategy.strategy import legal_contact_point
        self.assertTrue(legal_contact_point(f,r,f.ball.get_pos()-direction*110))

    def test_incoming_transverse_ball_is_included_in_kick_budget(self):
        from math import hypot
        f=field();f.ball._pos=aux.Point(0,0);f.ball._vel=aux.Point(-1000,2000)
        r=f.allies[1];r._pos=aux.Point(-110,0);r._angle=0;r._vel=aux.Point(0,0)
        v=ActionValues();GroundKick(aux.Point(2250,0),precise=True).process(ActionDomain(f,const.State.RUN,True,r),v)
        self.assertEqual(v.auto_kick,1)
        self.assertLessEqual(hypot(v.kicker_voltage*400+200,2000),2900)

if __name__=='__main__':unittest.main()
