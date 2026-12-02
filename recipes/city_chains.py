"""Every chain store and restaurant in one city: brand, category, address and the store page.

    python recipes/city_chains.py
    python recipes/city_chains.py --list /data/chain-locations/city/chicago-il
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from specstream_lists import recipe  # noqa: E402

recipe('/data/chain-locations/city/houston-tx', ['Brand', 'Address', 'City', 'State', 'ZIP', 'Category'])
