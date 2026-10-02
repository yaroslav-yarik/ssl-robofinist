import unittest
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.strategy import create_strategy
from bridge.router.actions import Actions
from test_match import field

class GoalCoverTests(unittest.TestCase):
    def test_nearest_enemy_radius_both_polarities(self):
        for color in (const.Color.BLUE,const.Color.YELLOW):
            f=field(color);sign=-f.polarity;goal=f.ally_goal.center
            f.ball._pos=aux.Point(sign*900,100)
            f.enemies[1]._pos=goal+aux.Point(sign*1200,0)
            s=create_strategy('adaptive-free');a=s.process(f)
            self.assertAlmostEqual(s.safety_radius,800)
            self.assertIsNotNone(s.safety_id)
            point=a[s.safety_id].movement.target_pos
            self.assertLessEqual(aux.dist(point,goal),800)
            self.assertEqual(a[s.safety_id].keeper_id,s.safety_id)
    def test_pass_participants_preserved_and_role_transfers(self):
        from types import SimpleNamespace
        f=field();s=create_strategy('adaptive-free')
        actions=[Actions.Stop() for _ in range(const.TEAM_ROBOTS_MAX_COUNT)]
        s.attacker=1;s.pass_plan=SimpleNamespace(sender=1,receiver=0)
        original=list(actions);s.protect_goal(f,actions)
        self.assertEqual(s.safety_id,2)
        self.assertIs(actions[0],original[0]);self.assertIs(actions[1],original[1])
        # The old cover can receive the next pass; another robot covers instead.
        s.pass_plan=SimpleNamespace(sender=1,receiver=2)
        s.protect_goal(f,actions);self.assertEqual(s.safety_id,0)
    def test_close_enemy_pulls_cover_deeper_and_halt_stops(self):
        f=field();s=create_strategy('adaptive-free');f.ball._pos=aux.Point(900,100)
        s.process(f);old=s.safety_radius
        f.enemies[1]._pos=f.ally_goal.center+aux.Point(600,0)
        a=s.process(f);self.assertLess(s.safety_radius,old)
        self.assertLessEqual(aux.dist(a[s.safety_id].movement.target_pos,f.ally_goal.center),400)
        f.game_state=const.State.HALT;a=s.process(f)
        self.assertIsNone(s.safety_id);self.assertTrue(all(isinstance(x,Actions.Stop) for x in a))
