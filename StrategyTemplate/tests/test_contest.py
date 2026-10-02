import unittest
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.strategy import Strategy,GroundKick,BlockShot
from test_match import field

class ContestTests(unittest.TestCase):
    def test_equal_distance_free_ball_is_played_by_both_colors(self):
        for color in (const.Color.BLUE,const.Color.YELLOW):
            f=field(color);f.ball._pos=aux.Point(0,0)
            f.allies[1]._pos=aux.Point(-140,-140);f.enemies[1]._pos=aux.Point(140,140)
            f.allies[2]._pos=aux.Point(-900,1000);f.enemies[2]._pos=aux.Point(900,-1000)
            s=Strategy();actions=s.process(f)
            self.assertEqual(s.phase,'contest-play')
            self.assertIsInstance(actions[s.attacker],GroundKick)
            self.assertTrue(actions[s.attacker].allow_kick);self.assertIsNone(s.pass_plan)
    def test_closer_enemy_in_contact_can_trigger_defensive_block(self):
        f=field();f.ball._pos=aux.Point(0,0)
        f.allies[1]._pos=aux.Point(250,140);f.enemies[1]._pos=aux.Point(90,0)
        s=Strategy();actions=s.process(f)
        self.assertEqual(s.phase,'contest-block');self.assertIsInstance(actions[s.attacker],BlockShot)
