import unittest
from types import SimpleNamespace
from command_gate import stopped
from shot_choice import ShotChoice,action_target,target_mode


def command(rid,auto=True,manual=False):
    cmd=stopped(rid);cmd.update(auto_kick_forward=auto,kick_forward=manual,kicker_setting=6)
    return SimpleNamespace(**cmd)


class ShotTests(unittest.TestCase):
    def test_goal_shots_are_ground_for_both_sides(self):
        for side in (-1,1):
            for y in (0,-220,220):
                cmd=command(3);ShotChoice().apply(cmd,(side*2250,y),(side*2250,0))
                self.assertTrue(cmd.auto_kick_forward);self.assertFalse(cmd.auto_kick_up)
                self.assertEqual(cmd.kicker_setting,6)
            self.assertEqual(target_mode((side*1500,1050),(side*2250,0)),'chip')
            self.assertEqual(target_mode((-side*2250,0),(side*2250,0)),'chip')
            self.assertEqual(target_mode((side*2250,800),(side*2250,0)),'chip')

    def test_flank_clearance_is_chip_and_goal_change_updates_mode(self):
        choices=ShotChoice();a=command(3)
        choices.apply(a,(1500,1050),(2250,0))
        self.assertTrue(a.auto_kick_up);self.assertFalse(a.auto_kick_forward)
        b=command(3);choices.apply(b,(2250,0),(2250,0))
        self.assertTrue(b.auto_kick_forward);self.assertFalse(b.auto_kick_up)

    def test_goal_intent_survives_occlusion_before_first_arm(self):
        choices=ShotChoice();approach=command(3,auto=False)
        choices.apply(approach,(2250,220),(2250,0))
        recovery=command(3);choices.apply(recovery)
        self.assertTrue(recovery.auto_kick_forward);self.assertFalse(recovery.auto_kick_up)

    def test_manual_conversion_reset_and_unknown_target(self):
        choices=ShotChoice();cmd=command(4,auto=False,manual=True)
        choices.apply(cmd,(1500,-1050),(2250,0))
        self.assertTrue(cmd.kick_up);self.assertFalse(cmd.kick_forward)
        self.assertFalse(cmd.auto_kick_up);choices.reset();self.assertEqual(choices.modes,{})
        unknown=command(4);choices.apply(unknown)
        self.assertTrue(unknown.auto_kick_up);self.assertFalse(unknown.auto_kick_forward)

    def test_wrapper_target_and_no_unrequested_kick(self):
        inner=SimpleNamespace(target=SimpleNamespace(x=2250,y=0))
        outer=SimpleNamespace(inner=SimpleNamespace(inner=inner))
        self.assertEqual(action_target(outer),(2250,0));self.assertIsNone(action_target(object()))
        cmd=command(3,auto=False);ShotChoice().apply(cmd,(2250,0),(2250,0))
        self.assertFalse(cmd.auto_kick_up);self.assertFalse(cmd.kick_up)
        self.assertFalse(cmd.auto_kick_forward);self.assertFalse(cmd.kick_forward)


if __name__=='__main__':unittest.main()
