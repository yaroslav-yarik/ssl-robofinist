import json,tempfile,unittest
from pathlib import Path
from runtime_tuning import read_tuning,drawing_target
from baseline_3v3 import velocity_step

class TuningTests(unittest.TestCase):
    def test_file_changes_are_read_and_invalid_values_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'tuning.json'
            path.write_text(json.dumps({'angular_multiplier':1.2,'goalkeeper_linear_multiplier':1.2}))
            self.assertEqual(read_tuning(path)['angular_multiplier'],1.2)
            path.write_text(json.dumps({'angular_multiplier':1.3,'goalkeeper_linear_multiplier':float('nan')}))
            result=read_tuning(path)
            self.assertEqual(result['angular_multiplier'],1.3)
            self.assertEqual(result['goalkeeper_linear_multiplier'],1.2)
    def test_keeper_speed_grows_without_growing_acceleration(self):
        self.assertEqual(velocity_step((1200,0),(0,0),1,limit=1200),(1200.,0.))
        self.assertEqual(velocity_step((1200,0),(0,0),.02,limit=1200),(48.,0.))
        self.assertEqual(velocity_step((1200,0),(0,0),1),(1000.,0.))
    def test_moving_without_target_does_not_crash_field_view(self):
        for target in (None,[],[1],[float('nan'),0]):
            self.assertIsNone(drawing_target({'state':'moving','target':target}))
        self.assertEqual(drawing_target({'state':'moving','target':[10,20]}),[10,20])
        self.assertIsNone(drawing_target({'state':'paused','target':[10,20]}))

if __name__=='__main__':unittest.main()
