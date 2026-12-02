"""One kind of chain location in one city, such as gas stations in Houston.

    python recipes/city_category.py
    python recipes/city_category.py --list /data/chain-locations/brand/shell/houston-tx
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from specstream_lists import recipe  # noqa: E402

recipe('/data/chain-locations/category/gas-stations/houston-tx', ['Brand', 'Address', 'City', 'State', 'ZIP', 'Category'])
