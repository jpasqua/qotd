import datetime as dt
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app


class AppTests(unittest.TestCase):
    def test_pool_expiry_inclusive_and_rollover(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(app, 'DATA', Path(directory)):
            for date in ('2026-06-30', '2030-06-30'):
                (Path(directory) / f'technician_{date}.json').write_text('[]')
            self.assertEqual(app.active_pool('technician', dt.date(2026, 6, 30)).name, 'technician_2026-06-30.json')
            self.assertEqual(app.active_pool('technician', dt.date(2026, 7, 1)).name, 'technician_2030-06-30.json')
            with self.assertRaises(ValueError):
                app.active_pool('technician', dt.date(2030, 7, 1))

    def test_figure_detection_and_unavailable_exclusion(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(app, 'FIGURES', Path(directory)):
            q = {'question': 'What is shown in figure G7-1?', 'answers': []}
            self.assertEqual(app.figure_for(q), (True, None))
            (Path(directory) / 'G7-1.png').write_bytes(b'image')
            self.assertEqual(app.figure_for(q), (True, 'G7-1.png'))
            self.assertEqual(app.figure_for({'question': 'Hello', 'answers': [], 'figure': '../secret.png'}), (True, None))

    def test_real_pools_and_api(self):
        for license_class in app.CLASSES:
            q = app.choose_question(license_class, False)
            self.assertEqual(len(q['answers']), 4)
            self.assertIsNone(q['figure'])
        status = []
        body = b''.join(app.application({'PATH_INFO': '/api/question', 'QUERY_STRING': 'class=general&allowfigs=false'}, lambda s, h: status.append(s)))
        self.assertEqual(status[0], '200 OK')
        self.assertIn('correct', json.loads(body))

    def test_mount_redirect_preserves_query(self):
        output = []
        app.application({'PATH_INFO': '', 'SCRIPT_NAME': '/qotd', 'QUERY_STRING': 'allowfigs=false'}, lambda s, h: output.append((s, dict(h))))
        self.assertEqual(output[0][1]['Location'], '/qotd/?allowfigs=false')


if __name__ == '__main__':
    unittest.main()
