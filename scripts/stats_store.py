"""Consistent answer-log snapshots and crash-safe historical reduction."""
from collections import defaultdict
from contextlib import contextmanager
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import re
import sys
import tempfile

FILE = re.compile(r'answers-(\d{4})-(\d{2})\.jsonl\Z')
QUESTION = re.compile(r'[A-Za-z0-9]{1,20}\Z')
CLASSES = {'technician': 'T', 'general': 'G', 'extra': 'E', 'T': 'T', 'G': 'G', 'E': 'E'}


@contextmanager
def lock(directory, exclusive=False):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / '.stats.lock').open('a') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def valid_filename(name):
    match = FILE.fullmatch(name) if isinstance(name, str) else None
    return bool(match and 1 <= int(match[1]) <= 9999 and 1 <= int(match[2]) <= 12)


def read_summary(directory):
    path = Path(directory) / 'summary.json'
    if not path.exists():
        return {'v': 2, 'files': [], 'counts': []}
    try:
        with path.open(encoding='utf-8') as handle:
            data = json.load(handle)
        if not isinstance(data, dict) or type(data.get('v')) is not int or data['v'] != 2:
            raise ValueError('unsupported format')
        files, counts = data['files'], data['counts']
        if (not isinstance(files, list) or any(not valid_filename(f) for f in files)
                or len(set(files)) != len(files) or not isinstance(counts, list)):
            raise ValueError('invalid file list or counts')
        keys = set()
        for row in counts:
            if not isinstance(row, dict):
                raise ValueError('invalid count')
            day, cls, question = row['date'], row['class'], row['question']
            parsed = dt.date.fromisoformat(day)
            if (parsed.isoformat() != day or cls not in ('T', 'G', 'E')
                    or not isinstance(question, str) or not QUESTION.fullmatch(question)
                    or type(row['attempts']) is not int
                    or type(row['correct']) is not int or row['attempts'] <= 0
                    or not 0 <= row['correct'] <= row['attempts']):
                raise ValueError('invalid count')
            key = (day, cls, question)
            if key in keys:
                raise ValueError('duplicate count')
            keys.add(key)
        return data
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        raise ValueError(f'Cannot read statistics summary {path}: {exc}') from exc


def read_events(path, strict=False):
    with path.open(encoding='utf-8') as handle:
        for number, line in enumerate(handle, 1):
            try:
                event = json.loads(line)
                if (not isinstance(event, dict) or type(event.get('v')) is not int or event['v'] != 1
                        or type(event.get('ok')) is not bool or type(event.get('fig')) is not bool
                        or not isinstance(event.get('c'), str) or event['c'] not in CLASSES
                        or not isinstance(event.get('q'), str) or not QUESTION.fullmatch(event['q'])
                        or not isinstance(event.get('at'), str)):
                    raise ValueError('invalid fields')
                stamp = dt.datetime.fromisoformat(event['at'])
                yield event['at'], CLASSES[event['c']], event['q'], event['ok'], event['fig'], stamp
            except (ValueError, TypeError, KeyError) as exc:
                message = f'Invalid record in {path} line {number}: {exc}'
                if strict:
                    raise ValueError(message) from exc
                print(f'Skipping invalid record in {path} line {number}', file=sys.stderr)


def day_of(stamp):
    return (stamp.astimezone(dt.timezone.utc) if stamp.tzinfo else stamp).date().isoformat()


def add_event(counts, event):
    _, cls, question, correct, _, stamp = event
    value = counts[(day_of(stamp), cls, question)]
    value[0] += 1
    value[1] += correct


def summary_counts(summary):
    counts = defaultdict(lambda: [0, 0])
    for row in summary['counts']:
        counts[(row['date'], row['class'], row['question'])] = [row['attempts'], row['correct']]
    return counts


def snapshot(directory):
    with lock(directory):
        summary = read_summary(directory)
        counts = summary_counts(summary)
        for path in sorted(Path(directory).glob('answers-*.jsonl')):
            if path.name not in summary['files']:
                for event in read_events(path):
                    add_event(counts, event)
        return dict(counts)


def raw_snapshot(directory):
    with lock(directory):
        summary = read_summary(directory)
        missing = [name for name in summary['files'] if not (Path(directory) / name).is_file()]
        if missing:
            raise ValueError('Individual-event CSV is incomplete; restore archived logs: ' + ', '.join(missing))
        return [event[:5] for path in sorted(Path(directory).glob('answers-*.jsonl')) for event in read_events(path)]


def append(directory, event):
    directory = Path(directory)
    with lock(directory, exclusive=True):
        summary = read_summary(directory)
        stamp = dt.datetime.fromisoformat(event['at']).astimezone(dt.timezone.utc)
        name = f'answers-{stamp:%Y-%m}.jsonl'
        if name in summary['files']:
            raise ValueError(f'Cannot append to already reduced file {name}.')
        with (directory / name).open('a', encoding='utf-8') as handle:
            handle.write(json.dumps(event, separators=(',', ':')) + '\n')
            handle.flush()


def reduce(directory, now=None):
    directory = Path(directory)
    today = (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc).date()
    cutoff_month = (today - dt.timedelta(days=29)).strftime('%Y-%m')
    with lock(directory, exclusive=True):
        summary = read_summary(directory)
        counts = summary_counts(summary)
        incorporated = set(summary['files'])
        eligible = []
        for path in sorted(directory.glob('answers-*.jsonl')):
            if not valid_filename(path.name):
                raise ValueError(f'Invalid statistics filename: {path.name}')
            if path.name not in incorporated and path.name[8:15] < cutoff_month:
                eligible.append(path)
        for path in eligible:
            for event in read_events(path, strict=True):
                if day_of(event[5])[:7] != path.name[8:15]:
                    raise ValueError(f'Event date does not match filename: {path.name}')
                add_event(counts, event)
        if eligible:
            incorporated.update(path.name for path in eligible)
            rows = [dict(date=day, **{'class': cls}, question=q, attempts=value[0], correct=value[1])
                    for (day, cls, q), value in sorted(counts.items())]
            data = {'v': 2, 'files': sorted(incorporated), 'counts': rows}
            temp_name = None
            try:
                with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=directory, prefix='.summary-', delete=False) as handle:
                    temp_name = handle.name
                    json.dump(data, handle, separators=(',', ':'))
                    handle.write('\n')
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temp_name, directory / 'summary.json')
                temp_name = None
                sync_directory(directory)
            finally:
                if temp_name is not None:
                    os.unlink(temp_name)
        return len(eligible)


def sync_directory(directory):
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
