import unittest
from unittest.mock import patch
from bridge.auxiliary import aux
from bridge import const
from bridge.strategy.tactics import combination_point,PassPlan,MAX_PASS_LENGTH,ball_arrival
from bridge.strategy.strategy import Strategy,GroundKick
from test_match import field

class CombinationTests(unittest.TestCase):
    def setup_field(self):
        f=field();f.ball._pos=aux.Point(200,0)
        f.allies[1]._pos=aux.Point(30,0);f.allies[2]._pos=aux.Point(650,700)
        for e in f.enemies[:3]:e._pos=aux.Point(1000,-1200)
        return f
    def test_open_direct_shot_is_not_replaced_by_pass(self):
        f=self.setup_field()
        with patch('bridge.strategy.tactics.shot_window',return_value=(aux.Point(2250,200),450)):
            self.assertIsNone(combination_point(f,f.allies[2],450))
    def test_a_pass_to_a_blocked_future_shot_is_rejected(self):
        f=self.setup_field()
        with patch('bridge.strategy.tactics.shot_window',return_value=(aux.Point(2250,0),100)):
            self.assertIsNone(combination_point(f,f.allies[2],100))
    def test_first_pass_is_reachable_and_has_a_future_shot(self):
        f=self.setup_field();choice=combination_point(f,f.allies[2],100)
        self.assertIsNotNone(choice)
        point,lead,target,clearance=choice
        self.assertLessEqual(aux.dist(f.ball.get_pos(),point),MAX_PASS_LENGTH)
        self.assertLess(ball_arrival(aux.dist(f.ball.get_pos(),point)),float('inf'))
        self.assertEqual(target.x,2250);self.assertGreaterEqual(clearance,165)
    def test_opponent_running_into_pass_lane_prevents_combo(self):
        f=self.setup_field()
        with patch('bridge.strategy.tactics.lane_margin',return_value=100):
            self.assertIsNone(combination_point(f,f.allies[2],100))
    def test_reception_recomputes_goal_and_locks_receiver(self):
        f=self.setup_field();f.ball._pos=aux.Point(650,700)
        f.allies[2]._pos=aux.Point(650,795);f.allies[1]._pos=aux.Point(620,680)
        s=Strategy();s.pass_plan=PassPlan(1,2,aux.Point(650,700),aux.Point(200,0),0,finish_target=aux.Point(2250,-300))
        s.pass_plan.launched=1;s.pass_plan.contacts=1
        f.enemies[0]._pos=aux.Point(2050,-300)
        actions=s.process(f)
        self.assertEqual(s.pass_events['received'],1);self.assertEqual(s.attacker,2)
        self.assertEqual(s.finish_receiver,2);self.assertIsInstance(actions[2],GroundKick)
        self.assertNotEqual(actions[2].target.y,-300)
        # The sender is a little nearer, but must not steal the completion.
        s.process(f);self.assertEqual(s.attacker,2)
    def test_completion_shot_is_counted_only_after_ball_moves(self):
        f=self.setup_field();s=Strategy();s.finish_receiver=2;s.finish_until=1e20
        s.finish_origin=aux.Point(200,0);s.finish_aim=aux.Point(2250,0)
        f.allies[2]._pos=aux.Point(200,95)
        s.process(f);self.assertEqual(s.pass_events['shots'],0)
        f.ball._pos=aux.Point(500,0);f.ball._vel=aux.Point(2000,0)
        s.process(f);self.assertEqual(s.pass_events['shots'],1)
        s.process(f);self.assertEqual(s.pass_events['shots'],1)

    def test_combination_mirrors_for_both_team_colors(self):
        blue=self.setup_field();yellow=field(const.Color.YELLOW)
        yellow.ball._pos=aux.Point(-blue.ball.get_pos().x,blue.ball.get_pos().y)
        for original,mirrored in ((blue.allies,yellow.allies),(blue.enemies,yellow.enemies)):
            for a,b in zip(original[:3],mirrored[:3]):b._pos=aux.Point(-a.get_pos().x,a.get_pos().y)
        first=combination_point(blue,blue.allies[2],100)
        second=combination_point(yellow,yellow.allies[2],100)
        self.assertIsNotNone(first);self.assertIsNotNone(second)
        self.assertAlmostEqual(first[0].x,-second[0].x)
        self.assertAlmostEqual(first[0].y,second[0].y)

    def test_stop_cancels_completion_owner(self):
        f=self.setup_field();s=Strategy();s.finish_receiver=2;s.finish_until=1e20
        f.game_state=const.State.STOP;s.process(f)
        self.assertIsNone(s.finish_receiver)
