#!/usr/bin/env python3
"""Summarize answer logs by class and question."""
import collections
import json
from pathlib import Path
import sys


def main(directory):
    totals = collections.defaultdict(lambda: [0, 0])
    for path in sorted(Path(directory).glob('answers-*.jsonl')):
        with path.open(encoding='utf-8') as log:
            for line in log:
                try:
                    event = json.loads(line)
                    if event['v'] != 1 or type(event['ok']) is not bool:
                        continue
                    license_class = {'technician': 'T', 'general': 'G', 'extra': 'E'}.get(event['c'], event['c'])
                    for key in ((license_class, '*'), (license_class, event['q'])):
                        totals[key][0] += 1
                        totals[key][1] += event['ok']
                except (ValueError, KeyError, TypeError):
                    print(f'Skipping invalid record in {path}', file=sys.stderr)
    print('Class\tQuestion\tAttempts\tCorrect\tSuccess')
    for (license_class, question), (attempts, correct) in sorted(totals.items()):
        print(f'{license_class}\t{question}\t{attempts}\t{correct}\t{correct / attempts:.1%}')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python3 scripts/report_stats.py STATS_DIRECTORY')
    main(sys.argv[1])
