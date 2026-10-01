import unittest
from unittest.mock import patch
from bridge.processors.router_processor import CommandSink
from time import time
from bridge import const
from bridge.auxiliary import aux,fld
from bridge.strategy.strategy import Strategy,GroundKick,NoTouch,lane_clear,KeeperTrack
from bridge.strategy.safety import guard
from bridge.router.actions.action import ActionDomain,ActionValues
from bridge.router.actions import Actions
from bridge.processors.referee_state_processor import StateMachine


def field(color=const.Color.BLUE):
    f=fld.Field(color);f.game_state=const.State.RUN;f.active_team=const.Color.ALL
    f.detection_get_time=time();f.ball._pos=aux.Point(0,100);f.ball.last_update_=time()
    for color_bots,sign in ((f.allies,f.polarity),(f.enemies,-f.polarity)):
        for i,b in enumerate(color_bots[:3]):
            b.used(1);b._pos=aux.Point(sign*(2000 if i==0 else 600),0 if i==0 else (-1 if i==1 else 1)*700);b.last_update_=time()
    f._active_allies=f.allies[1:3];f._active_enemies=f.enemies[1:3]
    return f


class MatchTests(unittest.TestCase):
    def test_color_mirror_and_keeper(self):
        for profile in ("adaptive","baseline"):
            a,b=field(),field(const.Color.YELLOW)
            a.ball._pos=aux.Point(200,100);b.ball._pos=aux.Point(-200,100)
            sa,sb=Strategy(profile),Strategy(profile)
            aa,ab=sa.process(a),sb.process(b)
            self.assertEqual(sa.attacker,sb.attacker)
            self.assertNotEqual(sa.attacker,a.gk_id)
            self.assertIsInstance(aa[sa.attacker],GroundKick)
            self.assertAlmostEqual(aa[sa.attacker].target.x,-ab[sb.attacker].target.x)
            self.assertIsInstance(aa[a.gk_id],KeeperTrack if profile=="adaptive" else Actions.GoToPoint)
    def test_blocked_lane_and_pass(self):
        f=field();f.enemies[1]._pos=aux.Point(1100,100)
        self.assertFalse(lane_clear(f,f.ball.get_pos(),f.enemy_goal.center))
        f.enemies[1]._pos=aux.Point(1100,1100)
        f.enemies[0]._pos=aux.Point(2000,600)
        self.assertTrue(lane_clear(f,f.ball.get_pos(),f.enemy_goal.center))
    def test_halt_and_stale_command(self):
        f=field();d=ActionDomain(f,const.State.RUN,True,f.allies[1])
        for state,fresh in ((const.State.HALT,True),(const.State.RUN,False)):
            d.game_state=state;v=ActionValues();v.vel=aux.Point(800,0);v.auto_kick=1;v.dribbler_speed=15
            guard(d,v,fresh);self.assertEqual(v.vel.mag(),0);self.assertEqual(v.auto_kick,0);self.assertEqual(v.dribbler_speed,0)
    def test_stop_edge_distance(self):
        f=field();f.allies[1]._pos=f.ball.get_pos()+aux.Point(605,0)
        d=ActionDomain(f,const.State.STOP,False,f.allies[1]);v=ActionValues();v.vel=aux.Point(-800,0);v.auto_kick=1
        guard(d,v);self.assertGreater(v.vel.x,0);self.assertEqual(v.auto_kick,0)
    def test_receiver_ready_before_pass(self):
        f=field();f.enemies[1]._pos=aux.Point(500,100);f.enemies[2]._pos=aux.Point(1000,-100)
        s=Strategy();actions=s.process(f)
        self.assertEqual(s.decision,"pass")
        plan=s.pass_plan
        self.assertFalse(actions[plan.sender].allow_kick)
        receiver=f.allies[plan.receiver];receiver._pos=plan.point
        receiver._angle=(f.ball.get_pos()-receiver.get_pos()).arg()
        actions=s.process(f)
        self.assertTrue(actions[plan.sender].allow_kick)
        receiver._angle+=1;actions=s.process(f)
        self.assertFalse(actions[plan.sender].allow_kick)
    def test_restart_kicker_retreats(self):
        f=field();b=f.allies[1];b._pos=f.ball.get_pos()+aux.Point(150,0)
        d=ActionDomain(f,const.State.RUN,True,b);v=ActionValues();v.vel=aux.Point(-700,0);v.auto_kick=1
        NoTouch(Actions.Stop()).behavior(d,v)
        self.assertGreaterEqual(v.vel.x,0);self.assertEqual(v.auto_kick,0)
    def test_lost_ball(self):
        f=field();f.ball.last_update_=time()-1
        self.assertTrue(all(isinstance(a,Actions.Stop) for a in Strategy().process(f)))
    def test_kick_needs_contact_alignment(self):
        f=field();b=f.allies[1];b._pos=aux.Point(-110,100);b._angle=0
        d=ActionDomain(f,const.State.RUN,True,b);v=ActionValues();GroundKick(aux.Point(2200,100)).behavior(d,v)
        self.assertEqual(v.auto_kick,1)
        b._angle=1;v=ActionValues();GroundKick(aux.Point(2200,100)).behavior(d,v);self.assertEqual(v.auto_kick,0)
    def test_referee_restart_and_teams(self):
        s=StateMachine()
        s.make_transition(2);self.assertEqual(s.get_state()[0],const.State.RUN)
        s.make_transition(7);s.make_transition(6);self.assertEqual(s.get_state()[0],const.State.PENALTY)
        s.make_transition(102);self.assertEqual(s.get_state()[0],const.State.STOP)
        s.make_transition(4);self.assertEqual(s.get_state()[0],const.State.HALT)
    def test_restart_double_touch(self):
        f=field();f.game_state=const.State.FREE_KICK;f.active_team=f.ally_color
        s=Strategy();s.process(f);k=s.restart_kicker
        f.game_state=const.State.RUN;f.ball._pos=f.ball.get_pos()+aux.Point(80,0);s.process(f)
        self.assertTrue(s.restart_released);self.assertNotEqual(s.attacker,k)
    def test_penalty_edge_clearance(self):
        f=field();f.ball._pos=aux.Point(-1752,300)
        actions=Strategy().process(f)
        self.assertIsInstance(actions[f.gk_id],GroundKick)
        points=[actions[b.r_id].target_pos.x for b in f.allies[1:3]]
        self.assertLess(min(points),0)
        self.assertGreater(max(points),0)
    def test_side_keeper_and_allowed_count(self):
        f=field();f.set_referee_meta({"blue_positive":True,"blue_keeper":2,"yellow_keeper":1,"blue_allowed":2})
        self.assertEqual(f.polarity,1);self.assertEqual(f.ally_goal.center.x,2250)
        self.assertEqual(f.gk_id,2)
        f._active_allies=f.allies[:2]
        actions=Strategy().process(f)
        self.assertIsInstance(actions[1],Actions.Stop)
        self.assertNotIsInstance(actions[0],Actions.Stop)
    def test_penalty_no_second_kick(self):
        f=field();f.game_state=const.State.PENALTY;f.active_team=f.ally_color
        s=Strategy();actions=s.process(f);k=s.restart_kicker
        self.assertIsInstance(actions[k],GroundKick)
        f.ball._pos=f.ball.get_pos()+aux.Point(60,0)
        actions=s.process(f);self.assertIsInstance(actions[k],Actions.Stop)
    def test_finalize_owns_only_yellow(self):
        class Socket:
            def __init__(self):self.messages=[]
            def send_json(self,msg):self.messages.append(msg)
            def close(self):pass
        sink=CommandSink(owned_colors=(const.Color.YELLOW,));sink.s_control=Socket()
        with patch("bridge.processors.router_processor.sleep"):
            sink.finalize()
        self.assertTrue(sink.s_control.messages)
        for message in sink.s_control.messages:
            self.assertTrue(message["data"]["isteamyellow"])
            for cmd in message["data"]["robot_commands"]:
                self.assertEqual(cmd["forward_vel"],0)
                self.assertFalse(cmd["auto_kick_forward"])
    def test_restart_timeout_does_not_enable_play(self):
        s=StateMachine();s.make_transition(9);s.make_transition(102)
        self.assertEqual(s.get_state()[0],const.State.STOP)
    def test_action_values_are_independent(self):
        a,b=ActionValues(),ActionValues();a.vel.x=77
        self.assertEqual(b.vel.x,0)

    def test_profiles_do_not_share_memory(self):
        a,b=Strategy(),Strategy();a.attacker=2;self.assertIsNone(b.attacker)

if __name__=="__main__":unittest.main()
