#!/usr/bin/env python3
"""Reduce completed monthly answer logs into a durable summary."""
import argparse
import sys

from stats_store import reduce

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory', help='statistics directory')
args = parser.parse_args()
try:
    processed = reduce(args.directory)
    print(f'Incorporated {processed} monthly files; original logs retained.')
except (OSError, ValueError) as exc:
    print(f'Reduction failed: {exc}', file=sys.stderr)
    sys.exit(1)
