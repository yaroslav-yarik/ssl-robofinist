import unittest
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.strategy import GroundKick,kick_direction,legal_contact_point
from bridge.router.actions.action import ActionDomain,ActionValues
from test_match import field


class ApproachTests(unittest.TestCase):
    def test_reported_corner_has_reachable_staging(self):
        f=field();f.ball._pos=aux.Point(-2086,-1068);b=f.allies[2]
        direction=kick_direction(f,b,aux.Point(1500,-1100))
        self.assertIsNotNone(direction)
        self.assertTrue(legal_contact_point(f,b,f.ball.get_pos()-direction*175))
        self.assertGreater(direction.x,.5)
    def test_close_side_contact_retreats_without_spinning(self):
        f=field();f.ball._pos=aux.Point(-2086,-1068);b=f.allies[1]
        b._pos=aux.Point(-2130,-1115);b._angle=.24
        values=ActionValues();GroundKick(aux.Point(2250,0)).behavior(ActionDomain(f,const.State.RUN,True,b),values)
        self.assertAlmostEqual(values.angle,b.get_angle())
        self.assertLess(values.vel.x,0);self.assertLess(values.vel.y,0)
        self.assertEqual(values.auto_kick,0)
    def test_wrong_side_goes_around_ball(self):
        f=field();f.ball._pos=aux.Point(0,0);b=f.allies[1];b._pos=aux.Point(120,0);b._angle=0
        values=ActionValues();GroundKick(aux.Point(2000,0)).behavior(ActionDomain(f,const.State.RUN,True,b),values)
        self.assertGreater(abs(values.vel.y),10)
        self.assertGreaterEqual(values.vel.x,0)
        self.assertEqual(values.auto_kick,0)
    def test_contact_does_not_invoke_tangent_router(self):
        f=field();f.ball._pos=aux.Point(0,0);b=f.allies[1];b._pos=aux.Point(-130,0);b._angle=0
        action=GroundKick(aux.Point(2000,0));d=ActionDomain(f,const.State.RUN,True,b)
        self.assertEqual(action.use_behavior_of(d,ActionValues()),[])
        values=ActionValues();action.behavior(d,values)
        self.assertGreater(values.vel.x,0);self.assertEqual(values.auto_kick,1)


class GoalWallTests(unittest.TestCase):
    def test_keeper_leaves_goal_mouth_before_turning(self):
        f=field();f.ball._pos=aux.Point(-2164,403);b=f.allies[f.gk_id]
        b._pos=aux.Point(-2340,310);b._angle=.23
        a=GroundKick(aux.Point(600,900));v=ActionValues();d=ActionDomain(f,const.State.RUN,True,b)
        self.assertEqual(a.use_behavior_of(d,v),[])
        a.behavior(d,v)
        self.assertGreater(v.vel.x,0);self.assertEqual(v.vel.y,0)
        self.assertAlmostEqual(v.angle,b.get_angle());self.assertEqual(v.auto_kick,0)
    def test_staging_does_not_cross_goal_wall(self):
        f=field();f.ball._pos=aux.Point(-2164,403);b=f.allies[f.gk_id]
        d=kick_direction(f,b,aux.Point(600,900))
        self.assertIsNotNone(d)
        self.assertTrue(legal_contact_point(f,b,f.ball.get_pos()-d*175))
        self.assertFalse(legal_contact_point(f,b,aux.Point(-2336,372)))

if __name__=='__main__':unittest.main()
