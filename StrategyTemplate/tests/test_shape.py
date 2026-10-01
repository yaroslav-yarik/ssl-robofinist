import unittest
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.strategy import Strategy,GroundKick,KeeperTrack,BlockShot
from bridge.strategy.tactics import defender_point,PassPlan,MAX_PASS_LENGTH
from bridge.router.actions.action import ActionDomain,ActionValues
from test_match import field

class ShapeTests(unittest.TestCase):
    def test_keeper_reacts_to_trajectory_not_current_ball_y(self):
        for color,sign in [(const.Color.BLUE,1),(const.Color.YELLOW,-1)]:
            f=field(color);f.ball._pos=aux.Point(sign*500,-400);f.ball._vel=aux.Point(-sign*2000,400)
            s=Strategy();actions=s.process(f);a=actions[f.gk_id]
            self.assertIsInstance(a,KeeperTrack)
            self.assertGreater(a.target_pos.y,0)
            self.assertFalse(s.keeper_claim)
            v=ActionValues();a.process(ActionDomain(f,const.State.RUN,True,f.allies[f.gk_id]),v)
            self.assertGreater(v.vel.y,0)
            self.assertEqual(a.use_behavior_of(ActionDomain(f,const.State.RUN,True,f.allies[f.gk_id]),v),[])

    def test_slow_ball_keeper_lines_up_without_old_point_three_factor(self):
        f=field();f.ball._pos=aux.Point(0,350)
        a=Strategy().process(f)[f.gk_id]
        self.assertAlmostEqual(a.target_pos.y,350)

    def test_orbit_is_tangent_without_large_retreat(self):
        f=field();f.ball._pos=aux.Point(0,0);r=f.allies[1];r._pos=aux.Point(130,0)
        for e in f.enemies[:3]:e._pos=aux.Point(1000,-1200)
        v=ActionValues();GroundKick(aux.Point(2250,0),precise=True,orbit=True).behavior(ActionDomain(f,const.State.RUN,True,r),v)
        self.assertGreater(abs(v.vel.y),500);self.assertLess(abs(v.vel.x),50)
        self.assertAlmostEqual(abs(v.angle),3.141592653589793)
        self.assertEqual(v.auto_kick,0)

    def test_embedded_ball_still_holds_safely(self):
        f=field();f.ball._pos=aux.Point(0,0);r=f.allies[1];r._pos=aux.Point(60,0)
        v=ActionValues();GroundKick(aux.Point(2250,0),orbit=True).behavior(ActionDomain(f,const.State.RUN,True,r),v)
        self.assertEqual(v.vel.mag(),0)

    def test_contest_attacker_blocks_own_goal_line(self):
        f=field();f.ball._pos=aux.Point(0,0)
        f.allies[1]._pos=aux.Point(160,50);f.allies[2]._pos=aux.Point(-800,400)
        f.enemies[1]._pos=aux.Point(120,-50)
        s=Strategy();a=s.process(f)
        self.assertEqual(s.phase,'contest-block');self.assertIsInstance(a[s.attacker],BlockShot)
        self.assertLess(a[s.attacker].target_pos.x,0)
        self.assertAlmostEqual(a[s.attacker].target_pos.y,0)

    def test_pass_over_half_field_is_aborted(self):
        f=field();f.ball._pos=aux.Point(-1000,0)
        p=PassPlan(1,2,aux.Point(1500,0),f.ball.get_pos(),0)
        self.assertEqual(MAX_PASS_LENGTH,2250)
        self.assertEqual(p.update(f,f.allies[1:3],.1),'abort')

    def test_defender_is_behind_attack_and_roles_swap(self):
        f=field();f.ball._pos=aux.Point(400,300)
        for e in f.enemies[:3]:e._pos=aux.Point(1200,-1100)
        f.allies[1]._pos=aux.Point(250,300);f.allies[2]._pos=aux.Point(-800,300)
        s=Strategy();a=s.process(f)
        self.assertEqual(s.roles,{0:'keeper',1:'attacker',2:'defender'})
        point=a[2].target_pos;self.assertLess(point.x,f.ball.get_pos().x)
        self.assertLessEqual(abs(point.y),500)
        f.allies[1]._pos=aux.Point(-800,300);f.allies[2]._pos=aux.Point(250,300)
        s.process(f);self.assertEqual(s.roles,{0:'keeper',1:'defender',2:'attacker'})

    def test_baseline_retains_old_action_and_formation(self):
        f=field();a=Strategy('baseline').process(f)
        self.assertNotIsInstance(a[f.gk_id],KeeperTrack)
        self.assertFalse(any(getattr(v,'orbit',False) for v in a))

    def test_orbit_preserves_selected_shot_not_incidental_contact_angle(self):
        f=field();f.ball._pos=aux.Point(0,0);r=f.allies[1];r._pos=aux.Point(-100,-60)
        action=GroundKick(aux.Point(2250,0),orbit=True)
        direction=action.direction(f,r)
        self.assertGreater(direction.x,.999)
        self.assertAlmostEqual(direction.y,0)

    def test_penalty_cover_keeps_two_distinct_longitudinal_positions(self):
        for color,sign in [(const.Color.BLUE,1),(const.Color.YELLOW,-1)]:
            for x in (-2200,2200):
                f=field(color);f.ball._pos=aux.Point(x,100)
                s=Strategy();actions=s.process(f)
                attacker=next(i for i,role in s.roles.items() if role=='attacker')
                defender=next(i for i,role in s.roles.items() if role=='defender')
                gap=(actions[attacker].target_pos.x-actions[defender].target_pos.x)*sign
                self.assertGreaterEqual(gap,350)

    def test_defender_stays_in_own_half_even_when_ball_is_forward(self):
        for color,sign in [(const.Color.BLUE,1),(const.Color.YELLOW,-1)]:
            f=field(color);f.ball._pos=aux.Point(sign*1400,300)
            self.assertLessEqual(defender_point(f).x*sign,-650)

    def test_recovering_deep_ball_keeps_other_player_forward(self):
        for color,sign in [(const.Color.BLUE,1),(const.Color.YELLOW,-1)]:
            f=field(color);f.ball._pos=aux.Point(-sign*1050,100)
            for e in f.enemies[:3]:e._pos=aux.Point(sign*1000,-1200)
            f.allies[1]._pos=aux.Point(-sign*900,100);f.allies[2]._pos=aux.Point(sign*800,100)
            s=Strategy();s.pass_cooldown=1e20;actions=s.process(f)
            self.assertEqual(s.roles[1],'defender');self.assertEqual(s.roles[2],'attacker')
            self.assertGreaterEqual(actions[2].target_pos.x*sign,650)

    def test_keeper_cover_spreads_roles_across_halves(self):
        f=field();f.ball._pos=aux.Point(-2200,100)
        s=Strategy();actions=s.process(f)
        attacker=next(i for i,role in s.roles.items() if role=='attacker')
        defender=next(i for i,role in s.roles.items() if role=='defender')
        self.assertGreaterEqual(actions[attacker].target_pos.x,650)
        self.assertLessEqual(actions[defender].target_pos.x,-650)
