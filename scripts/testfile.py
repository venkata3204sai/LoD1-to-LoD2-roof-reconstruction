"""
Quick sanity check: load a single tile, run feature extraction + filtering,
and print the building counts and roof-type class distribution.

Handy for confirming the parser and feature pipeline work on a new tile
before running the full pipeline.

Usage:
    Run from the repository root (so the relative ``data/`` path resolves):
        python scripts/testfile.py                          # default tile
        python scripts/testfile.py data/9-560-628.city.json # any tile
"""

import os
import sys
from collections import Counter

# This script lives in scripts/; add the repository root (its parent) to the
# import path so the pipeline modules can be imported.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cityjson_parser import CityJSONParser
from feature_extraction import process_tile, filter_buildings

# Default: a training tile from the README's tile list.
tile_path = sys.argv[1] if len(sys.argv) > 1 else 'data/9-564-628.city.json'
if not os.path.exists(tile_path):
    sys.exit(f'Tile not found: {tile_path}. '
             'Download it from https://3dbag.nl/en/download (see README, "Data").')

parser = CityJSONParser(tile_path)
buildings = process_tile(parser)
filtered = filter_buildings(buildings)

print(f'Total buildings: {len(buildings)}')
print(f'After filtering: {len(filtered)}')

distribution = Counter(b.get('roof_type', 'Unknown') for b in filtered)
print(f'Class distribution: {dict(distribution)}')