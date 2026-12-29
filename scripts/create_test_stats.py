#!/usr/bin/env python3
"""Create a small, isolated set of synthetic answer logs for local testing."""
import argparse
import datetime as dt
import json
from pathlib import Path


def previous_month(day):
    return day.replace(day=1) - dt.timedelta(days=1)


def main(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    today = dt.datetime.now(dt.timezone.utc).date()
    first = today - dt.timedelta(days=29)
    older = previous_month(first)
    oldest = previous_month(older)
    samples = [
        (oldest, 'T', 'T1A01', True, False),
        (older, 'G', 'G1A01', False, True),
        (first, 'E', 'E1A01', True, False),
        (today, 'T', 'T1A01', False, True),
        (today, 'T', 'T1A01', True, False),
    ]
    for day, cls, question, correct, fig in samples:
        event = {'v': 1, 'at': f'{day.isoformat()}T12:00:00+00:00', 'c': cls,
                 'q': question, 'ok': correct, 'fig': fig}
        with (directory / f'answers-{day:%Y-%m}.jsonl').open('a', encoding='utf-8') as handle:
            handle.write(json.dumps(event, separators=(',', ':')) + '\n')
    print(f'Created {len(samples)} synthetic events in {directory}.')
    print(f'Protected UTC dates: {first} through {today}; older full months are eligible.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', help='new directory to create (must not already exist)')
    main(parser.parse_args().directory)
