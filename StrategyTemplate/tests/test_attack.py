import unittest
from unittest.mock import patch
from time import time
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.pressure import shot_opportunity
from bridge.strategy.strategy import Strategy,GroundKick,create_strategy
from bridge.strategy.tactics import PassPlan
from test_match import field

class AttackTests(unittest.TestCase):
    def setup_field(self,color=const.Color.BLUE,x=1000,y=100):
        f=field(color);sign=-f.polarity
        f.ball._pos=aux.Point(sign*x,y)
        f.allies[1]._pos=aux.Point(sign*(x-150),y)
        f.allies[2]._pos=aux.Point(sign*200,-900)
        f.enemies[1]._pos=aux.Point(-sign*500,1000)
        f.enemies[2]._pos=aux.Point(-sign*500,-1000)
        return f
    def test_last_third_boundary_and_mirror(self):
        for color in (const.Color.BLUE,const.Color.YELLOW):
            self.assertFalse(shot_opportunity(self.setup_field(color,749)).close_zone)
            for x in (750,1125,1500):self.assertTrue(shot_opportunity(self.setup_field(color,x)).close_zone)
    def test_close_shot_does_not_plan_pass_even_with_low_score(self):
        for color in (const.Color.BLUE,const.Color.YELLOW):
            f=self.setup_field(color);sign=-f.polarity
            f.enemies[1]._pos=aux.Point(sign*1200,100)
            s=Strategy()
            with patch('bridge.strategy.strategy.combination_point',side_effect=AssertionError('close pass')):
                actions=s.process(f)
            self.assertEqual(s.phase,'close-goal-shot');self.assertEqual(s.decision,'shoot')
            self.assertIsNone(s.pass_plan);kick=actions[s.attacker]
            self.assertIsInstance(kick,GroundKick);self.assertEqual(kick.target.x,f.enemy_goal.center.x)
            self.assertLessEqual(abs(kick.target.y),300)
    def test_pending_pass_cancelled_but_launched_pass_received_first(self):
        f=self.setup_field();s=Strategy();now=time()
        s.pass_plan=PassPlan(1,2,aux.Point(1400,-500),f.ball.get_pos(),now)
        s.process(f);self.assertIsNone(s.pass_plan);self.assertEqual(s.pass_events['aborted'],1)
        s=Strategy();plan=PassPlan(1,2,aux.Point(1400,-500),aux.Point(500,100),now)
        plan.launched=now;plan.phase='flight';s.pass_plan=plan
        s.process(f);self.assertIs(s.pass_plan,plan);self.assertEqual(s.decision,'pass')
        f.ball._pos=aux.Point(1200,-200);s.process(f)
        f.ball._pos=plan.point;f.allies[2]._pos=plan.point+aux.Point(100,0)
        s.process(f);s.process(f)
        self.assertEqual(s.pass_events['received'],1);self.assertEqual(s.phase,'close-goal-shot')
    def test_blockers_reduce_score_and_keeper_changes_target(self):
        f=self.setup_field();f.enemies[0]._pos=aux.Point(2050,900)
        clear=shot_opportunity(f)
        f.enemies[0]._pos=aux.Point(2050,-200)
        guarded=shot_opportunity(f)
        self.assertGreater(guarded.target.y,0)
        f.enemies[1]._pos=aux.Point(1400,0);f.enemies[2]._pos=aux.Point(1600,220)
        self.assertLess(shot_opportunity(f).score,clear.score)
        self.assertLess(shot_opportunity(self.setup_field(x=1500,y=1200)).opening,clear.opening)
    def test_old_yellow_has_no_new_attack_priority(self):
        s=create_strategy('adaptive-old');self.assertFalse(hasattr(s,'shot_opportunity'))
