import math
import unittest
from command_gate import constrain, stopped


class BoundaryTests(unittest.TestCase):
    def payload(self, commands, yellow=False):
        return {'control': 'actuate_robot', 'data': {'isteamyellow': yellow, 'robot_commands': commands}}

    def test_only_owned_id(self):
        result = constrain(self.payload([stopped(0), stopped(4)]), (0,), False, True)
        self.assertEqual([x['robot_id'] for x in result], [0])

    def test_other_color_stops(self):
        cmd = stopped(0); cmd['forward_vel'] = 200
        self.assertEqual(constrain(self.payload([cmd], True), (0,), False, True), [stopped(0)])

    def test_halt_or_stale_stops(self):
        cmd = stopped(0); cmd['forward_vel'] = 200
        self.assertEqual(constrain(self.payload([cmd]), (0,), False, False), [stopped(0)])

    def test_vector_limit(self):
        cmd = stopped(0); cmd.update(forward_vel=1000, left_vel=1000)
        result = constrain(self.payload([cmd]), (0,), False, True)[0]
        self.assertAlmostEqual(math.hypot(result['forward_vel'], result['left_vel']), 300)

    def test_actuators_disabled(self):
        cmd = stopped(0); cmd.update(kick_up=True, kick_forward=True, auto_kick_forward=True,
                                    kicker_setting=15, dribbler_setting=15)
        result = constrain(self.payload([cmd]), (0,), False, True)[0]
        self.assertEqual(result, stopped(0))

    def test_invalid_number_stops(self):
        for value in (float('nan'), float('inf'), '200'):
            cmd = stopped(0); cmd['forward_vel'] = value
            self.assertEqual(constrain(self.payload([cmd]), (0,), False, True), [stopped(0)])

    def test_missing_robot_gets_stop(self):
        self.assertEqual(constrain(self.payload([]), (0,), False, True), [stopped(0)])

    def test_rotation_bounded(self):
        cmd = stopped(0); cmd['angular_vel'] = 20
        self.assertEqual(constrain(self.payload([cmd]), (0,), False, True)[0]['angular_vel'], .5)


if __name__ == '__main__':
    unittest.main()
