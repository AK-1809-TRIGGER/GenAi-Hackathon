"""Optional dashboard integration smoke test (requires requirements.txt)."""
import unittest
from pathlib import Path
try:
    from streamlit.testing.v1 import AppTest
except ImportError:
    AppTest = None

APP = Path(__file__).resolve().parents[1] / "ui" / "app.py"

@unittest.skipIf(AppTest is None, "Install requirements.txt to test the dashboard")
class DashboardTests(unittest.TestCase):
    def test_replay_controls(self):
        app = AppTest.from_file(str(APP), default_timeout=30).run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual({m.label: m.value for m in app.metric}["Claims processed"], "49")
        app.slider[0].set_value(3)
        app.run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual({m.label: m.value for m in app.metric}["Stored beliefs"], "3")
        app.slider[1].set_value(0)
        app.run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual({m.label: m.value for m in app.metric}["Claims processed"], "0")
        self.assertEqual({m.label: m.value for m in app.metric}["Stored beliefs"], "0")

    def test_read_only_public_fixture_disclosure_and_filter(self):
        app = AppTest.from_file(str(APP), default_timeout=30).run()
        self.assertEqual(len(app.exception), 0)
        self.assertIn("not current factual assertions", app.info[0].value)
        self.assertTrue(any("No uploads, credentials" in caption.value for caption in app.caption))
        label = next(box for box in app.selectbox if box.label == "Evidence label")
        label.set_value("REFUTES")
        app.run()
        self.assertEqual(len(app.exception), 0)
        refuted = app.dataframe[-1].value
        self.assertGreater(len(refuted), 0)
        self.assertEqual(set(refuted["label"]), {"REFUTES"})

if __name__ == "__main__":
    unittest.main()
