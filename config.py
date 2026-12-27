"""All settings in one place. Change values here, not in the scripts."""
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
OUTPUTS = ROOT / "outputs"

YEAR = 2025
MONTHS = range(3, 11)  # March to October

# Study area north of Freising, at the edge of the Hallertau hop region.
# Coordinates are metres in UTM zone 32N (EPSG:32632): west, south, east, north.
AREA = (700200, 5364000, 712200, 5380000)
UTM = "EPSG:32632"

# Sentinel-2 tile that covers the area, on the public AWS bucket (no account needed).
TILE = "32/U/QU"
BUCKET = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"

# Thuenen Institute crop type map, 10 m pixels, CC BY 4.0.
CROP_MAP = f"https://eodata.thuenen.de/cog/crop_type_map_v302/CTM_GER_{YEAR}_rst_v302_COG.tif"
CROPS = {1101: "Winter wheat", 1300: "Maize", 4002: "Hops"}

FIELDS_PER_CROP = 12
MIN_HA, MAX_HA = 1.0, 8.0  # size of a field after its edge is trimmed
EDGE_PIXELS = 1            # 10 m trimmed from every side, to avoid mixed edge pixels
RANDOM_SEED = 42

MAX_CLOUD = 60             # skip scenes cloudier than this (% of the whole tile)
MIN_CLEAR = 0.8            # a field needs 80 % clear pixels to count on a date

MAP_MONTHS = (4, 6, 8)     # April, June and August are shown as maps
DOWNLOADS_AT_ONCE = 2      # raise to 4 on a fast connection

COLOURS = {"Winter wheat": "#c98500", "Maize": "#257de0", "Hops": "#008300"}
MARKERS = {"Winter wheat": "o", "Maize": "s", "Hops": "^"}
