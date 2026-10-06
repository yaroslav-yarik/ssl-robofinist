import unittest
from command_gate import stopped
from vision_recovery import VisionRecovery

class RecoveryTests(unittest.TestCase):
    def setUp(self):self.r=VisionRecovery((5,6,7));self.poses={i:(0,0,0) for i in (5,6,7)}
    def desired(self):return {i:stopped(i) for i in (5,6,7)}
    def test_ball_loss_shoots_only_last_handler_then_reverses_then_stops(self):
        d=self.desired();d[6]['kicker_setting']=6
        self.r.apply(0,self.poses,True,6,d)
        a=self.r.apply(6,self.poses,False,None,self.desired())
        self.assertTrue(a[6]['auto_kick_forward'])
        self.assertFalse(a[5]['auto_kick_forward']);self.assertFalse(a[7]['auto_kick_forward'])
        a=self.r.apply(7.01,self.poses,False,None,self.desired())
        self.assertEqual(a[6]['forward_vel'],-200);self.assertFalse(a[6]['auto_kick_forward'])
        a=self.r.apply(7.52,self.poses,False,None,self.desired())
        self.assertEqual(a[6]['forward_vel'],0)
        self.assertFalse(self.r.jobs)
        self.r.apply(20,self.poses,False,None,self.desired());self.assertFalse(self.r.jobs)
    def test_ball_loss_charges_if_not_precharged(self):
        self.r.apply(0,self.poses,True,7,self.desired())
        a=self.r.apply(1,self.poses,False,None,self.desired());self.assertEqual(a[7]['kicker_setting'],6);self.assertFalse(a[7]['auto_kick_forward'])
        a=self.r.apply(6.01,self.poses,False,None,self.desired());self.assertTrue(a[7]['auto_kick_forward'])
    def test_missing_robot_reverses_opposite_last_local_velocity_once(self):
        d=self.desired();d[6].update(forward_vel=300,left_vel=400)
        self.r.apply(0,self.poses,True,None,d)
        poses={5:self.poses[5],7:self.poses[7]}
        a=self.r.apply(1,poses,True,None,self.desired())
        self.assertEqual((a[6]['forward_vel'],a[6]['left_vel']),(-120,-160))
        self.assertEqual((a[6]['kicker_setting'],a[6]['auto_kick_forward'],a[6]['dribbler_setting']),(0,False,0))
        a=self.r.apply(1.51,poses,True,None,self.desired());self.assertEqual(a[6]['forward_vel'],0)
        self.r.apply(4,poses,True,None,self.desired());self.assertFalse(self.r.jobs)
    def test_missing_robot_cancels_ball_kick_and_prioritizes_blind_retreat(self):
        d=self.desired();d[6].update(forward_vel=100,kicker_setting=6)
        self.r.apply(0,self.poses,True,6,d)
        self.r.apply(6,self.poses,False,None,self.desired())
        poses={5:self.poses[5],7:self.poses[7]}
        a=self.r.apply(6.1,poses,False,None,self.desired());self.assertFalse(a[6]['auto_kick_forward']);self.assertEqual(a[6]['forward_vel'],-200)
    def test_robot_never_seen_or_without_movement_does_not_blindly_move(self):
        a=self.r.apply(1,{},False,None,self.desired())
        self.assertTrue(all(c['forward_vel']==0 for c in a.values()))
        self.r.apply(2,self.poses,False,None,self.desired());a=self.r.apply(3,{},False,None,self.desired())
        self.assertTrue(all(c['forward_vel']==0 for c in a.values()))

if __name__=='__main__':unittest.main()
