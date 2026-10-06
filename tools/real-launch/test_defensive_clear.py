import time,unittest
from project_paths import project_root
from baseline_3v3 import load_baseline

class DefenseTests(unittest.TestCase):
    def setUp(self):
        self.field,self.strategy=load_baseline(project_root(),'YELLOW',(1,3,4),1,'defense-clear')
    def scene(self,ball,ours,enemies=()):
        from bridge.auxiliary import aux
        f=self.field;now=time.time()
        for r in f.all_bots:r.used(0)
        for i,p in ours:
            f.allies[i].update(aux.Point(*p),0,now);f.allies[i].used(1)
        for i,p in enemies:
            f.enemies[i].update(aux.Point(*p),3.14159,now);f.enemies[i].used(1)
        f.update_active_allies([r for r in f.allies if r.is_used() and r.r_id!=1]);f.update_active_enemies([r for r in f.enemies if r.is_used()])
        f.update_ball(aux.Point(*ball),now)
        return f,self.strategy
    def test_own_half_immediate_clear_and_screen(self):
        from bridge.strategy.strategy import GroundKick
        f,s=self.scene((-600,200),[(1,(-1900,0)),(3,(-850,200)),(4,(-700,-600))])
        actions=s.process(f)
        self.assertEqual(s.phase,'clear-own-half');self.assertIsNone(s.pass_plan)
        self.assertIsInstance(actions[s.attacker],GroundKick)
        self.assertTrue(actions[s.attacker].rapid);self.assertGreater(actions[s.attacker].target.x,0)
        screen=4 if s.attacker==3 else 3
        self.assertEqual(s.roles[screen],'shot-screen');self.assertLess(actions[screen].target_pos.x,-600)
        self.assertEqual(f.gk_id,1)
    def test_enemy_first_still_tries_immediate_clear(self):
        f,s=self.scene((-600,0),[(1,(-1900,0)),(3,(-1300,300)),(4,(-1400,-500))],[(2,(-500,0))])
        actions=s.process(f)
        self.assertEqual(s.phase,'clear-own-half')
        self.assertEqual(s.roles[s.attacker],'clearer')
        self.assertGreater(actions[s.attacker].target.x,0)
    def test_penalty_clear_is_keeper_only(self):
        from bridge.strategy.strategy import GroundKick
        f,s=self.scene((-1850,0),[(1,(-2000,0)),(3,(-1300,700)),(4,(-1300,-700))])
        actions=s.process(f)
        self.assertEqual(s.phase,'keeper-clear');self.assertIsInstance(actions[1].inner,GroundKick)
        for i in (3,4):self.assertGreaterEqual(abs(actions[i].target_pos.y),770)

if __name__=='__main__':unittest.main()

class ImmediatePolicyTests(DefenseTests):
    def test_foreign_half_always_aims_at_goal(self):
        f,s=self.scene((500,0),[(1,(-1900,0)),(3,(300,0)),(4,(-700,700))],[(2,(2000,0))])
        actions=s.process(f)
        self.assertEqual(s.phase,'quick-shot')
        self.assertEqual(actions[s.attacker].target.x,f.enemy_goal.center.x)
        self.assertLessEqual(abs(actions[s.attacker].target.y),220)
    def test_keeper_semicircle_projection_and_scope(self):
        from defensive_clear import keeper_contains,keeper_project,KEEPER_RADIUS
        from bridge.auxiliary import aux
        f=self.field
        self.assertTrue(keeper_contains(f,aux.Point(-1950,0)))
        self.assertFalse(keeper_contains(f,aux.Point(-1800,600)))
        self.assertFalse(keeper_contains(f,aux.Point(-2300,0)))
        for p in (aux.Point(-1300,900),aux.Point(-2200,1300)):
            projected=keeper_project(f,p)
            self.assertTrue(keeper_contains(f,projected))
            self.assertLessEqual(aux.dist(projected,f.ally_goal.center),KEEPER_RADIUS+.001)
    def test_sensor_kick_armed_before_contact(self):
        from defensive_clear import ImmediateKick
        from bridge.router.actions.action import ActionValues,ActionDomain
        from bridge.auxiliary import aux
        from bridge import const
        f,s=self.scene((500,0),[(1,(-1900,0)),(3,(300,0)),(4,(-700,700))])
        values=ActionValues();ImmediateKick(aux.Point(2250,0),power=6,rapid=True).process(ActionDomain(f,const.State.RUN,True,f.allies[3]),values)
        self.assertEqual(values.auto_kick,1)

class OwnGoalPolicyTests(DefenseTests):
    def test_field_body_stays_outside_keeper_circle_on_either_side(self):
        from types import SimpleNamespace
        from defensive_clear import field_keeper_velocity,field_keeper_target,FIELD_KEEPER_CLEARANCE
        from bridge.auxiliary import aux
        for attack in (-1,1):
            goal=aux.Point(-attack*2250,0)
            field=SimpleNamespace(polarity=-attack,ally_goal=SimpleNamespace(center=goal))
            pos=goal+aux.Point(attack*950,0)
            # Both endpoints outside; the entire path would cross the keeper.
            safe=field_keeper_velocity(field,pos,aux.Point(-attack*4000,0),dt=.5)
            self.assertEqual(safe.mag(),0)
            inside=goal+aux.Point(attack*350,0)
            escape=field_keeper_velocity(field,inside,aux.Point(-attack*500,0))
            self.assertGreater(escape.x*attack,0)
            target=field_keeper_target(field,inside)
            self.assertAlmostEqual(aux.dist(target,goal),FIELD_KEEPER_CLEARANCE)
            self.assertGreater((target.x-goal.x)*attack,0)
            edge=goal+aux.Point(attack*120,695)
            tangent=field_keeper_velocity(field,edge,aux.Point(-attack*1000,0))
            delta=edge-goal
            self.assertGreaterEqual(tangent.x*delta.x+tangent.y*delta.y,-1e-6)

    def test_post_bypass_does_not_latch_contact_brake(self):
        from unittest.mock import patch
        from fast_capture import accelerate_actions
        from bridge.router.actions.action import ActionValues,ActionDomain
        from bridge.auxiliary import aux
        from bridge import const
        f,s=self.scene((500,0),[(1,(-1900,0)),(3,(390,0)),(4,(-700,700))])
        actions=accelerate_actions(s.process(f),(1,3,4),1)
        action=actions[s.attacker]
        with patch.object(action.inner,'bypass',return_value=aux.Point(700,200)), patch.object(action.inner,'process'):
            action.process(ActionDomain(f,const.State.RUN,True,f.allies[s.attacker]),ActionValues())
        self.assertFalse(action.capture_brake)

    def test_previous_attacker_survives_parent_role_reassignment(self):
        from unittest.mock import patch
        from bridge.strategy.strategy import Strategy
        f,s=self.scene((500,0),[(1,(-1900,0)),(3,(280,0)),(4,(290,0))])
        s.attacker=3
        original=Strategy.process
        def reassign(parent,field):
            actions=original(parent,field);parent.attacker=4;return actions
        with patch.object(Strategy,'process',reassign):s.process(f)
        self.assertEqual(s.attacker,3)

    def test_open_own_half_shoots_at_goal(self):
        from defensive_clear import clearance
        f,s=self.scene((-600,0),[(1,(-1900,0)),(3,(-850,0)),(4,(-700,-600))])
        self.assertEqual(clearance(f).x,f.enemy_goal.center.x)
    def test_closed_own_half_clears_to_flank(self):
        from defensive_clear import clearance
        f,s=self.scene((-600,0),[(1,(-1900,0)),(3,(-850,0)),(4,(-700,-600))],[(2,(200,-90)),(6,(200,90))])
        target=clearance(f)
        self.assertEqual(target.x,1500);self.assertEqual(abs(target.y),1050)
    def test_attacker_arms_without_waiting_for_heading(self):
        from defensive_clear import ImmediateKick
        from bridge.router.actions.action import ActionValues,ActionDomain
        from bridge.auxiliary import aux
        from bridge import const
        f,s=self.scene((500,0),[(1,(-1900,0)),(3,(300,0)),(4,(-700,700))])
        f.allies[3]._angle=1.0
        values=ActionValues();ImmediateKick(aux.Point(2250,0),power=6,rapid=True).process(ActionDomain(f,const.State.RUN,True,f.allies[3]),values)
        self.assertEqual(values.auto_kick,1)
