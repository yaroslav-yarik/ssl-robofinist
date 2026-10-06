import math
import unittest
from slow_drive import local_velocity, trajectory, ramp_velocity, phase_speed


class MotionTests(unittest.TestCase):
    def test_local_frame(self):
        f,l=local_velocity(1000,0,math.pi/2)
        self.assertAlmostEqual(f,0)
        self.assertAlmostEqual(l,-150)

    def test_bound_and_deceleration(self):
        self.assertAlmostEqual(math.hypot(*local_velocity(1000,1000,1)),150)
        self.assertAlmostEqual(math.hypot(*local_velocity(70,0,0)),49)

    def test_route_inside_field(self):
        route=trajectory(4500,3000)
        self.assertEqual(len([name for name,x,y in route if name.startswith('corner_')]),4)
        self.assertEqual(route[2][1:],route[6][1:])
        for name,x,y in route:
            self.assertLessEqual(abs(x),1950)
            self.assertLessEqual(abs(y),1200)

    def test_doubled_speed(self):
        self.assertAlmostEqual(math.hypot(*local_velocity(1000,1000,1,300)),300)

    def test_acceleration_bound(self):
        self.assertAlmostEqual(math.hypot(*ramp_velocity(2000,0,(0,0),.025,600,1000)),25)
        self.assertLessEqual(math.hypot(*ramp_velocity(2000,0,(0,0),1,600,1000)),50)

    def test_braking(self):
        velocity=ramp_velocity(45,0,(100,0),.025,600,1000)
        self.assertGreaterEqual(velocity[0],75)
        self.assertLess(velocity[0],100)

    def test_center_brake_profile(self):
        # Simulate 10% excess velocity and 80ms actuator lag across a 3900mm field run.
        x=1950.;v=0.;actual=0.;braking=False;cruise_x=[]
        for _ in range(500):
            if x<=0:braking=True
            v=phase_speed(v,.02,2000,2000,braking)
            if v==2000 and not braking:cruise_x.append(x)
            actual+=(v*1.1-actual)*.02/.08
            x-=actual*.02
            if braking and v==0:
                for _ in range(25):
                    actual+=(0-actual)*.02/.08;x-=actual*.02
                break
        self.assertTrue(cruise_x)
        self.assertLess(min(cruise_x),100)
        self.assertGreater(x,-1500)
        self.assertEqual(v,0)

    def test_braking_never_reverses(self):
        self.assertEqual(phase_speed(10,.05,2000,2000,True),0)


if __name__=='__main__':unittest.main()
