"""Every chain store location in one state: brand, category, address, opening hours and the store page.

    python recipes/stores_by_state.py
    python recipes/stores_by_state.py --list /data/store-locations/state/florida
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from specstream_lists import recipe  # noqa: E402

recipe('/data/store-locations/state/texas', ['Brand', 'Address', 'City', 'State', 'ZIP', 'Category'])
