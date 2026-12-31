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
    def test_answer_logging_and_validation(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {'QOTD_STATS_DIR': directory}):
            payload = json.dumps({'c': 'general', 'q': 'G1A01', 'ok': True, 'fig': False}).encode()
            environ = {'PATH_INFO': '/api/answer', 'REQUEST_METHOD': 'POST', 'CONTENT_LENGTH': str(len(payload)), 'wsgi.input': io.BytesIO(payload)}
            status = []
            app.application(environ, lambda s, h: status.append(s))
            self.assertEqual(status[0], '200 OK')
            record = json.loads(next(Path(directory).glob('*.jsonl')).read_text())
            self.assertEqual((record['c'], record['q'], record['ok'], record['fig']), ('G', 'G1A01', True, False))
            environ['wsgi.input'] = io.BytesIO(b'{}')
            environ['CONTENT_LENGTH'] = '2'
            app.application(environ, lambda s, h: status.append(s))
            self.assertEqual(status[-1], '400 Bad Request')

    def test_pool_expiry_inclusive_and_rollover(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(app, 'DATA', Path(directory)):
            for date in ('2026-06-30', '2030-06-30'):
                pool_directory = Path(directory) / f'technician_{date}'
                pool_directory.mkdir()
                (pool_directory / 'technician.json').write_text('[]')
            self.assertEqual(app.active_pool('technician', dt.date(2026, 6, 30)).parent.name, 'technician_2026-06-30')
            self.assertEqual(app.active_pool('technician', dt.date(2026, 7, 1)).parent.name, 'technician_2030-06-30')
            with self.assertRaises(ValueError):
                app.active_pool('technician', dt.date(2030, 7, 1))

    def test_explicit_figure_is_loaded_from_its_pool_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            pool_directory = Path(directory)
            (pool_directory / 'g7-1.png').write_bytes(b'image')
            self.assertEqual(app.figure_for({'question': 'Figure G7-1', 'answers': [], 'figure': ''}, pool_directory), (False, None))
            self.assertEqual(app.figure_for({'question': 'Hello', 'answers': [], 'figure': 'g7-1.png'}, pool_directory), (True, 'g7-1.png'))
            self.assertEqual(app.figure_for({'question': 'Hello', 'answers': [], 'figure': '../secret.png'}, pool_directory), (True, None))

    def test_real_pools_and_api(self):
        for license_class in app.CLASSES:
            q = app.choose_question(license_class, False)
            self.assertEqual(len(q['answers']), 4)
            self.assertIsNone(q['figure'])
        status = []
        body = b''.join(app.application({'PATH_INFO': '/api/question', 'QUERY_STRING': 'class=general&allowfigs=false'}, lambda s, h: status.append(s)))
        self.assertEqual(status[0], '200 OK')
        self.assertIn('correct', json.loads(body))

    def test_figure_only_selects_a_question_with_a_figure(self):
        question = app.choose_question('technician', figure_only=True)
        self.assertIsNotNone(question['figure'])

    def test_mount_redirect_preserves_query(self):
        output = []
        app.application({'PATH_INFO': '', 'SCRIPT_NAME': '/qotd', 'QUERY_STRING': 'allowfigs=false'}, lambda s, h: output.append((s, dict(h))))
        self.assertEqual(output[0][1]['Location'], '/qotd/?allowfigs=false')

    def test_figure_endpoint_uses_current_class_pool(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(app, 'DATA', Path(directory)):
            pool_directory = Path(directory) / 'technician_2030-06-30'
            pool_directory.mkdir()
            (pool_directory / 'technician.json').write_text('[]')
            (pool_directory / 't-1.png').write_bytes(b'image')
            status = []
            body = b''.join(app.application({'PATH_INFO': '/figures/technician/t-1.png', 'QUERY_STRING': ''}, lambda s, h: status.append(s)))
            self.assertEqual(status[0], '200 OK')
            self.assertEqual(body, b'image')

    def test_figure_viewer_assets_are_served(self):
        for path in ('/figure-view', '/static/figure-view.js'):
            status = []
            body = b''.join(app.application({'PATH_INFO': path, 'QUERY_STRING': ''}, lambda s, h: status.append(s)))
            self.assertEqual(status[0], '200 OK')
            self.assertTrue(body)


if __name__ == '__main__':
    unittest.main()
