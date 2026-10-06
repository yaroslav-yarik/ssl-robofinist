import math
import unittest
from ball_drill import held, shoot_ready, ball_local, bypass, valid_ball_candidate

class BallTests(unittest.TestCase):
    def test_reject_ball_outside_field_and_impossible_jump(self):
        self.assertFalse(valid_ball_candidate((44,223,10),(-2470,422),10.025))
        self.assertFalse(valid_ball_candidate((44,223,10),(-1000,422),10.025))
        self.assertTrue(valid_ball_candidate((44,223,10),(65,222),10.025))
        self.assertFalse(valid_ball_candidate(None,(float('nan'),0),10))
    def test_front_capture_and_orientation(self):
        self.assertTrue(held((0,0,0),(100,0)))
        self.assertTrue(held((0,0,math.pi/2),(0,100)))
        self.assertFalse(held((0,0,0),(-100,0)))
        self.assertFalse(held((0,0,0),(100,100)))
    def test_no_shot_away_from_center_or_wrong_direction(self):
        self.assertTrue(shoot_ready((0,0,0),(100,0)))
        self.assertFalse(shoot_ready((200,0,0),(300,0)))
        self.assertFalse(shoot_ready((0,0,math.pi),(-100,0)))
        self.assertFalse(shoot_ready((0,0,0),(200,0)))
    def test_bypass_progress_from_front_of_ball(self):
        first=bypass((500,0,0),(0,0),(-260,0))
        self.assertEqual(first,(300,350))
        second=bypass((*first,0),(0,0),(-260,0))
        self.assertEqual(second,(-280,350))
        self.assertEqual(bypass((*second,0),(0,0),(-260,0)),(-260,0))
    def test_bypass_stays_away_from_board(self):
        self.assertLess(abs(bypass((500,1100,0),(0,1100),(-260,1100))[1]),1200)

if __name__=='__main__':unittest.main()
