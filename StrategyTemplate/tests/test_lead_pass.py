import math
import unittest
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.tactics import ball_arrival, receiver_arrival, lead_point, PassPlan
from bridge.strategy.strategy import ReceivePass
from bridge.router.actions.action import ActionDomain, ActionValues
from test_match import field


class LeadPassTests(unittest.TestCase):
    def clear_field(self):
        f=field();f.ball._pos=aux.Point(0,0)
        for e in f.enemies[:3]:e._pos=aux.Point(-1000,-1200)
        return f

    def test_ball_time_accounts_for_rolling_and_unreachable_distance(self):
        self.assertGreater(ball_arrival(1000),1000/1400)
        self.assertTrue(math.isinf(ball_arrival(1700)))

    def test_running_receiver_arrives_sooner_than_stationary(self):
        f=self.clear_field();r=f.allies[2];r._pos=aux.Point(600,600)
        target=aux.Point(1200,600);r._vel=aux.Point(0,0)
        stationary=receiver_arrival(r,target)
        r._vel=aux.Point(700,0)
        self.assertLess(receiver_arrival(r,target),stationary)

    def test_pass_can_launch_while_receiver_is_running(self):
        f=self.clear_field();r=f.allies[2];r._pos=aux.Point(800,500);r._vel=aux.Point(800,0)
        r._angle=(f.ball.get_pos()-r.get_pos()).arg()
        p=PassPlan(1,2,aux.Point(1100,500),f.ball.get_pos(),0,lead=True)
        self.assertEqual(p.update(f,f.allies[1:3],.2),'kick')
        self.assertGreater(aux.dist(r.get_pos(),p.point),250)
        r._vel=aux.Point(0,0)
        self.assertEqual(p.update(f,f.allies[1:3],.25),'prepare')
        r._pos=aux.Point(-800,500)
        self.assertEqual(p.update(f,f.allies[1:3],.3),'prepare')

    def test_receiver_must_face_incoming_ball(self):
        f=self.clear_field();r=f.allies[2];r._pos=aux.Point(800,500);r._vel=aux.Point(800,0);r._angle=0
        p=PassPlan(1,2,aux.Point(1100,500),f.ball.get_pos(),0,lead=True)
        self.assertEqual(p.update(f,f.allies[1:3],.2),'prepare')

    def test_opening_is_forward_and_mirrors_with_side(self):
        for color,sign in ((const.Color.BLUE,1),(const.Color.YELLOW,-1)):
            f=field(color);f.ball._pos=aux.Point(sign*200,0)
            for e in f.enemies[:3]:e._pos=aux.Point(-sign*1000,-1200)
            r=f.allies[2];r._pos=aux.Point(sign*650,700)
            p=lead_point(f,r)
            self.assertIsNotNone(p);self.assertGreater((p.x-r.get_pos().x)*sign,200)
            self.assertTrue(math.isfinite(ball_arrival(aux.dist(f.ball.get_pos(),p))))

    def test_preparing_receiver_runs_before_ball_is_kicked(self):
        f=self.clear_field();r=f.allies[2];r._pos=aux.Point(600,500)
        action=ReceivePass(aux.Point(1100,500),aux.Point(0,0),lead=True,preparing=True)
        values=ActionValues();action.process(ActionDomain(f,const.State.RUN,True,r),values)
        self.assertGreater(values.vel.x,500);self.assertEqual(values.auto_kick,0)

    def test_underpowered_pass_shortens_rendezvous(self):
        f=self.clear_field();f.ball._pos=aux.Point(500,0);f.ball._vel=aux.Point(300,0)
        target,_=ReceivePass(aux.Point(1200,0),aux.Point(0,0),lead=True).target(f)
        self.assertLess(target.x,800);self.assertGreater(target.x,500)

    def test_receiver_run_must_not_cross_defender(self):
        f=self.clear_field();f.ball._pos=aux.Point(200,0)
        r=f.allies[2];r._pos=aux.Point(650,700)
        f.enemies[1]._pos=aux.Point(1000,700)
        self.assertIsNone(lead_point(f,r))
