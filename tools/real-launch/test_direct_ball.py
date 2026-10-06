import math
import unittest
from project_paths import project_root
from direct_ball import Drill

class DirectTests(unittest.TestCase):
    def test_complete_cycle_away_from_center_with_occluded_ball(self):
        for start,ballpoint in [((-1400.,-600.),(-1100.,-600.)),((900.,700.),(1200.,700.)),((300.,-1000.),(300.,-700.))]:
            with self.subTest(ball=ballpoint):
                d=Drill();x,y=start;heading=0.;captured=False;states=set();pulses=0;previous=False
                for n in range(2000):
                    now=n*.02
                    ball=(*ballpoint,now) if not captured else (x+105*math.cos(heading+(math.radians(15) if y<0 else 0)),y+105*math.sin(heading+(math.radians(15) if y<0 else 0)),now)
                    action=d.step(now,(x,y,heading,now),ball,[(x+200,y,0,now)],None)
                    states.add(action['state'])
                    if action['state'] in ('SEAT','CARRY','AIM') and not captured:captured=True;capturetime=now
                    x+=action['vx']*.02;y+=action['vy']*.02
                    heading=(heading+action['w']*.02+math.pi)%(2*math.pi)-math.pi
                    if action['autokick'] and not previous:
                        pulses+=1
                        self.assertLess(abs(heading-math.atan2(-ball[1],2250-ball[0])),.08)
                    previous=action['autokick']
                    if d.cycles==1 and action['state']=='WAIT':break
                self.assertEqual(d.cycles,1);self.assertEqual(pulses,1)
                if ballpoint[0]<=0 and ballpoint[1]<0:
                    self.assertLess(math.hypot(x,y),120);self.assertIn('CARRY',states)
                else:self.assertGreater(math.hypot(x,y),500)
                self.assertFalse(states.intersection(('SETTLE','CHARGE')))
    def test_lost_pose_during_shot_stops_everything(self):
        d=Drill();d.state='AUTOKICK';d.at=1;d.anchor=(100,0)
        a=d.step(1.02,(0,0,0,0),None,[],None)
        self.assertEqual((a['vx'],a['vy'],a['w'],a['drib'],a['charge'],a['autokick'],a['kick']),(0,0,0,0,0,False,False))
    def test_no_ball_no_motion_and_charge(self):
        a=Drill().step(1,(700,500,0,1),None,[],None)
        self.assertEqual((a['vx'],a['vy'],a['charge'],a['kick']),(0,0,0,False))
    def test_charge_time_still_required_at_goal_heading(self):
        d=Drill();d.state='AIM';d.anchor=(1100,0);d.charging=0
        self.assertFalse(d.step(4.9,(995,0,0,4.9),None,[],None)['autokick'])
        self.assertTrue(d.step(5.01,(995,0,0,5.01),None,[],None)['autokick'])

if __name__=='__main__':unittest.main()

class ZoneTests(unittest.TestCase):
    def test_both_zones_exclude_body_and_ignore_ball(self):
        from direct_ball import in_zone
        for sign in (-1,1):
            self.assertTrue(in_zone((sign*1700,0)))
            self.assertFalse(in_zone((sign*1600,0)))
            a=Drill().step(1,(0,0,0,1),(sign*1900,0,1),[],None)
            self.assertEqual((a['vx'],a['vy'],a['kick']),(0,0,False))
    def test_path_crossing_zone_routes_around_front(self):
        from direct_ball import zone_route,crosses_zone
        for sign in (-1,1):
            start=(sign*2050,-1100);goal=(sign*2050,1100)
            self.assertTrue(crosses_zone(start,goal))
            waypoint=zone_route(start,goal)
            self.assertFalse(crosses_zone(start,waypoint))
            self.assertLess(abs(waypoint[0]),1630)
    def test_existing_velocity_into_zone_is_cut(self):
        from direct_ball import crosses_zone
        d=Drill();d.state='APPROACH';d.last=0;d.velocity=(2000,0)
        a=d.step(.02,(1500,0,0,.02),(2100,1000,.02),[],None)
        self.assertFalse(crosses_zone((1500,0),(1500+a['vx']*.02,a['vy']*.02)))
        self.assertEqual((a['vx'],a['vy']),(0,0))
    def test_model_routes_past_zone_without_entering(self):
        from direct_ball import in_zone
        for sign in (-1,1):
            d=Drill();x,y=sign*2050.,-1100.;heading=0
            for n in range(2500):
                now=n*.02
                a=d.step(now,(x,y,heading,now),(sign*2050.,1100.,now),[],None)
                x+=a['vx']*.02;y+=a['vy']*.02;heading=(heading+a['w']*.02+math.pi)%(2*math.pi)-math.pi
                self.assertFalse(in_zone((x,y)))
                if a['state']=='SEAT':break
            self.assertEqual(a['state'],'SEAT')


class EarlyDribblerTests(unittest.TestCase):
    def test_spins_up_far_from_ball_and_stays_on_at_contact(self):
        d=Drill();values=[]
        for n in range(51):
            t=n*.02;a=d.step(t,(0,0,0,t),(1000,0,t),[],None);values.append(a['drib'])
            self.assertEqual(a['state'],'APPROACH')
        self.assertGreater(values[10],0)
        self.assertEqual(values[-1],15)
        self.assertTrue(all(0<=b-a<=1 for a,b in zip(values,values[1:])))
        a=d.step(1.02,(890,0,0,1.02),(1000,0,1.02),[],None)
        self.assertEqual(a['drib'],15)
        a=d.step(1.04,None,None,[],None)
        self.assertEqual(a['drib'],0)

class ArcPickupTests(unittest.TestCase):
    def test_front_and_side_approaches_go_behind_ball_before_grab(self):
        from direct_ball import wrap
        for start in ((650.,0.),(0.,650.),(0.,-650.)):
            with self.subTest(start=start):
                d=Drill();x,y=start;heading=0.;went_side=False
                for n in range(2200):
                    now=n*.02;a=d.step(now,(x,y,heading,now),(0.,0.,now),[],None)
                    if a['state']=='GRAB':
                        self.assertLess(x,-110.)
                        self.assertLess(abs(y),70.)
                        self.assertLess(abs(wrap(heading-math.atan2(-y,-x))),math.radians(4.5))
                        break
                    self.assertGreater(math.hypot(x,y),125.)
                    went_side=went_side or abs(y)>130
                    x+=a['vx']*.02;y+=a['vy']*.02;heading=wrap(heading+a['w']*.02)
                self.assertEqual(a['state'],'GRAB');self.assertTrue(went_side)
    def test_ball_movement_replans_arc_direction(self):
        d=Drill();d.step(1,(700,0,0,1),(0,0,1),[],None)
        d.step(1.02,(700,0,0,1.02),(0,400,1.02),[],None)
        self.assertEqual(d.arc_ball,(0,400))

class SensorKickAndBoardTests(unittest.TestCase):
    def test_board_band_and_front_capture_without_arc(self):
        from direct_ball import near_board,wrap
        self.assertTrue(near_board((0,1320)))
        self.assertTrue(near_board((2070,1000)))
        self.assertFalse(near_board((0,1319)))
        d=Drill();x,y=0.,950.;heading=math.pi/2
        for n in range(1500):
            now=n*.02;a=d.step(now,(x,y,heading,now),(0,1400,now),[],None)
            self.assertIsNone(d.arc_side)
            self.assertAlmostEqual(a['vx'],0.,places=5)
            if a['state']=='SEAT':break
            x+=a['vx']*.02;y+=a['vy']*.02;heading=wrap(heading+a['w']*.02)
        self.assertEqual(a['state'],'SEAT');self.assertLess(abs(heading-math.pi/2),.01)
    def test_autokick_only_after_aim_then_disables_after_window(self):
        d=Drill();d.state='AIM';d.anchor=(1100,0);d.charging=0;d.dribbler_level=15
        a=d.step(5.01,(995,0,.2,5.01),None,[],None)
        self.assertFalse(a['autokick']);self.assertFalse(a['kick'])
        a=d.step(5.1,(995,0,0,5.1),None,[],None)
        self.assertTrue(a['autokick']);self.assertFalse(a['kick'])
        a=d.step(5.8,(995,0,0,5.8),None,[],None)
        self.assertTrue(a['autokick'])
        a=d.step(6.11,(995,0,0,6.11),None,[],None)
        self.assertFalse(a['autokick']);self.assertEqual(a['charge'],0)
    def test_fb4_packet_is_ground_autokick_not_manual_or_upper(self):
        import sys
        from types import SimpleNamespace
        from command_gate import stopped
        sys.path.insert(0,str(project_root()/'PAcmaCS'/'control_decoder'))
        from control_models.footbot4 import FB4Decoder
        cmd=stopped(2);cmd.update(dribbler_setting=15,kicker_setting=6,auto_kick_forward=True)
        decoder=FB4Decoder.__new__(FB4Decoder)
        low,high=decoder.decoder(SimpleNamespace(robot_commands=[SimpleNamespace(**cmd)]))
        self.assertEqual(high,[])
        self.assertEqual((low[0][6],low[0][7],low[0][8],low[0][12]),(6,0,0,1))

class OcclusionShotTests(unittest.TestCase):
    def test_loss_in_each_active_stage_attempts_kick_then_waits(self):
        for state in ('APPROACH','GRAB','AIM'):
            with self.subTest(state=state):
                d=Drill();d.state=state;d.charging=0;d.dribbler_level=15
                a=d.step(5.1,(0,0,1.,5.1),(100,0,4),[],None)
                self.assertEqual(a['state'],'OCCLUDED_AUTOKICK')
                self.assertTrue(a['autokick']);self.assertFalse(a['kick'])
                a=d.step(6.11,(0,0,1.,6.11),(100,0,4),[],None)
                self.assertEqual(a['state'],'WAIT');self.assertFalse(a['autokick'])
                a=d.step(9,(0,0,1.,9),(100,0,4),[],None)
                self.assertFalse(a['autokick']);self.assertEqual(d.cycles,1)
    def test_loss_before_charging_keeps_attempt_until_charged(self):
        d=Drill();d.state='APPROACH'
        a=d.step(1,(0,0,0,1),(400,0,0),[],None)
        self.assertEqual(a['state'],'OCCLUDED_CHARGE');self.assertEqual(a['charge'],6)
        self.assertFalse(a['autokick'])
        a=d.step(6.01,(0,0,0,6.01),(400,0,0),[],None)
        self.assertTrue(a['autokick'])
    def test_stale_robot_still_disables_occlusion_autokick(self):
        d=Drill();d.state='OCCLUDED_AUTOKICK';d.at=1
        a=d.step(1.1,(0,0,0,0),(100,0,0),[],None)
        self.assertEqual((a['charge'],a['autokick'],a['drib']),(0,False,0))

class PreciseNegativePickupTests(unittest.TestCase):
    def test_contact_window_is_narrow_and_bad_heading_stops_forward_grab(self):
        from direct_ball import precise_contact
        self.assertTrue(precise_contact((0,0,0),(110,3)))
        self.assertFalse(precise_contact((0,0,0),(110,12)))
        d=Drill();d.state='GRAB';d.last=1;d.velocity=(200,0)
        a=d.step(1.02,(0,0,.15,1.02),(110,0,1.02),[],None)
        self.assertEqual((a['vx'],a['vy']),(0,0))
        self.assertLess(a['w'],0)
    def test_negative_y_carry_moves_inward_without_turning_along_board(self):
        d=Drill();d.state='CARRY';d.carry_heading=-math.pi/2;d.charging=0;d.anchor=(500,-1400);d.last=1
        a=d.step(1.02,(500,-1295,-math.pi/2,1.02),(500,-1400,1.02),[],None)
        self.assertGreater(a['vy'],0);self.assertLess(a['vx'],0)
        self.assertEqual(a['w'],0);self.assertEqual(a['target'],(0,0))
        self.assertEqual(a['speed'],300)


class ForwardPickupTests(unittest.TestCase):
    def test_final_grab_has_zero_lateral_velocity_at_different_headings(self):
        for heading in (0.,.8,-1.5):
            d=Drill();d.state='GRAB';d.last=1
            angle=heading+math.radians(4.)+(math.radians(15) if heading<0 else 0.)
            ball=(180*math.cos(angle),180*math.sin(angle),1.02)
            a=d.step(1.02,(0,0,heading,1.02),ball,[],None)
            lateral=-a['vx']*math.sin(heading)+a['vy']*math.cos(heading)
            forward=a['vx']*math.cos(heading)+a['vy']*math.sin(heading)
            self.assertAlmostEqual(lateral,0.);self.assertGreater(forward,0.)
    def test_contact_accepts_four_degrees_rejects_five(self):
        from direct_ball import precise_contact
        for degrees,expected in ((4.,True),(5.,False)):
            angle=math.radians(degrees)
            self.assertEqual(precise_contact((0,0,0),(110*math.cos(angle),110*math.sin(angle))),expected)

class LowerRightFixTests(unittest.TestCase):
    def test_lower_ball_bearing_has_clockwise_fifteen_degree_calibration(self):
        from direct_ball import ball_bearing,wrap
        for ball in ((100,-100),(-100,-100)):
            raw=math.atan2(ball[1],ball[0])
            self.assertAlmostEqual(wrap(ball_bearing((0,0,0),ball)-raw),-math.radians(15))
        self.assertAlmostEqual(ball_bearing((0,0,0),(100,100)),math.pi/4)
    def test_lower_right_capture_aims_without_carry_to_center(self):
        d=Drill();d.state='GRAB';d.contact=0;d.charging=0;d.dribbler_level=15
        a=d.step(.3,(890,-500,-math.radians(15),.3),(1000,-500,.3),[],None)
        self.assertEqual(a['state'],'SEAT');self.assertEqual(d.after_seat,'AIM')
    def test_lower_right_hidden_ball_turns_to_goal_before_arming(self):
        d=Drill();d.state='AIM';d.charging=0;d.last=5.98
        a=d.step(6,(890,-500,-.8,6),(1000,-500,4),[],None)
        self.assertEqual(a['state'],'OCCLUDED_CHARGE');self.assertGreater(a['w'],0)
        self.assertFalse(a['autokick'])
        heading=math.atan2(500,2250-890)
        a=d.step(6.1,(890,-500,heading,6.1),(1000,-500,4),[],None)
        self.assertTrue(a['autokick']);self.assertEqual((a['vx'],a['vy']),(0,0))


class ZoneExitTests(unittest.TestCase):
    def test_robot_inside_zone_can_only_withdraw_slowly_with_actuators_off(self):
        for sign in (-1,1):
            d=Drill();d.last=1
            heading=math.pi if sign==1 else 0
            a=d.step(1.02,(sign*2020,326,heading,1.02),(980,731,1.02),[],None)
            self.assertEqual(a['state'],'EXIT_ZONE')
            self.assertLess(a['vx']*sign,0)
            self.assertLessEqual(math.hypot(a['vx'],a['vy']),200)
            self.assertEqual((a['drib'],a['charge'],a['autokick']),(0,0,False))


class SeatBallTests(unittest.TestCase):
    def test_seating_advances_ten_centimeters_before_aim_without_sideways_motion(self):
        d=Drill();d.state='SEAT';d.seat_start=(0.,400.);d.seat_distance=100.;d.carry_heading=.6;d.after_seat='AIM';d.charging=0;d.anchor=(110,400);d.dribbler_level=15
        x,y=0.,400.
        for n in range(200):
            now=n*.02;ball=(x+105*math.cos(.6),y+105*math.sin(.6),now)
            a=d.step(now,(x,y,.6,now),ball,[],None)
            if a['state']!='SEAT':break
            self.assertEqual(a['drib'],15);self.assertFalse(a['autokick'])
            self.assertAlmostEqual(-a['vx']*math.sin(.6)+a['vy']*math.cos(.6),0.)
            x+=a['vx']*.02;y+=a['vy']*.02
        self.assertEqual(a['state'],'AIM')
        self.assertGreaterEqual(math.hypot(x,y-400),95.)
        self.assertLess(math.hypot(x,y-400),105.)

class UniversalTeamTests(unittest.TestCase):
    def test_team_defaults_attack_opposite_goals(self):
        from direct_ball import TeamDrill
        self.assertEqual(TeamDrill('YELLOW').polarity,1)
        self.assertEqual(TeamDrill('BLUE').polarity,-1)
        self.assertEqual(TeamDrill('BLUE',1).polarity,1)
    def test_mirrored_teams_produce_mirrored_complete_cycles(self):
        from direct_ball import TeamDrill,wrap
        from unittest.mock import patch
        # Camera calibration is a physical-field asymmetry, tested separately below.
        with patch('direct_ball.LOWER_PICKUP_CW',0.):
            yellow=TeamDrill('YELLOW');blue=TeamDrill('BLUE')
            x,y=-800.,450.;heading=0.;captured=False
            for n in range(2000):
                now=n*.02
                ball=(300.,450.,now) if not captured else (x+105*math.cos(heading),y+105*math.sin(heading),now)
                a=yellow.step(now,(x,y,heading,now),ball,[],None)
                b=blue.step(now,(-x,-y,wrap(heading+math.pi),now),(-ball[0],-ball[1],now),[],None)
                self.assertEqual((a['state'],a['drib'],a['autokick']),(b['state'],b['drib'],b['autokick']))
                self.assertAlmostEqual(a['vx'],-b['vx'],places=6)
                self.assertAlmostEqual(a['vy'],-b['vy'],places=6)
                self.assertAlmostEqual(a['w'],b['w'],places=6)
                if a['state']=='SEAT':captured=True
                if a['autokick']:break
                x+=a['vx']*.02;y+=a['vy']*.02;heading=wrap(heading+a['w']*.02)
            self.assertTrue(a['autokick']);self.assertLess(abs(heading-math.atan2(-y,2250-x)),.08)
    def test_camera_calibration_stays_in_world_negative_y_for_blue(self):
        from direct_ball import TeamDrill,ball_bearing,wrap
        team=TeamDrill('BLUE')
        world_robot=(0,0,0,0);world_ball=(100,-100,0)
        canonical=ball_bearing(team.robot(world_robot),team.point(world_ball),team.polarity)
        physical=wrap(canonical-math.pi)
        self.assertAlmostEqual(physical,math.atan2(-100,100)-math.radians(15))
