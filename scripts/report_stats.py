#!/usr/bin/env python3
"""Summarize answer logs by class and question."""
import argparse
import collections
import csv
import sys

try:
    from scripts import stats_store
except ModuleNotFoundError:
    import stats_store


def main(directory, export_csv=False, aggregate_csv=False):
    if export_csv:
        records = stats_store.raw_snapshot(directory)
        writer = csv.writer(sys.stdout, lineterminator='\n')
        writer.writerow(('time_utc', 'class', 'question_id', 'correct', 'has_figure'))
        writer.writerows(records)
        return
    counts = stats_store.snapshot(directory)
    if aggregate_csv:
        writer = csv.writer(sys.stdout, lineterminator='\n')
        writer.writerow(('date_utc', 'class', 'question_id', 'attempts', 'correct'))
        for (day, cls, question), (attempts, correct) in sorted(counts.items()):
            writer.writerow((day, cls, question, attempts, correct))
        return
    totals = collections.defaultdict(lambda: [0, 0])
    for (_, cls, question), (attempts, correct) in counts.items():
        for key in ((cls, '*'), (cls, question)):
            totals[key][0] += attempts
            totals[key][1] += correct
    rows = [('Class', 'Question', 'Attempts', 'Correct', 'Success')]
    for (cls, question), (attempts, correct) in sorted(totals.items()):
        rows.append((cls, question, str(attempts), str(correct), f'{correct / attempts:.1%}'))
    widths = [max(len(row[i]) for row in rows) for i in range(5)]
    for row in rows:
        print('  '.join(value.ljust(widths[i]) if i < 2 else value.rjust(widths[i])
                        for i, value in enumerate(row)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Summarize or export answer statistics.')
    parser.add_argument('directory', help='directory containing answer logs')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--csv', action='store_true', help='export individual answers (requires all retained logs)')
    group.add_argument('--aggregate-csv', action='store_true', help='export aggregate counts by day, class, and question')
    args = parser.parse_args()
    try:
        main(args.directory, args.csv, args.aggregate_csv)
    except (OSError, ValueError) as exc:
        print(f'Statistics report failed: {exc}', file=sys.stderr)
        sys.exit(1)
