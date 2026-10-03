import unittest
from time import time
from bridge import const
from bridge.auxiliary import aux
from bridge.router.actions import Actions
from bridge.strategy.strategy import GroundKick,NoTouch,create_strategy
from bridge.strategy.attack_map import AttackMapStrategy
from bridge.strategy.shot_policy import choose_shot,ShotRun
from test_match import field


def scene(x=0,color=const.Color.BLUE,blocked=False):
    f=field(color);sign=-f.polarity
    f.ball._pos=aux.Point(sign*x,0);f.allies[1]._pos=aux.Point(sign*(x-120),0)
    f.allies[0]._pos=aux.Point(sign*(-1800),800);f.allies[2]._pos=aux.Point(sign*(x-500),-700)
    for e in f.enemies[:3]:e._pos=aux.Point(sign*(-1000),1000);e._vel=aux.Point(0,0)
    if blocked:f.enemies[0]._pos=aux.Point(sign*2050,0)
    return f


def movement(action):
    while hasattr(action,'movement'):action=action.movement
    return action

class ShotPolicyTests(unittest.TestCase):
    def test_open_far_shot_and_follow_both_colors(self):
        for color in (const.Color.BLUE,const.Color.YELLOW):
            f=scene(-500,color);choice=choose_shot(f,f.allies[1])
            self.assertTrue(choice.nearest);self.assertTrue(choice.shoot);self.assertTrue(choice.follow)
            s=AttackMapStrategy();actions=s.process(f)
            self.assertIsInstance(movement(actions[1]),GroundKick)
            self.assertEqual(s.shot_run.shooter,1);self.assertIsNone(s.pass_plan)
    def test_blocked_far_requires_pass(self):
        f=scene(500,blocked=True);choice=choose_shot(f,f.allies[1])
        self.assertFalse(choice.shoot);self.assertFalse(choice.follow);self.assertTrue(choice.blockers)
        s=AttackMapStrategy();s.process(f)
        self.assertIsNone(s.shot_run);self.assertTrue(s.policy_pass_only)
        self.assertIsNotNone(s.pass_plan)
    def test_near_shot_even_when_all_mouth_closed(self):
        for color in (const.Color.BLUE,const.Color.YELLOW):
            f=scene(1300,color,True);sign=-f.polarity
            for e,y in zip(f.enemies[:3],[-250,0,250]):e._pos=aux.Point(sign*1900,y)
            s=AttackMapStrategy();a=s.process(f)
            self.assertIsNotNone(s.shot_run);self.assertFalse(s.shot_run.follow)
            self.assertTrue(movement(a[1]).allow_kick)
    def test_third_boundary_is_distance_to_goal_not_x_alone(self):
        f=scene(750,blocked=True)
        self.assertTrue(choose_shot(f,f.allies[1]).shoot)
        f.ball._pos=aux.Point(749,0)
        self.assertFalse(choose_shot(f,f.allies[1]).shoot)
        f.ball._pos=aux.Point(800,900)
        self.assertFalse(choose_shot(f,f.allies[1]).shoot)
    def test_ally_in_front_prevents_long_shot(self):
        f=scene();f.allies[2]._pos=aux.Point(700,0)
        c=choose_shot(f,f.allies[1]);self.assertFalse(c.shoot);self.assertTrue(c.blockers)
    def test_robot_behind_ball_is_not_blocker(self):
        f=scene();self.assertFalse(choose_shot(f,f.allies[1]).blockers)
    def test_nearer_robot_on_flank_prevents_any_distance_exception(self):
        f=scene();f.enemies[1]._pos=aux.Point(1000,1000)
        c=choose_shot(f,f.allies[1]);self.assertFalse(c.nearest);self.assertFalse(c.shoot)
    def test_follow_starts_only_after_observed_launch(self):
        f=scene();s=AttackMapStrategy();a=s.process(f)
        self.assertEqual(s.roles[1],'distance-shooter');self.assertIsNone(s.shot_run.launched)
        f.ball._pos=aux.Point(160,0);f.ball._vel=aux.Point(2200,0)
        a=s.process(f)
        self.assertIsNotNone(s.shot_run.launched);self.assertEqual(s.roles[1],'shot-follow')
        action=movement(a[1]);self.assertIsInstance(action,Actions.GoToPoint)
        self.assertGreater(action.target_pos.x,f.ball.get_pos().x)
    def test_other_robot_follows_until_restart_touch(self):
        f=scene();s=AttackMapStrategy();s.process(f)
        s.restart_kicker=1;s.restart_ball=aux.Point(0,0);s.restart_released=True
        f.ball._pos=aux.Point(160,0);f.ball._vel=aux.Point(2200,0)
        a=s.process(f)
        self.assertNotEqual(s.attacker,1);self.assertEqual(s.roles[s.attacker],'shot-follow')
        self.assertIsInstance(a[1].movement,NoTouch)
    def test_enemy_with_same_id_releases_restart_guard(self):
        f=scene();s=AttackMapStrategy();s.restart_kicker=1;s.restart_released=True
        f.enemies[1]._pos=f.ball.get_pos();s.restart_guard(f)
        self.assertIsNone(s.restart_kicker)
    def test_halt_cancels_follow(self):
        f=scene();s=AttackMapStrategy();s.process(f);f.game_state=const.State.HALT
        a=s.process(f);self.assertIsNone(s.shot_run)
        self.assertTrue(all(isinstance(movement(x),Actions.Stop) for x in a))
    def test_completed_goal_stops_follow(self):
        f=scene();s=AttackMapStrategy();s.process(f)
        f.ball._pos=aux.Point(2300,0);f.ball._vel=aux.Point(2000,0)
        s.shot_actions(f,f,f.active_allies(True),time())
        self.assertIsNone(s.shot_run)
    def test_unobserved_launch_expires(self):
        f=scene();run=ShotRun(1,f.ball.get_pos(),f.enemy_goal.center,time()-3,True)
        s=AttackMapStrategy();s.shot_run=run
        self.assertIsNone(s.shot_actions(f,f,f.active_allies(True),time()))
    def test_saved_profiles_are_not_attack_map(self):
        self.assertNotIsInstance(create_strategy('adaptive-free'),AttackMapStrategy)
        self.assertNotIsInstance(create_strategy('baseline'),AttackMapStrategy)

    def test_defender_closing_before_contact_cancels_long_shot(self):
        f=scene();s=AttackMapStrategy();s.process(f)
        f.enemies[0]._pos=aux.Point(2050,0);s.process(f)
        self.assertIsNone(s.shot_run);self.assertTrue(s.policy_pass_only)
    def test_preparing_pass_excludes_restart_kicker(self):
        f=scene(500,blocked=True);s=AttackMapStrategy()
        s.restart_kicker=1;s.restart_released=True;s.process(f)
        if s.pass_plan is not None:self.assertNotEqual(s.pass_plan.sender,1)
