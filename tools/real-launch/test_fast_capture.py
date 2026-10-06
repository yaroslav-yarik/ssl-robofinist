import math,unittest
from fast_capture import pickup_velocity,ContactStop
from baseline_3v3 import velocity_step,angular_command

class CaptureTests(unittest.TestCase):
    def test_aligned_pickup_is_quick_in_both_directions(self):
        self.assertEqual(pickup_velocity((0,0,0),(120,0),0),(240.,0.))
        v=pickup_velocity((0,0,math.pi),(-120,0),math.pi)
        self.assertAlmostEqual(v[0],-240.)
        self.assertEqual(pickup_velocity((0,0,0),(300,0),0),(700.,0.))
    def test_no_boost_when_misaligned_contact_or_robot_ahead(self):
        self.assertIsNone(pickup_velocity((0,0,0),(120,40),0))
        self.assertIsNone(pickup_velocity((0,0,.3),(120,0),0))
        self.assertIsNone(pickup_velocity((0,0,0),(80,0),0))
        self.assertEqual(pickup_velocity((0,0,0),(200,0),0,[(180,0)]),(0.,0.))

class ContactBrakeTests(unittest.TestCase):
    def test_contact_stops_previous_fast_command_and_camera_jitter(self):
        brake=ContactStop()
        previous=velocity_step((0.,0.),(1500.,0.),.02,limit=1500)
        self.assertGreater(previous[0],1400)
        for ball in ((85,0),(100,4),(94,-3),(89,2)):
            self.assertEqual(brake.apply(3,(0,0,0),ball,(200.,0.),previous),(0.,0.))
        self.assertIn(3,brake.held)

    def test_approach_envelope_is_applied_after_slew(self):
        brake=ContactStop()
        self.assertEqual(brake.apply(3,(0,0,0),(120,0),(240,0),(1400,0)),(240.,0.))
        self.assertEqual(brake.apply(3,(0,0,0),(300,0),(0,0),(1400,0)),(0.,0.))
        v=brake.apply(4,(0,0,math.pi),(-120,0),(-240,0),(-1400,0))
        self.assertAlmostEqual(v[0],-240.)

    def test_shot_role_change_and_wall_action_release_hold(self):
        brake=ContactStop();brake.apply(3,(0,0,0),(85,0),(0,0),(0,0))
        self.assertEqual(brake.apply(3,(0,0,0),(400,0),(700,0),(700,0)),(700,0))
        self.assertNotIn(3,brake.held)
        brake.apply(3,(0,0,0),(85,0),(0,0),(0,0))
        self.assertEqual(brake.apply(3,(0,0,0),(110,0),(-250,0),(-250,0),enabled=False),(-250,0))
        self.assertNotIn(3,brake.held)

    def test_side_ball_keeps_orbit_available(self):
        brake=ContactStop()
        self.assertEqual(brake.apply(3,(0,0,0),(20,105),(0,200),(0,200)),(0,200))
        self.assertEqual(brake.held,{})

    def test_robot_feeds_through_old_contact_distance(self):
        brake=ContactStop()
        self.assertEqual(brake.apply(3,(0,0,0),(110,0),(180,0),(180,0)),(180,0))
        self.assertEqual(brake.held,{})

    def test_misaligned_near_contact_can_retreat_instead_of_freezing(self):
        brake=ContactStop()
        self.assertEqual(brake.apply(3,(0,0,0),(84,30),(-300,-100),(-300,-100)),(-300,-100))
        self.assertEqual(brake.held,{})
        self.assertEqual(brake.apply(3,(0,0,0),(84,30),(-300,-100),(300,100)),(0.,0.))

    def test_carry_turn_limit_applies_after_multiplier(self):
        self.assertEqual(angular_command(2.,1.2,.6),.6)
        self.assertEqual(angular_command(-2.,1.2,.6),-.6)
        self.assertEqual(angular_command(2.,1.2),2.4)

if __name__=='__main__':unittest.main()
