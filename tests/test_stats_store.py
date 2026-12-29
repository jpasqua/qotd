import datetime as dt
import json
import multiprocessing
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import stats_store

NOW = dt.datetime(2027, 1, 31, tzinfo=dt.timezone.utc)


def record(at='2026-12-31T23:00:00+00:00', ok=True, fig=False):
    return {'v': 1, 'at': at, 'c': 'T', 'q': 'T1A01', 'ok': ok, 'fig': fig}


def write_records(path, records):
    path.write_text(''.join(json.dumps(row) + '\n' for row in records))


def child_append(directory, ready):
    ready.set()
    stats_store.append(directory, record())


class StoreTests(unittest.TestCase):
    def test_whole_month_cutoff_and_retained_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old = root / 'answers-2026-12.jsonl'
            current = root / 'answers-2027-01.jsonl'
            write_records(old, [record(), record(ok=False, fig=True)])
            write_records(current, [record('2027-01-01T00:00:00+00:00'), record('2027-01-02T00:00:00+00:00')])
            before = stats_store.snapshot(root)
            self.assertEqual(stats_store.reduce(root, NOW), 1)
            self.assertEqual(stats_store.snapshot(root), before)
            self.assertTrue(old.exists())
            self.assertTrue(current.exists())
            summary = stats_store.read_summary(root)
            self.assertEqual(summary['files'], [old.name])
            self.assertEqual(summary['counts'][0]['attempts'], 2)
            self.assertNotIn('fig', summary['counts'][0])
            self.assertEqual(stats_store.reduce(root, NOW), 0)
            with self.assertRaisesRegex(ValueError, 'already reduced'):
                stats_store.append(root, record())
            self.assertEqual(len(stats_store.raw_snapshot(root)), 4)
            script = Path(__file__).resolve().parents[1] / 'scripts' / 'report_stats.py'
            result = subprocess.run([sys.executable, str(script), directory, '--csv'], capture_output=True, text=True, check=True)
            self.assertEqual(len(result.stdout.splitlines()), 5)
            result = subprocess.run([sys.executable, str(script), directory, '--aggregate-csv'], capture_output=True, text=True, check=True)
            self.assertIn('2026-12-31,T,T1A01,2,1', result.stdout)
            old.unlink()  # Simulate the user moving an incorporated log to an archive.
            self.assertEqual(stats_store.snapshot(root), before)
            with self.assertRaisesRegex(ValueError, 'restore archived logs'):
                stats_store.raw_snapshot(root)

    def test_exact_month_boundary_and_newly_discovered_older_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            january = root / 'answers-2027-01.jsonl'
            write_records(january, [record('2027-01-31T00:00:00+00:00')])
            self.assertEqual(stats_store.reduce(root, dt.datetime(2027, 3, 1, tzinfo=dt.timezone.utc)), 0)
            self.assertEqual(stats_store.reduce(root, dt.datetime(2027, 3, 2, tzinfo=dt.timezone.utc)), 1)
            november = root / 'answers-2026-11.jsonl'
            write_records(november, [record('2026-11-15T00:00:00+00:00')])
            self.assertEqual(stats_store.reduce(root, dt.datetime(2027, 3, 2, tzinfo=dt.timezone.utc)), 1)
            self.assertEqual(stats_store.read_summary(root)['files'], [november.name, january.name])
            self.assertEqual(sum(v[0] for v in stats_store.snapshot(root).values()), 2)
            self.assertEqual(stats_store.reduce(root, dt.datetime(2027, 3, 2, tzinfo=dt.timezone.utc)), 0)

    def test_invalid_source_and_invalid_summary_fail_without_modification(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old = root / 'answers-2026-12.jsonl'
            old.write_text(json.dumps(record()) + '\ninvalid\n')
            with self.assertRaisesRegex(ValueError, 'Invalid record'):
                stats_store.reduce(root, NOW)
            self.assertTrue(old.exists())
            self.assertFalse((root / 'summary.json').exists())
            (root / 'summary.json').write_text('{invalid')
            with self.assertRaisesRegex(ValueError, 'Cannot read statistics summary'):
                stats_store.snapshot(root)
            with self.assertRaises(ValueError):
                stats_store.reduce(root, NOW)
            self.assertTrue(old.exists())

    def test_interruption_before_and_after_replace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old = root / 'answers-2026-12.jsonl'
            write_records(old, [record()])
            with patch('scripts.stats_store.os.replace', side_effect=OSError('failed')):
                with self.assertRaises(OSError):
                    stats_store.reduce(root, NOW)
            self.assertFalse((root / 'summary.json').exists())
            self.assertTrue(old.exists())
            with patch('scripts.stats_store.sync_directory', side_effect=OSError('interrupted')):
                with self.assertRaises(OSError):
                    stats_store.reduce(root, NOW)
            self.assertTrue(old.exists())
            self.assertEqual(sum(value[0] for value in stats_store.snapshot(root).values()), 1)
            self.assertEqual(stats_store.reduce(root, NOW), 0)
            self.assertTrue(old.exists())

    def test_writer_waits_for_shared_reader_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            ready = multiprocessing.Event()
            with stats_store.lock(directory):
                process = multiprocessing.Process(target=child_append, args=(directory, ready))
                process.start()
                self.assertTrue(ready.wait(5))
                process.join(0.2)
                self.assertTrue(process.is_alive())
            process.join(5)
            self.assertEqual(process.exitcode, 0)
            self.assertEqual(sum(v[0] for v in stats_store.snapshot(directory).values()), 1)

    def test_event_month_must_match_filename(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'answers-2026-12.jsonl'
            write_records(path, [record('2027-01-01T00:00:00+00:00')])
            with self.assertRaisesRegex(ValueError, 'does not match'):
                stats_store.reduce(directory, NOW)
            self.assertTrue(path.exists())


if __name__ == '__main__':
    unittest.main()
