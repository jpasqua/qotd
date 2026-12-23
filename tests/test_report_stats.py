import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ReportTests(unittest.TestCase):
    def test_csv_export_and_summary(self):
        script = Path(__file__).resolve().parents[1] / 'scripts' / 'report_stats.py'
        with tempfile.TemporaryDirectory() as directory:
            records = [
                {'v': 1, 'at': '2026-12-23T18:42:21+00:00', 'c': 'technician', 'q': 'T1A01', 'ok': True, 'fig': False},
                {'v': 1, 'at': '2026-12-23T18:43:00+00:00', 'c': 'T', 'q': 'T1A01', 'ok': False, 'fig': True},
                {'v': 1, 'at': '=malicious', 'c': 'T', 'q': 'T1A01', 'ok': True, 'fig': False},
            ]
            (Path(directory) / 'answers-2026-12.jsonl').write_text('\n'.join(map(json.dumps, records)))
            result = subprocess.run([sys.executable, str(script), directory, '--csv'], capture_output=True, text=True, check=True)
            rows = list(csv.reader(io.StringIO(result.stdout)))
            self.assertEqual(rows[0], ['time_utc', 'class', 'question_id', 'correct', 'has_figure'])
            self.assertEqual(rows[1:], [['2026-12-23T18:42:21+00:00', 'T', 'T1A01', 'True', 'False'],
                                        ['2026-12-23T18:43:00+00:00', 'T', 'T1A01', 'False', 'True']])
            self.assertIn('Skipping invalid record', result.stderr)
            summary = subprocess.run([sys.executable, str(script), directory], capture_output=True, text=True, check=True)
            self.assertIn('50.0%', summary.stdout)


if __name__ == '__main__':
    unittest.main()
