import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'streaming'))
from model import event,RATES
class TestModel(unittest.TestCase):
    def test_events(self):
        events=[event() for _ in range(100)]
        self.assertEqual(len({e['event_id'] for e in events}),100)
        for e in events:
            self.assertIn(e['kind'],RATES); self.assertGreater(e['units'],0); self.assertEqual(e['source'],'SIMULATED')
if __name__=='__main__': unittest.main()
