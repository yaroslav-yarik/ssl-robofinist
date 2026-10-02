import unittest
from time import time
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.one_touch import FinishPassPlan,ReceiveShot,finish_geometry
from bridge.router.actions.action import ActionDomain,ActionValues
from test_match import field

class OneTouchTests(unittest.TestCase):
    def scene(self,color=const.Color.BLUE):
        f=field(color);sign=-f.polarity
        point=aux.Point(sign*1300,0);origin=aux.Point(sign*1200,800)
        for e in f.enemies[:3]:e._pos=aux.Point(sign*100,1200)
        f.ball._pos=origin
        p=FinishPassPlan(1,2,point,origin,time())
        return f,p
    def test_ready_under_shot_angle_and_no_early_kick(self):
        for color in (const.Color.BLUE,const.Color.YELLOW):
            f,p=self.scene(color);body,direction,_=finish_geometry(f,p.point,p.origin)
            r=f.allies[2];r._pos=body;r._angle=direction.arg()
            p.update(f,f.active_allies(True),time())
            self.assertTrue(p.one_touch);self.assertEqual(p.phase,'kick')
            v=ActionValues();ReceiveShot(p).process(ActionDomain(f,f.game_state,True,r),v)
            self.assertEqual(v.auto_kick,0)
    def test_live_contact_arms_kicker_in_same_frame(self):
        f,p=self.scene();p.launched=time();f.ball._vel=aux.Point(-100,-1500)
        body,direction,_=finish_geometry(f,p.point,p.origin,f.ball.get_vel())
        r=f.allies[2];r._pos=body;r._angle=direction.arg();f.ball._pos=p.point
        v=ActionValues();ReceiveShot(p).process(ActionDomain(f,f.game_state,True,r),v)
        self.assertEqual(v.auto_kick,1);self.assertGreater(v.kicker_voltage,0)
        self.assertEqual(v.vel.mag(),0)
    def test_closed_lane_and_wrong_angle_do_not_fire(self):
        f,p=self.scene();p.launched=time();f.ball._vel=aux.Point(-100,-1500)
        body,direction,_=finish_geometry(f,p.point,p.origin,f.ball.get_vel())
        r=f.allies[2];r._pos=body;r._angle=direction.arg()+.5;f.ball._pos=p.point
        v=ActionValues();ReceiveShot(p).process(ActionDomain(f,f.game_state,True,r),v);self.assertEqual(v.auto_kick,0)
        for e,y in zip(f.enemies[:3],(-200,0,200)):e._pos=aux.Point(1650,y)
        self.assertIsNone(finish_geometry(f,p.point,p.origin,f.ball.get_vel()))
        v=ActionValues();ReceiveShot(p).process(ActionDomain(f,f.game_state,True,r),v);self.assertEqual(v.auto_kick,0)
    def test_pass_from_behind_uses_regular_reception(self):
        f,p=self.scene();p.origin=aux.Point(500,0)
        self.assertIsNone(finish_geometry(f,p.point,p.origin))

    def test_fast_finish_counts_only_after_observed_contact(self):
        f,p=self.scene();p.launched=time();p.one_touch=True
        body,direction,target=finish_geometry(f,p.point,p.origin,aux.Point(0,-1200))
        p.finish_target=target;f.allies[2]._pos=body
        shot=(target-p.point).unity();f.ball._pos=p.point+shot*200;f.ball._vel=shot*2000
        self.assertNotEqual(p.update(f,f.active_allies(True),time()),'received')
        f.ball._pos=p.point;f.ball._vel=aux.Point(0,-1200)
        p.update(f,f.active_allies(True),time())
        f.ball._pos=p.point+shot*200;f.ball._vel=shot*2000
        self.assertEqual(p.update(f,f.active_allies(True),time()),'received')

    def test_second_contact_frame_does_not_cancel_one_touch(self):
        f,p=self.scene();p.one_touch=True;p.launched=time();f.ball._pos=p.point
        body,direction,target=finish_geometry(f,p.point,p.origin,aux.Point(0,-1200))
        f.allies[2]._pos=body;f.ball._vel=aux.Point(0,-1200);p.finish_target=target
        p.update(f,f.active_allies(True),time())
        self.assertEqual(p.update(f,f.active_allies(True),time()),'flight')
