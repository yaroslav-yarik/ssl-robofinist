import unittest
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.strategy import Strategy,wall_clear_target,kick_direction,legal_contact_point,GroundKick
from bridge.strategy.trajectory import trace_motion
from test_match import field

class WallClearTests(unittest.TestCase):
    def test_side_and_all_corners_reachable_and_rebound_inward(self):
        for color in (const.Color.BLUE,const.Color.YELLOW):
            for profile in ('adaptive','baseline'):
                for x,y in ((800,1470),(-800,-1470),(2210,1470),(-2210,1470),(2210,-1470),(-2210,-1470),(2228.5,1478.5),(-2228.5,-1478.5)):
                    f=field(color);f.ball._pos=aux.Point(x,y)
                    b=f.allies[1];target=wall_clear_target(f)
                    d=kick_direction(f,b,target,bank=True)
                    self.assertIsNotNone(d,(color,profile,x,y))
                    self.assertTrue(legal_contact_point(f,b,f.ball.get_pos()-d*175))
                    b._pos=f.ball.get_pos()-d*220
                    f.allies[2]._pos=aux.Point(0,0)
                    strategy=Strategy(profile);actions=strategy.process(f)
                    self.assertEqual(strategy.phase,'wall-clear')
                    self.assertIsInstance(actions[1],GroundKick);self.assertTrue(actions[1].bank)
                    end=list(trace_motion(f.ball.get_pos(),d*2400,.65))[-1][1]
                    self.assertLess(abs(end.y),1300)
                    if abs(x)>2100:self.assertLess(abs(end.x),2100)
    def test_central_or_fast_ball_keeps_normal_play(self):
        f=field();self.assertIsNone(wall_clear_target(f))
        f.ball._pos=aux.Point(0,1470);f.ball._vel=aux.Point(0,-1000)
        self.assertIsNone(wall_clear_target(f))
    def test_halt_does_not_clear_wall(self):
        f=field();f.ball._pos=aux.Point(2200,1470);f.game_state=const.State.HALT
        strategy=Strategy();strategy.process(f);self.assertEqual(strategy.phase,'halt')
