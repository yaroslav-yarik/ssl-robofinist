import unittest
from unittest.mock import patch
from bridge import const
from bridge.auxiliary import aux
from bridge.strategy.attack_map import plan_attack,AttackMapStrategy,Route
from bridge.strategy.strategy import create_strategy
from bridge.strategy.free_keeper import KeeperFieldView
import test_game12
from test_match import field

class AttackMapTests(unittest.TestCase):
    def test_open_cells_and_route_have_legal_short_passes(self):
        for color in (const.Color.BLUE,const.Color.YELLOW):
            f=test_game12.Game12Tests().closed_field(color);sign=-f.polarity
            f.allies[2]._pos=aux.Point(sign*1450,-750)
            route,cells=plan_attack(KeeperFieldView(f,-1),f.allies[1],f.allies[2])
            self.assertEqual(len(cells),36);self.assertIsNotNone(route)
            self.assertEqual(route.ids[-1],2)
            self.assertTrue(all(350<aux.dist(a,b)<=2250 for a,b in zip(route.points,route.points[1:])))
    def test_relay_when_direct_lane_blocked(self):
        f=field();f.ball._pos=aux.Point(900,100);f.allies[1]._pos=aux.Point(800,100)
        f.allies[2]._pos=aux.Point(1400,-700);f.allies[0]._pos=aux.Point(-300,-500)
        def lane(_field,a,b,offset=0):
            if aux.dist(a,f.ball.get_pos())<1 and b.x>=750:return None
            return 1,400
        with patch('bridge.strategy.attack_map.pass_lane',side_effect=lane),patch('bridge.strategy.attack_map.lane_margin',return_value=400):
            route,_=plan_attack(KeeperFieldView(f,-1),f.allies[1],f.allies[2])
        self.assertIsNotNone(route);self.assertEqual(route.ids,[1,0,2])
    def test_finisher_is_nearest_goal_and_map_drawn(self):
        f=test_game12.Game12Tests().closed_field();f.allies[2]._pos=aux.Point(1450,-750)
        s=create_strategy('attack-map');s.process(f)
        self.assertIsNotNone(s.route);self.assertEqual(s.route.ids[-1],2)
        self.assertTrue(any(d['type']=='line' for d in f.strategy_image.data))
        self.assertTrue(any(d['type']=='text' and 'ATTACK MAP' in d['text'] for d in f.strategy_image.data))
    def test_relay_reception_advances_to_finisher(self):
        f=field();f.ball._pos=aux.Point(800,100)
        s=AttackMapStrategy();s.route=Route([1,0,2],[f.ball.get_pos(),aux.Point(0,-650),aux.Point(1300,-700)],aux.Point(2250,-300),500)
        from time import time
        s.route_started=time();s.make_leg(f,time());s.pass_plan.launched=time()
        with patch.object(s.pass_plan,'update',return_value='received'):
            s.process(f)
        self.assertEqual(s.leg,1);self.assertEqual(s.pass_plan.sender,0);self.assertEqual(s.pass_plan.receiver,2)
    def test_halt_and_saved_strategy_survive(self):
        f=field();f.game_state=const.State.HALT;s=create_strategy('attack-map');a=s.process(f)
        self.assertIsNone(s.route)
        from bridge.router.actions import Actions
        self.assertTrue(all(isinstance(x,Actions.Stop) for x in a))
        self.assertNotIsInstance(create_strategy('adaptive-free'),AttackMapStrategy)

    def test_real_geometry_selects_relay_without_mock(self):
        f=field();f.ball._pos=aux.Point(1000,850)
        f.allies[1]._pos=aux.Point(900,850);f.allies[2]._pos=aux.Point(1450,-850);f.allies[0]._pos=aux.Point(-300,-450)
        for e,p in zip(f.enemies[:3],[(2000,0),(1276,-186),(1307,-639)]):e._pos=aux.Point(*p)
        route,_=plan_attack(KeeperFieldView(f,-1),f.allies[1],f.allies[2])
        self.assertEqual(route.ids,[1,0,2])

    def test_blue_map_survives_yellow_strategy_image(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from bridge import drawing
        from bridge.processors.drawing_processor import Drawer
        f=test_game12.Game12Tests().closed_field();f.allies[2]._pos=aux.Point(1450,-750)
        AttackMapStrategy().process(f)
        self.assertEqual(f.strategy_image.topic,drawing.ImageTopic.ATTACK_MAP)
        yellow=drawing.Image(drawing.ImageTopic.STRATEGY)
        drawer=Drawer();drawer.feedback_timer=drawing.FeedbackTimer(0,1,1)
        drawer.images={topic:drawing.Image(topic) for topic in drawing.ImageTopic}
        drawer.image_reader=Mock();drawer.image_reader.read_new.return_value=[SimpleNamespace(content=f.strategy_image),SimpleNamespace(content=yellow)]
        drawer.field_reader=Mock();drawer.field_reader.read_last.return_value=None
        drawer.draw_socket=Mock();drawer.telemetry_socket=Mock()
        drawer.process();payload=drawer.draw_socket.send_json.call_args.args[0]
        self.assertTrue(payload['ATTACK_MAP']['is_visible']);self.assertGreater(len(payload['ATTACK_MAP']['data']),0)
        self.assertEqual(payload['STRATEGY']['data'],[])

    def test_rechecks_blocked_prepare_route_in_150ms(self):
        from time import time
        f=test_game12.Game12Tests().closed_field();f.allies[2]._pos=aux.Point(1450,-750)
        s=AttackMapStrategy();s.process(f);old=s.route
        self.assertIsNotNone(old);s.route_checked=time()-.16
        alternate=Route([1,2],[f.ball.get_pos(),aux.Point(1050,150)],aux.Point(2250,-300),old.score+200)
        with patch('bridge.strategy.attack_map.plan_attack',return_value=(alternate,[])),patch('bridge.strategy.attack_map.pass_lane',return_value=None):
            s.process(f)
        self.assertEqual(s.replans,1);self.assertIs(s.route,alternate)
    def test_in_flight_pass_is_not_replanned(self):
        from time import time
        f=test_game12.Game12Tests().closed_field();f.allies[2]._pos=aux.Point(1450,-750)
        s=AttackMapStrategy();s.process(f);s.pass_plan.launched=time();s.route_checked=time()-1
        with patch('bridge.strategy.attack_map.plan_attack') as planner,patch.object(s.pass_plan,'update',return_value='flight'):
            s.process(f)
        planner.assert_not_called()
    def test_central_points_are_scored(self):
        f=test_game12.Game12Tests().closed_field();f.allies[2]._pos=aux.Point(1450,-750)
        _,cells=plan_attack(KeeperFieldView(f,-1),f.allies[1],f.allies[2])
        self.assertEqual(len([p for p,_ in cells if abs(p.y)<=150]),12)

    def test_defender_can_close_lane_during_receiver_preparation(self):
        from bridge.strategy.attack_map import pass_lane
        f=field()
        for e in f.enemies[:3]:e._pos=aux.Point(-1800,1300);e._vel=aux.Point(0,0)
        f.enemies[1]._pos=aux.Point(600,800);f.enemies[1]._vel=aux.Point(0,-500)
        a,b=aux.Point(0,0),aux.Point(1200,0)
        self.assertIsNotNone(pass_lane(f,a,b,0))
        self.assertIsNone(pass_lane(f,a,b,1))
    def test_real_relay_uses_center(self):
        f=field();f.ball._pos=aux.Point(1000,850)
        f.allies[1]._pos=aux.Point(1140,890);f.allies[2]._pos=aux.Point(1450,-850);f.allies[0]._pos=aux.Point(-300,450)
        for e,p in zip(f.enemies[:3],[(2000,0),(1276,-186),(1307,-639)]):e._pos=aux.Point(*p)
        route,_=plan_attack(KeeperFieldView(f,-1),f.allies[1],f.allies[2])
        self.assertEqual(route.ids,[1,0,2]);self.assertLessEqual(abs(route.points[1].y),200)
        self.assertLessEqual(abs(route.points[-1].y),150)

    def test_launch_detection_precedes_replanning(self):
        from time import time
        f=test_game12.Game12Tests().closed_field();f.allies[2]._pos=aux.Point(1450,-750)
        s=AttackMapStrategy();s.process(f);p=s.pass_plan
        direction=(p.point-p.origin).unity();f.ball._pos=p.origin+direction*140
        s.route_checked=time()-1
        with patch('bridge.strategy.attack_map.plan_attack') as planner,patch.object(p,'update',return_value='flight'):
            s.process(f)
        self.assertIsNotNone(p.launched);planner.assert_not_called()

    def test_closed_window_before_launch_does_not_chase_ball(self):
        from bridge.strategy.attack_map import MapReceiveShot
        from bridge.strategy.one_touch import FinishPassPlan
        from bridge.router.actions.action import ActionDomain,ActionValues
        from bridge.router.actions import Actions
        f=field();p=FinishPassPlan(1,2,aux.Point(1300,-600),aux.Point(500,0),0)
        action=MapReceiveShot(p)
        with patch.object(action,'geometry',return_value=None):
            children=action.use_behavior_of(ActionDomain(f,f.game_state,True,f.allies[2]),ActionValues())
        self.assertIsInstance(children[0],Actions.GoToPoint)
        self.assertLess(aux.dist(children[0].target_pos,p.point),1)
        self.assertGreater(aux.dist(children[0].target_pos,f.ball.get_pos()),500)
    def test_actual_movement_targets_are_drawn(self):
        f=test_game12.Game12Tests().closed_field();f.allies[2]._pos=aux.Point(1450,-750)
        s=AttackMapStrategy();s.process(f)
        self.assertTrue(any(d['type']=='text' and 'MOVE' in d.get('text','') for d in f.strategy_image.data))
