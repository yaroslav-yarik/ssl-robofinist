import math
import unittest
from auto_ball import Drill, approach_speed, pickup_pose, valid_field_ball, retained

class AutoTests(unittest.TestCase):
    def test_stale_robot_stops_all_actuators(self):
        d=Drill();d.state='CHARGE';d.captured=0
        a=d.step(2,(0,0,0,0),(100,0,2),[],(4500,3000))
        self.assertEqual(a['state'],'PAUSE')
        self.assertEqual((a['vx'],a['vy'],a['drib'],a['charge'],a['kick']),(0,0,0,0,False))
    def test_no_capture_assumption_before_contact(self):
        d=Drill();d.state='GRAB';d.at=1
        a=d.step(2,(0,0,0,2),(200,0,1),[],(4500,3000))
        self.assertEqual(a['state'],'PAUSE');self.assertFalse(a['kick'])
    def test_occlusion_after_contact_permits_carry(self):
        d=Drill();d.state='GRAB';d.at=1;d.contact=1;d.dribbler_level=12
        a=d.step(1.5,(0,0,0,1.5),(110,0,1.2),[],(4500,3000))
        self.assertIn(a['state'],('CARRY','SETTLE'));self.assertIsNotNone(d.captured)
    def test_estimate_expires_without_shot(self):
        d=Drill();d.state='CARRY';d.at=1;d.captured=1
        a=d.step(14,(500,0,0,14),None,[],(4500,3000))
        self.assertEqual(a['state'],'PAUSE');self.assertFalse(a['kick'])
    def test_charge_waits_and_one_pulse_then_cooldown(self):
        d=Drill();d.state='CHARGE';d.at=1;d.captured=0
        self.assertFalse(d.step(5.9,(0,0,0,5.9),None,[],(4500,3000))['kick'])
        self.assertTrue(d.step(6.01,(0,0,0,6.01),None,[],(4500,3000))['kick'])
        self.assertTrue(d.step(6.05,(0,0,0,6.05),None,[],(4500,3000))['kick'])
        a=d.step(6.13,(0,0,0,6.13),None,[],(4500,3000));self.assertFalse(a['kick']);self.assertEqual(d.cycles,1)
        self.assertFalse(d.step(7,(0,0,0,7),(100,0,7),[],(4500,3000))['kick'])
    def test_other_robot_does_not_block_requested_shot(self):
        d=Drill();d.state='CHARGE';d.at=1;d.captured=0
        a=d.step(6.01,(0,0,0,6.01),None,[(1200,0,0,6.01)],(4500,3000))
        self.assertTrue(a['kick']);self.assertEqual(a['state'],'PULSE')
    def test_board_ball_is_accepted_and_pickup_stays_on_field(self):
        for ball in [(151,1418),(-2210,0),(2200,1460),(-2200,-1460)]:
            self.assertTrue(valid_field_ball(None,ball,0))
            angle,target=pickup_pose(ball,105)
            self.assertLessEqual(abs(target[0]),2150)
            self.assertLessEqual(abs(target[1]),1400)
            actual=math.atan2(ball[1]-target[1],ball[0]-target[0])
            self.assertLess(abs(actual-angle),.1)
        self.assertFalse(valid_field_ball(None,(2400,0),0))
        self.assertFalse(valid_field_ball((0,0,1),(1500,1400),1.02))
    def test_board_ball_starts_cycle(self):
        d=Drill();d.step(1,(0,0,0,1),(151,1418,1),[],(4500,3000))
        a=d.step(1.5,(0,0,0,1.5),(151,1418,1.5),[],(4500,3000))
        self.assertEqual(a['state'],'ALIGN');self.assertIsNotNone(a['target'])
    def test_carry_keeps_pickup_orientation_until_center(self):
        d=Drill();d.state='CARRY';d.captured=1;d.at=1;d.last=1;d.pickup_angle=-1.
        a=d.step(1.02,(600,-1100,-1.,1.02),None,[],(4500,3000))
        self.assertEqual(a['state'],'CARRY');self.assertAlmostEqual(a['w'],0)
        a=d.step(1.04,(20,20,-1.,1.04),None,[],(4500,3000))
        self.assertEqual(a['state'],'SETTLE');self.assertGreater(a['w'],0)
        self.assertLessEqual(a['w'],.4*.02+.000001)
    def test_speed_and_acceleration_limits(self):
        d=Drill();d.state='ALIGN';d.at=1;d.last=1
        a=d.step(1.025,(-1000,0,0,1.025),(1000,0,1.025),[],(4500,3000))
        self.assertLessEqual(math.hypot(a['vx'],a['vy']),60.0001)
    def test_near_ball_brakes_before_pickup(self):
        self.assertEqual(approach_speed(2000),2000)
        self.assertEqual(approach_speed(300),300)
        self.assertLess(approach_speed(800),approach_speed(1200))
        self.assertLess(approach_speed(800),1500)
    def test_carry_speed_and_acceleration_are_lower(self):
        d=Drill();d.state='CARRY';d.captured=0;d.at=0;previous=0
        for n in range(51):
            t=n*.02;a=d.step(t,(-1000,0,0,t),(-900,0,t),[],(4500,3000))
            speed=math.hypot(a['vx'],a['vy'])
            self.assertLessEqual(speed,600.0001)
            self.assertLessEqual(speed-previous,16.0001);previous=speed
        self.assertAlmostEqual(previous,600)
    def test_dribbler_rises_gradually_and_safety_stop_is_immediate(self):
        d=Drill();d.state='GRAB';d.at=0;values=[]
        for n in range(51):
            t=n*.02;a=d.step(t,(-250,0,0,t),(0,0,t),[],(4500,3000));values.append(a['drib'])
        self.assertEqual(values[0],0);self.assertEqual(values[-1],15)
        self.assertTrue(all(0<=b-a<=1 for a,b in zip(values,values[1:])))
        a=d.step(2,None,None,[],(4500,3000));self.assertEqual(a['drib'],0)
    def test_fresh_displaced_ball_cancels_carry(self):
        d=Drill();d.state='CARRY';d.at=1;d.captured=1
        d.step(1.1,(0,0,0,1.1),(500,0,1.1),[],(4500,3000))
        a=d.step(1.4,(0,0,0,1.4),(500,0,1.4),[],(4500,3000))
        self.assertEqual(a['state'],'PAUSE')
    def test_full_cycle_simulated_with_ball_occluded_after_pickup(self):
        d=Drill();x,y=-800.,0.;heading=0.;ball=(500.,0.,0.);pulses=0;lastkick=False;capture=None
        for n in range(3000):
            now=n*.02;r=(x,y,heading,now)
            if d.state in ('WAIT','ALIGN','GRAB') and capture is None:ball=(500.,0.,now)
            if d.captured is not None:capture=d.captured
            a=d.step(now,r,ball,[],(4500,3000))
            x+=a['vx']*.02;y+=a['vy']*.02;heading=(heading+a['w']*.02+math.pi)%(2*math.pi)-math.pi
            if a['kick'] and not lastkick:pulses+=1
            lastkick=a['kick']
            if d.cycles==1 and d.state=='WAIT':break
        self.assertEqual(d.cycles,1);self.assertEqual(pulses,1)
        self.assertLess(math.hypot(x,y),100)
    def test_inner_field_pickup_faces_center(self):
        angle,target=pickup_pose((800,-300),105)
        self.assertGreater(target[0],800)
        self.assertGreater((-800)*math.cos(angle)+300*math.sin(angle),0)
    def test_carry_contact_tolerates_small_lag_not_lost_ball(self):
        self.assertTrue(retained((0,0,0),(180,65)))
        self.assertFalse(retained((0,0,0),(500,0)))
        self.assertFalse(retained((0,0,0),(100,200)))

if __name__=='__main__':unittest.main()
