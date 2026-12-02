"""Every US location of one brand: address, city, state, ZIP, opening hours and the store page.

    python recipes/brand_locations.py
    python recipes/brand_locations.py --list /data/store-locations/brand-in-state/dollar-general/texas
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from specstream_lists import recipe  # noqa: E402

recipe('/data/store-locations/brand/starbucks', ['Brand', 'Address', 'City', 'State', 'ZIP', 'Category'])
