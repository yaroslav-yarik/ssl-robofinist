import unittest,hashlib
from math import pi
from pathlib import Path
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.pressure import shot_threat
from bridge.strategy.strategy import GroundKick,create_strategy
from bridge.router.actions.action import ActionDomain,ActionValues
from test_match import field

class PressureTests(unittest.TestCase):
    def test_near_aligned_threat_high_far_or_sideways_low(self):
        f=field();e=f.enemies[1];e._angle=pi
        f.ball._pos=aux.Point(-700,0);e._pos=aux.Point(-600,0)
        near=shot_threat(f,e);self.assertGreater(near.score,.6)
        f.ball._pos=aux.Point(1100,0);e._pos=aux.Point(1200,0)
        self.assertLess(shot_threat(f,e).score,.6)
        f.ball._pos=aux.Point(-700,0);e._pos=aux.Point(-600,0);e._angle=pi/2
        self.assertLess(shot_threat(f,e).score,.6)
    def test_side_angle_reduces_threat(self):
        f=field();e=f.enemies[1];f.ball._pos=aux.Point(-1600,0);e._pos=aux.Point(-1500,0);e._angle=pi
        center=shot_threat(f,e)
        f.ball._pos=aux.Point(-2050,1300);e._pos=aux.Point(-2000,1350);e._angle=(f.ally_goal.center-f.ball.get_pos()).arg()
        side=shot_threat(f,e);self.assertLess(side.opening,center.opening);self.assertLess(side.score,center.score)
    def test_goal_bound_motion_has_high_priority_without_close_enemy(self):
        f=field();f.ball._pos=aux.Point(-800,0);f.ball._vel=aux.Point(-1700,200)
        threat=shot_threat(f,None);self.assertGreater(threat.score,.8);self.assertNotEqual(threat.target.y,0)
    def test_mirrored_threat_same_score(self):
        a=field();b=field(const.Color.YELLOW)
        a.ball._pos=aux.Point(-700,100);b.ball._pos=aux.Point(700,100)
        a.enemies[1]._pos=aux.Point(-600,100);b.enemies[1]._pos=aux.Point(600,100)
        a.enemies[1]._angle=pi;b.enemies[1]._angle=0
        self.assertAlmostEqual(shot_threat(a,a.enemies[1]).score,shot_threat(b,b.enemies[1]).score)
    def test_blue_approach_faster_and_yellow_snapshot_unchanged(self):
        from bridge.strategy import strategy_game09
        f=field();f.ball._pos=aux.Point(0,0);r=f.allies[1];r._pos=aux.Point(-130,0);r._angle=0
        for e in f.enemies[:3]:e._pos=aux.Point(1000,1200)
        d=ActionDomain(f,f.game_state,True,r);fast=ActionValues();old=ActionValues()
        GroundKick(aux.Point(1500,0),rapid=True).behavior(d,fast)
        strategy_game09.GroundKick(aux.Point(1500,0)).behavior(d,old)
        self.assertGreater(fast.vel.mag(),old.vel.mag()*2)
        self.assertEqual(create_strategy('adaptive-old').__class__.__module__,'bridge.strategy.strategy_game09')
        self.assertEqual(hashlib.sha256(Path(strategy_game09.__file__).read_bytes()).hexdigest(),'76f83942225fbcfcb3baa6b8f882fd78875a0640aa2e1fb2231ea47d75ef24b9')
