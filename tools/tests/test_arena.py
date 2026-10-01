import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from arena import arena_event

class ArenaTests(unittest.TestCase):
    def test_crossing_scores_once_not_just_sitting_behind_line(self):
        self.assertEqual(arena_event((2200,0),(2310,30)),'goal-blue')
        self.assertIsNone(arena_event((2310,30),(2320,35)))
        self.assertEqual(arena_event((-2200,0),(-2310,30)),'goal-yellow')
    def test_marked_lines_are_physical_bounds(self):
        self.assertEqual(arena_event((2000,800),(2400,850)),'escape')
        self.assertEqual(arena_event((1000,1400),(1000,1670)),'escape')
        self.assertEqual(arena_event((1000,1400),(1000,1670),boards=False),'out')
    def test_outside_physical_arena_is_explicit_escape(self):
        self.assertEqual(arena_event((2200,800),(2600,900)),'escape')
    def test_goal_uses_crossing_y_not_final_frame_y(self):
        self.assertIsNone(arena_event((2250,600),(2300,100)))
