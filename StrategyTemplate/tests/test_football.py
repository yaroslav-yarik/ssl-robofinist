import unittest
from time import time
from math import pi
from unittest.mock import patch
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.strategy import create_strategy, GroundKick
from bridge.strategy.football import FootballStrategy, FootballReceiveShot
from bridge.strategy.football_tactics import (FootballRoute, select_route, ready_eta,
    launch_delay, ball_arrival, plan_football, TimedFinishPlan, safety_margin)
from bridge.strategy.free_keeper import KeeperFieldView
from bridge.router.actions import Actions
from test_match import field
import test_game12


def closed():
    f=test_game12.Game12Tests().closed_field()
    f.allies[2]._pos=aux.Point(1460,-675);f.allies[2]._angle=1.09
    return f


def route(ids,total):
    return FootballRoute(ids,[aux.Point(0,0)]*len(ids),aux.Point(2250,0),100,total,1,'test')


class FootballTests(unittest.TestCase):
    def test_profile_is_separate(self):
        self.assertIsInstance(create_strategy('football'),FootballStrategy)
        self.assertNotIsInstance(create_strategy('attack-map'),FootballStrategy)
    def test_turn_is_included_even_at_target(self):
        f=field();r=f.allies[1];r._angle=0
        aligned=ready_eta(r,r.get_pos(),0)
        reverse=ready_eta(r,r.get_pos(),pi)
        self.assertGreater(reverse,aligned+.6)
    def test_late_receiver_delays_sender(self):
        f=field();f.allies[1]._pos=aux.Point(-120,0)
        f.allies[2]._pos=aux.Point(1000,0);f.allies[2]._angle=pi
        a=launch_delay(f.allies[1],f.allies[2],aux.Point(0,0),aux.Point(1000,0))
        f.allies[2]._pos=aux.Point(-1000,1000)
        b=launch_delay(f.allies[1],f.allies[2],aux.Point(0,0),aux.Point(1000,0))
        self.assertGreater(b,a+1)
    def test_centre_needs_time_gain(self):
        direct=route([1,2],1);relay=route([1,0,2],.9)
        self.assertIs(select_route([direct,relay]),direct)
        relay.shot_time=.7;self.assertIs(select_route([direct,relay]),relay)
    def test_relay_when_direct_is_impossible(self):
        r=route([1,0,2],2);self.assertIs(select_route([r]),r)
    def test_energy_limit_is_checked(self):
        self.assertEqual(ball_arrival(2250),float('inf'))
        self.assertLess(ball_arrival(1800),float('inf'))
    def test_real_map_selects_timed_pass_under_closed_goal(self):
        f=closed();s=FootballStrategy();s.process(f)
        self.assertIsNotNone(s.route);self.assertIsInstance(s.pass_plan,TimedFinishPlan)
        self.assertGreater(s.route.shot_time,0);self.assertGreaterEqual(s.route.safety,.2)
        self.assertIsNone(s.shot_run)
    def test_preparing_receiver_targets_body(self):
        f=closed();s=FootballStrategy();s.process(f);p=s.pass_plan
        receiver=next(b for b in f.active_allies(True) if b.r_id==p.receiver)
        geometry=FootballReceiveShot(p).geometry(f)
        if geometry:
            receiver._pos=geometry[0];receiver._angle=geometry[1].arg()
            p.update(f,f.active_allies(True),time())
            self.assertEqual(p.phase,'kick')
    def test_existing_goal_cover_has_positive_time_margin(self):
        f=closed();self.assertGreater(safety_margin(f,f.allies[0],ball=aux.Point(1350,-650)),.2)
    def test_unsafe_relay_does_not_pass_planner(self):
        f=closed()
        with patch('bridge.strategy.football_tactics.safety_margin',return_value=-1):
            r,_=plan_football(KeeperFieldView(f,-1),f.allies[1],f.allies[2])
        self.assertIsNone(r)
    def test_possession_loss_assigns_three_distinct_roles(self):
        f=field();f.ball._pos=aux.Point(0,0)
        f.allies[1]._pos=aux.Point(-110,0)
        f.allies[2]._pos=aux.Point(-300,500)
        s=FootballStrategy();s.transition(f,f.active_allies(True),time())
        self.assertEqual(s.owner,'ours')
        f.enemies[1]._pos=aux.Point(70,0);f.allies[1]._pos=aux.Point(-180,0)
        a=s.transition(f,f.active_allies(True),time())
        self.assertIsNotNone(a);self.assertEqual(len(s.roles),3)
        self.assertIn('transition-cover',s.roles.values())
        self.assertIn('cover-shadow',s.roles.values())
        self.assertEqual(sum(v in ('counterpress','delay-shot-line') for v in s.roles.values()),1)
    def test_pressure_window_expires_into_recovery(self):
        f=field();s=FootballStrategy();s.owner='theirs';s.loss_time=time()-.8
        s.transition(f,f.active_allies(True),time())
        self.assertEqual(s.transition_mode,'recover')
    def test_no_counterpress_without_safe_cover(self):
        f=field();s=FootballStrategy();s.owner='theirs';s.loss_time=time()
        with patch('bridge.strategy.football.safety_margin',return_value=-1):
            s.transition(f,f.active_allies(True),time())
        self.assertEqual(s.transition_mode,'recover')
    def test_halt_clears_transition(self):
        f=field();f.game_state=const.State.HALT;s=FootballStrategy();s.loss_time=time()
        a=s.process(f);self.assertIsNone(s.loss_time)
        self.assertTrue(all(isinstance(x,Actions.Stop) for x in a))
    def test_flight_remains_locked(self):
        f=closed();s=FootballStrategy();s.process(f);p=s.pass_plan;p.launched=time()
        with patch('bridge.strategy.football.plan_football') as planner,patch.object(p,'update',return_value='flight'):
            s.process(f)
        planner.assert_not_called()
    def test_both_colors_plan_in_enemy_half(self):
        for color in (const.Color.BLUE,const.Color.YELLOW):
            f=test_game12.Game12Tests().closed_field(color);sign=-f.polarity
            f.allies[2]._pos=aux.Point(sign*1460,-675);f.allies[2]._angle=1.09 if sign==1 else pi-1.09
            r,_=plan_football(KeeperFieldView(f,-1),f.allies[1],f.allies[2])
            self.assertIsNotNone(r)
            self.assertGreater(r.points[-1].x*sign,0)
