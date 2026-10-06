import math,unittest
from formation import targets,command

class FormationTests(unittest.TestCase):
    def test_mirrored_targets_and_wait_with_actuators_off(self):
        for attack in (1,-1):
            destinations=targets((1,3,4),attack)
            self.assertEqual(destinations[1],(-1900*attack,0))
            for rid,(x,y) in destinations.items():
                cmd,ready=command(rid,(x,y,0 if attack==1 else math.pi),(x,y),attack)
                self.assertTrue(ready)
                for key in ('forward_vel','left_vel','angular_vel','kicker_setting','dribbler_setting','auto_kick_forward','kick_forward'):
                    self.assertEqual(cmd[key],0)
    def test_yields_to_robot_ahead_and_limits_speed(self):
        cmd,ready=command(3,(0,0,0),(1000,0),1)
        self.assertEqual(cmd['forward_vel'],600)
        blocked,_=command(3,(0,0,0),(1000,0),1,[(180,0)])
        self.assertEqual(blocked['forward_vel'],0)
        self.assertFalse(ready)

if __name__=='__main__':unittest.main()
