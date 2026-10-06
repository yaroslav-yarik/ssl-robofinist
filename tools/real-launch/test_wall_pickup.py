import math,time,unittest
from project_paths import project_root
from baseline_3v3 import load_baseline

class WallTests(unittest.TestCase):
    def setUp(self):
        self.field,self.strategy=load_baseline(project_root(),'YELLOW',(1,3,4),1,'defense-clear')
    def test_front_grab_pull_and_aim_all_four_boards(self):
        from wall_pickup import WallPickup,wall_normal
        from bridge.auxiliary import aux
        from bridge.router.actions.action import ActionValues,ActionDomain
        from bridge import const
        for ball in (aux.Point(0,1450),aux.Point(0,-1450),aux.Point(2200,1000),aux.Point(-2200,1000)):
            with self.subTest(ball=(ball.x,ball.y)):
                f=self.field;n=wall_normal(ball);robot=f.allies[3];now=time.time()
                for r in f.all_bots:r.used(0)
                pos=ball-n*120;robot._pos=pos;robot._angle=n.arg();robot.last_update_=now;robot.used(1)
                f.update_active_allies([robot]);f.update_active_enemies([]);f.ball._pos=ball;f.ball.last_update_=now
                job=WallPickup(3,ball,n,aux.Point(2250,0));job.phase='grab'
                domain=ActionDomain(f,const.State.RUN,True,robot);values=ActionValues();job.process(domain,values)
                self.assertEqual(job.phase,'seat');self.assertEqual(values.auto_kick,0)
                self.assertGreaterEqual(values.vel.x*n.x+values.vel.y*n.y,0)
                self.assertTrue(job.allow_occlusion)
                f.ball.last_update_=now-1
                robot._pos=pos+n*40
                values=ActionValues();job.process(domain,values)
                self.assertEqual(job.phase,'seat')
                self.assertGreater(values.vel.x*n.x+values.vel.y*n.y,0)
                robot._pos=pos+n*81
                values=ActionValues();job.process(domain,values)
                self.assertEqual(job.phase,'pull')
                pull_origin=robot.get_pos()
                values=ActionValues();job.process(domain,values)
                self.assertLess(values.vel.x*n.x+values.vel.y*n.y,0)
                self.assertAlmostEqual(values.angle,n.arg())
                robot._pos=pull_origin-n*290
                values=ActionValues();job.process(domain,values)
                self.assertEqual(job.phase,'aim');self.assertTrue(job.allow_occlusion)
                robot._angle=(job.target-robot.get_pos()).arg()
                values=ActionValues();job.process(domain,values)
                self.assertEqual(values.auto_kick,1)
                self.assertEqual(job.angular_limit,.6)

    def test_aligned_close_grab_keeps_moving_when_ball_is_occluded(self):
        from wall_pickup import WallPickup
        from bridge.auxiliary import aux
        from bridge.router.actions.action import ActionValues,ActionDomain
        from bridge import const
        f=self.field;r=f.allies[3];r._pos=aux.Point(0,1250);r._angle=math.pi/2;r.used(1)
        f.ball._pos=aux.Point(0,1450);f.ball.last_update_=time.time();f.update_active_allies([r]);f.update_active_enemies([])
        job=WallPickup(3,f.ball.get_pos(),aux.Point(0,1),aux.Point(2250,0));job.phase='grab'
        domain=ActionDomain(f,const.State.RUN,True,r);values=ActionValues();job.process(domain,values)
        self.assertEqual(job.phase,'grab');self.assertTrue(job.allow_occlusion)
        f.ball.last_update_=time.time()-1;r._pos=aux.Point(0,1290)
        values=ActionValues();job.process(domain,values)
        self.assertEqual(job.phase,'seat');self.assertGreater(values.vel.y,0);self.assertEqual(values.auto_kick,0)

    def test_wall_limit_and_seat_timeout_still_allow_pull(self):
        from wall_pickup import WallPickup
        from bridge.auxiliary import aux
        from bridge.router.actions.action import ActionValues,ActionDomain
        from bridge import const
        f=self.field;r=f.allies[3];r._pos=aux.Point(0,1400);r._angle=math.pi/2;r.used(1)
        f.ball._pos=aux.Point(0,1490);f.ball.last_update_=time.time();f.update_active_allies([r]);f.update_active_enemies([])
        job=WallPickup(3,f.ball.get_pos(),aux.Point(0,1),aux.Point(2250,0));job.phase='seat'
        job.heading=r.get_angle();job.seat_origin=r.get_pos();job.seat_started=time.time()
        domain=ActionDomain(f,const.State.RUN,True,r);values=ActionValues();job.process(domain,values)
        self.assertEqual(values.vel.mag(),0)
        job.seat_started-=1.1;values=ActionValues();job.process(domain,values)
        self.assertEqual(job.phase,'pull')
    def test_turned_back_must_rotate_before_grab(self):
        from wall_pickup import WallPickup
        from bridge.auxiliary import aux
        from bridge.router.actions.action import ActionValues,ActionDomain
        from bridge import const
        f=self.field;r=f.allies[3];r._pos=aux.Point(0,1300);r._angle=-math.pi/2;r.used(1)
        f.ball._pos=aux.Point(0,1450);f.ball.last_update_=time.time();f.update_active_allies([r]);f.update_active_enemies([])
        job=WallPickup(3,f.ball.get_pos(),aux.Point(0,1),aux.Point(2250,0));job.phase='grab'
        values=ActionValues();job.process(ActionDomain(f,const.State.RUN,True,r),values)
        self.assertEqual(values.vel.mag(),0);self.assertAlmostEqual(values.angle,math.pi/2);self.assertEqual(values.auto_kick,0)

if __name__=='__main__':unittest.main()
