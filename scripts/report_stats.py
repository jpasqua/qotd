#!/usr/bin/env python3
"""Summarize answer logs by class and question."""
import collections
import argparse
import csv
import datetime as dt
import json
from pathlib import Path
import re
import sys


def events(directory):
    for path in sorted(Path(directory).glob('answers-*.jsonl')):
        with path.open(encoding='utf-8') as log:
            for line in log:
                try:
                    event = json.loads(line)
                    if event['v'] != 1 or type(event['ok']) is not bool:
                        continue
                    license_class = {'technician': 'T', 'general': 'G', 'extra': 'E'}.get(event['c'], event['c'])
                    if (license_class not in ('T', 'G', 'E') or not isinstance(event['q'], str)
                            or not re.fullmatch(r'[A-Za-z0-9]{1,20}', event['q'])
                            or type(event['fig']) is not bool or not isinstance(event['at'], str)):
                        raise ValueError('Invalid record')
                    dt.datetime.fromisoformat(event['at'])
                    yield event['at'], license_class, event['q'], event['ok'], event['fig']
                except (ValueError, KeyError, TypeError):
                    print(f'Skipping invalid record in {path}', file=sys.stderr)


def main(directory, export_csv=False):
    if export_csv:
        writer = csv.writer(sys.stdout, lineterminator='\n')
        writer.writerow(('time_utc', 'class', 'question_id', 'correct', 'has_figure'))
        writer.writerows(events(directory))
        return
    totals = collections.defaultdict(lambda: [0, 0])
    for _, license_class, question, correct, _ in events(directory):
        for key in ((license_class, '*'), (license_class, question)):
            totals[key][0] += 1
            totals[key][1] += correct
    rows = [('Class', 'Question', 'Attempts', 'Correct', 'Success')]
    for (license_class, question), (attempts, correct) in sorted(totals.items()):
        rows.append((str(license_class), str(question), str(attempts), str(correct), f'{correct / attempts:.1%}'))
    widths = [max(len(row[i]) for row in rows) for i in range(5)]
    for row in rows:
        print('  '.join(value.ljust(widths[i]) if i < 2 else value.rjust(widths[i])
                        for i, value in enumerate(row)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Summarize or export answer statistics.')
    parser.add_argument('directory', help='directory containing answer logs')
    parser.add_argument('--csv', action='store_true', help='export individual answers as CSV to standard output')
    args = parser.parse_args()
    main(args.directory, args.csv)
