import unittest
from math import pi
from time import time
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.strategy import Strategy,GroundKick,create_strategy,wall_clear_target,legal_contact_point
from bridge.strategy.free_keeper import KeeperRoleAction,KeeperFieldView
from bridge.strategy.attack_selection import finish_combination
from bridge.strategy.pressure import shot_opportunity
from bridge.router.actions.action import ActionDomain,ActionValues
from bridge.router.actions import Actions
from test_match import field

class Game12Tests(unittest.TestCase):
    def closed_field(self,color=const.Color.BLUE):
        f=field(color);sign=-f.polarity;f.ball._pos=aux.Point(sign*1300,0)
        f.allies[1]._pos=aux.Point(sign*1150,0);f.allies[2]._pos=aux.Point(sign*1000,-700)
        for e,(x,y) in zip(f.enemies[:3],[(2000,0),(1650,-150),(1700,150)]):e._pos=aux.Point(sign*x,y)
        return f
    def test_closed_goal_near_zone_passes_to_shooting_space(self):
        for color in (const.Color.BLUE,const.Color.YELLOW):
            f=self.closed_field(color);s=Strategy();a=s.process(f)
            self.assertEqual(s.decision,'pass');self.assertIsNotNone(s.pass_plan)
            plan=s.pass_plan;self.assertFalse(a[plan.sender].allow_kick)
            self.assertGreaterEqual(shot_opportunity(f,plan.point).clearance,165)
            self.assertGreaterEqual(shot_opportunity(f,plan.point).opening,.18)
            self.assertLessEqual(aux.dist(plan.origin,plan.point),2250)
            self.assertGreater(aux.dist(plan.point,f.allies[plan.receiver].get_pos()),80)
            self.assertIsNotNone(plan.finish_target)
    def test_opening_recomputed_after_pass_reception(self):
        f=self.closed_field();s=Strategy();s.process(f);p=s.pass_plan
        from bridge.strategy.one_touch import finish_geometry
        geometry=finish_geometry(f,p.point,p.origin)
        if geometry is not None:
            f.allies[p.receiver]._pos=geometry[0];f.allies[p.receiver]._angle=geometry[1].arg()
        else:
            f.allies[p.receiver]._pos=p.point;f.allies[p.receiver]._angle=(f.ball.get_pos()-p.point).arg()
        s.process(f);self.assertTrue(s.pass_plan is not None)
        self.assertEqual(s.pass_plan.phase,'kick')
        # Travel in smaller samples so it is not treated as a simulator reset.
        p.launched=time();p.phase='flight'
        f.ball._pos=(p.origin+p.point)/2;s.process(f)
        f.ball._pos=p.point-aux.Point(30,0);s.process(f)
        if getattr(p,'one_touch',False):p.touch_seen=time()-.4
        s.process(f)
        self.assertEqual(s.pass_events['received'],1)
        self.assertEqual(s.decision,'shoot');self.assertEqual(s.phase,'close-goal-shot')
    def test_wall_approach_is_rapid_and_parallel_moving_ball_is_played(self):
        for y in (-1470,1470):
            f=field();f.ball._pos=aux.Point(800,y);f.ball._vel=aux.Point(600,0)
            self.assertIsNone(wall_clear_target(f))
            target=wall_clear_target(f,aggressive=True);self.assertIsNotNone(target)
            d=(target-f.ball.get_pos()).unity();r=f.allies[1];r._pos=f.ball.get_pos()-d*130;r._angle=d.arg()
            f.allies[2]._pos=aux.Point(0,0)
            s=Strategy();a=s.process(f);self.assertEqual(s.phase,'wall-clear');self.assertTrue(a[1].rapid)
            old=GroundKick(target,bank=True);oldv=ActionValues();newv=ActionValues();domain=ActionDomain(f,f.game_state,True,r)
            old.behavior(domain,oldv);a[1].behavior(domain,newv)
            self.assertGreater(newv.vel.mag(),oldv.vel.mag()*1.5)
            f.ball._vel=aux.Point(0,-600 if y>0 else 600)
            self.assertIsNone(wall_clear_target(f,aggressive=True))
    def test_free_keeper_closest_only_own_half_and_fixed_profile_survives(self):
        for color in (const.Color.BLUE,const.Color.YELLOW):
            f=field(color);sign=-f.polarity;f.ball._pos=aux.Point(-sign*500,100)
            f.allies[1]._pos=f.ball.get_pos()+aux.Point(120,50);f.allies[2]._pos=aux.Point(sign*700,-700)
            s=create_strategy('adaptive-free');original=f.gk_id;a=s.process(f)
            self.assertEqual(s.keeper_id,1);self.assertEqual(s.roles[1],'free-keeper')
            self.assertEqual(f.gk_id,original);self.assertIsInstance(a[1],KeeperRoleAction)
            f.allies[2]._pos=f.ball.get_pos()+aux.Point(95,0);f.allies[1]._pos=aux.Point(sign*900,900)
            s.process(f);self.assertEqual(s.keeper_id,2)
            f.ball._pos=aux.Point(sign*900,100);s.process(f);self.assertIsNone(s.keeper_id)
            self.assertEqual(set(s.roles),{0,1,2});self.assertFalse(any('keeper' in role for role in s.roles.values()))
            fixed=create_strategy('adaptive');self.assertFalse(fixed.free_keeper)
    def test_free_keeper_own_penalty_contact_and_router_context(self):
        f=field();f.ball._pos=aux.Point(-1900,100);f.allies[2]._pos=aux.Point(-1800,100)
        s=create_strategy('adaptive-free');a=s.process(f);self.assertEqual(s.keeper_id,2)
        self.assertIsInstance(a[2].movement,GroundKick)
        view=KeeperFieldView(f,2)
        self.assertTrue(legal_contact_point(view,f.allies[2],aux.Point(-1800,100)))
        self.assertFalse(legal_contact_point(f,f.allies[2],aux.Point(-1800,100)))
        domain=ActionDomain(f,f.game_state,True,f.allies[2]);v=ActionValues();a[2].process(domain,v)
        self.assertIs(domain.field,f);self.assertEqual(f.gk_id,0)
    def test_free_keeper_halt_still_stops_and_lists_have_no_duplicates(self):
        f=field();v=KeeperFieldView(f,-1);self.assertEqual(len(v.active_allies(True)),3)
        self.assertEqual(len(v.active_allies(False)),3)
        f.game_state=const.State.HALT;s=create_strategy('adaptive-free');a=s.process(f)
        self.assertTrue(all(isinstance(x,Actions.Stop) for x in a));self.assertIsNone(s.keeper_id)
