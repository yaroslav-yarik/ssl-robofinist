import unittest
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.formation import keeper_arc,flank_support
from bridge.strategy.strategy import Strategy,KeeperTrack,legal_contact_point
from test_match import field

class FlankTests(unittest.TestCase):
    def test_keeper_arc_rotates_with_ball_and_retreats_near_goal(self):
        f=field();f.ball._pos=aux.Point(-800,650);wide,_=keeper_arc(f)
        f.ball._pos=aux.Point(-2050,100);close,_=keeper_arc(f)
        self.assertGreater(wide.x,-1900);self.assertGreater(wide.y,100)
        self.assertLess(close.x,wide.x);self.assertGreater(close.x,-2250)
        self.assertTrue(legal_contact_point(f,f.allies[0],close))
    def test_keeper_reaches_board_on_both_sides_and_colors(self):
        for color,sign in ((const.Color.BLUE,1),(const.Color.YELLOW,-1)):
            for y in (-1320,1320):
                f=field(color);f.ball._pos=aux.Point(-sign*2000,y)
                p,incoming=keeper_arc(f)
                self.assertFalse(incoming);self.assertAlmostEqual(abs(p.y),1370)
                self.assertTrue(legal_contact_point(f,f.allies[0],p))
    def test_incoming_goal_threat_overrides_board_excursion(self):
        f=field();f.ball._pos=aux.Point(-1900,1300);f.ball._vel=aux.Point(-350,-1300)
        p,incoming=keeper_arc(f)
        self.assertTrue(incoming);self.assertLess(abs(p.y),650)
    def test_close_opponent_prevents_keeper_rushing_out(self):
        f=field();f.ball._pos=aux.Point(-2050,100)
        f.allies[0]._pos=aux.Point(-1700,0);f.enemies[1]._pos=aux.Point(-1900,100)
        s=Strategy();actions=s.process(f)
        self.assertFalse(s.keeper_claim);self.assertIsInstance(actions[0],KeeperTrack)
        self.assertLess(actions[0].target_pos.x,-1950)
    def test_partner_opens_opposite_flank(self):
        f=field();f.ball._pos=aux.Point(400,600);handler=f.allies[1];handler._pos=aux.Point(250,600)
        for e in f.enemies[:3]:e._pos=aux.Point(1400,-1200)
        p,role=flank_support(f,handler)
        self.assertEqual(role,'flank');self.assertLess(p.y,-700)
        self.assertLess(abs(p.x-f.ball.get_pos().x),500)
    def test_second_enemy_is_marked_from_goal_side_when_ball_lost(self):
        f=field();f.ball._pos=aux.Point(-300,300);handler=f.allies[1];handler._pos=aux.Point(100,600)
        f.enemies[1]._pos=aux.Point(-300,420);f.enemies[2]._pos=aux.Point(-1000,-700)
        p,role=flank_support(f,handler)
        self.assertEqual(role,'marker');self.assertLess(p.x,-1000)
        self.assertLess(aux.dist(p,f.enemies[2].get_pos()),300)

    def test_partner_does_not_swap_flanks_for_tiny_center_motion(self):
        f=field();f.ball._pos=aux.Point(300,0)
        for e in f.enemies[:3]:e._pos=aux.Point(1400,-1200)
        s=Strategy();handler=f.allies[1];handler._pos=aux.Point(100,100)
        a=s.cover(f,handler,f.allies[2]);handler._pos=aux.Point(100,-100)
        b=s.cover(f,handler,f.allies[2])
        self.assertEqual(a.target_pos.y,b.target_pos.y)

    def test_marking_excludes_enemy_keeper_with_different_id(self):
        f=field();f.enemy_gk_id=1;f.ball._pos=aux.Point(-300,300)
        f.enemies[1]._pos=aux.Point(-900,-700);f.enemies[0]._pos=aux.Point(-300,420);f.enemies[2]._pos=aux.Point(-1100,-700)
        f._active_enemies=f.enemies[:3];handler=f.allies[1];handler._pos=aux.Point(100,600)
        p,role=flank_support(f,handler)
        self.assertEqual(role,'marker');self.assertLess(p.x,-1100)
