import unittest
from bridge.auxiliary import aux
from bridge.strategy.trajectory import trace_motion,WALL_X,WALL_Y,project_ball
from test_match import field

class BoardTests(unittest.TestCase):
    def test_side_wall_reflects_and_loses_energy(self):
        _,point,velocity=list(trace_motion(aux.Point(0,WALL_Y-30),aux.Point(0,1000),.15,deceleration=0))[-1]
        self.assertLess(point.y,WALL_Y);self.assertLess(velocity.y,0)
        self.assertAlmostEqual(velocity.mag(),350)
    def test_end_wall_outside_goal_reflects(self):
        _,point,velocity=list(trace_motion(aux.Point(WALL_X-30,800),aux.Point(1000,0),.15,deceleration=0))[-1]
        self.assertLess(point.x,WALL_X);self.assertLess(velocity.x,0)
    def test_goal_does_not_return_as_wall_bounce(self):
        _,point,velocity=list(trace_motion(aux.Point(2200,0),aux.Point(1000,0),.5,deceleration=0))[-1]
        self.assertAlmostEqual(point.x,2272);self.assertGreater(velocity.x,0)
    def test_shot_projection_accounts_for_side_bounce(self):
        f=field();f.ball._pos=aux.Point(500,1300);f.ball._vel=aux.Point(-2000,1000)
        projection=project_ball(f,-2000)
        self.assertIsNotNone(projection)
        self.assertLess(projection[1],1479)
    def test_unboarded_mode_does_not_reflect(self):
        _,point,velocity=list(trace_motion(aux.Point(0,WALL_Y-30),aux.Point(0,1000),.15,boards=False,deceleration=0))[-1]
        self.assertGreater(point.y,WALL_Y);self.assertGreater(velocity.y,0)

    def test_boards_are_on_marked_lines_with_open_mouth(self):
        self.assertEqual(WALL_X,2228)
        self.assertEqual(WALL_Y,1478)
        from bridge.strategy.strategy import legal_contact_point
        f=field()
        self.assertFalse(legal_contact_point(f,f.allies[1],aux.Point(0,1420)))
        self.assertFalse(legal_contact_point(f,f.allies[0],aux.Point(2200,900)))
        self.assertTrue(legal_contact_point(f,f.allies[0],aux.Point(-2300,0)))
