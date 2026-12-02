"""Chain fast food restaurants across the United States: brand, address, city, state, ZIP, opening hours and the store page.

    python recipes/fast_food.py
    python recipes/fast_food.py --list /data/store-locations/category-in-state/fast-food/texas
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from specstream_lists import recipe  # noqa: E402

recipe('/data/store-locations/category/fast-food', ['Brand', 'Address', 'City', 'State', 'ZIP', 'Category'])
