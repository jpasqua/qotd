import datetime as dt
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import app
import stats_dashboard


class DashboardTests(unittest.TestCase):
    def test_period_totals_and_question_section(self):
        with tempfile.TemporaryDirectory() as directory:
            records = [
                {'v': 1, 'at': '2026-11-29T12:00:00+00:00', 'c': 'T', 'q': 'T1A01', 'ok': True, 'fig': False},
                {'v': 1, 'at': '2026-11-28T12:00:00+00:00', 'c': 'T', 'q': 'T1A01', 'ok': True, 'fig': False},
                {'v': 1, 'at': '2026-12-28T12:00:00+00:00', 'c': 'general', 'q': 'G1A01', 'ok': False, 'fig': True},
                {'v': 1, 'at': '2026-12-29T12:00:00+00:00', 'c': 'E', 'q': 'E1A01', 'ok': True, 'fig': False},
            ]
            (Path(directory) / 'answers-2026-12.jsonl').write_text('\n'.join(map(json.dumps, records)))
            now = dt.datetime(2026, 12, 28, tzinfo=dt.timezone.utc)
            page = stats_dashboard.render(directory, '30', now).decode()
            self.assertIn('<strong>2</strong> attempts', page)
            self.assertIn('<strong>50.0%</strong> success', page)
            self.assertIn('Technician', page)
            self.assertIn('General', page)
            self.assertIn('2026-11-29', page)
            self.assertNotIn('2026-11-28', page)
            self.assertNotIn('2026-12-29', page)
            questions = stats_dashboard.render(directory, '30', now, 'questions').decode()
            self.assertIn('Technician', questions)
            self.assertIn('General', questions)
            self.assertIn('Extra', stats_dashboard.render(directory, now=now, section='questions').decode())
            self.assertIn('T1A01', questions)
            self.assertIn('G1A01', questions)
            self.assertNotIn('E1A01', questions)
            self.assertIn('100.0%', questions)
            self.assertIn('0.0%', questions)
            self.assertIn('<strong>4</strong> attempts', stats_dashboard.render(directory, now=now).decode())

    def test_daily_chart_scales_and_labels_class_segments(self):
        counts = {('2026-12-28', 'T', 'T1A01'): [2, 1],
                  ('2026-12-28', 'G', 'G1A01'): [1, 1],
                  ('2026-12-28', 'E', 'E1A01'): [1, 0],
                  ('2026-12-27', 'E', 'E1A01'): [2, 1]}
        with patch('stats_dashboard.snapshot', return_value=counts):
            page = stats_dashboard.render('unused').decode()
        self.assertIn('Technician: 2, General: 1, Extra: 1', page)
        self.assertIn('class="segment class-T" style="width:50.0000%"', page)
        self.assertIn('class="segment class-G" style="width:25.0000%"', page)
        self.assertIn('class="segment class-E" style="width:25.0000%"', page)
        self.assertIn('Technician: 0, General: 0, Extra: 2', page)
        self.assertIn('class="segment class-E" style="width:50.0000%"', page)
        self.assertIn('aria-label="Class colors"', page)
        self.assertIn('Technician: 33.3%', page)
        self.assertIn('General: 16.7%', page)
        self.assertIn('Extra: 50.0%', page)

    def test_routing_empty_data_and_invalid_parameters(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {'QOTD_STATS_DIR': directory}), patch.object(app, 'dashboard_authorization', return_value=None):
            def request(query):
                status = []
                body = b''.join(app.application({'PATH_INFO': '/', 'QUERY_STRING': query}, lambda s, h: status.append(s)))
                return status[0], body.decode()
            status, body = request('view=stats')
            self.assertEqual(status, '200 OK')
            self.assertIn('No answers in this period.', body)
            self.assertNotIn('Share of attempts', body)
            self.assertIn('By question', body)
            status, body = request('view=stats&section=questions')
            self.assertEqual(status, '200 OK')
            self.assertIn('No answers in this period.', body)
            self.assertEqual(request('view=stats&period=invalid')[0], '400 Bad Request')
            self.assertEqual(request('view=stats&section=invalid')[0], '400 Bad Request')
            self.assertNotIn('Question answer statistics', request('')[1])


if __name__ == '__main__':
    unittest.main()
