import math,time,unittest
from project_paths import project_root
from baseline_3v3 import load_baseline,velocity_step

class BaselineTests(unittest.TestCase):
    def test_velocity_slew_obeys_desired_speed_and_acceleration(self):
        self.assertEqual(velocity_step((50,0),(0,0),.02),(48.,0.))
        self.assertEqual(velocity_step((50,0),(48,0),.02),(50.,0.))
        self.assertAlmostEqual(math.hypot(*velocity_step((3000,4000),(0,0),1)),1000)
    def test_actual_baseline_roles_and_goal_for_three_ids(self):
        root=project_root()
        field,strategy=load_baseline(root,'BLUE',(5,6,7),-1)
        from bridge import const
        from bridge.auxiliary import aux
        from bridge.router.actions.action import ActionDomain,ActionValues
        now=time.time()
        for i,pos in [(5,(1900,0)),(6,(300,600)),(7,(300,-600))]:
            r=field.allies[i];r.update(aux.Point(*pos),math.pi,now);r.used(1)
        field.update_active_allies([field.allies[6],field.allies[7]])
        field.update_active_enemies([]);field.update_ball(aux.Point(-200,300),now)
        field.detection_get_time=now
        actions=strategy.process(field)
        self.assertEqual(field.gk_id,5);self.assertEqual(field.enemy_goal.center.x,-2250)
        self.assertEqual(strategy.profile,'baseline');self.assertNotEqual(strategy.phase,'lost-ball')
        for i in (5,6,7):
            v=ActionValues();actions[i].process(ActionDomain(field,const.State.RUN,True,field.allies[i]),v)
            self.assertTrue(all(math.isfinite(x) for x in (v.vel.x,v.vel.y,v.angle)))
            self.assertLessEqual(v.vel.mag(),1000.001)

if __name__=='__main__':unittest.main()
