"""Find Sentinel-2 scenes on the public AWS bucket and read the part we need."""
import json
import re
import time
import urllib.request
from http.client import HTTPException

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.errors import RasterioError
from rasterio.windows import from_bounds

# Scene classes that are safe to use: 4 vegetation, 5 bare soil.
# Everything else (cloud, cloud shadow, snow, water, no data) is dropped.
CLEAR_CLASSES = (4, 5)


def with_retries(action, attempts=6, wait=2):
    """Try a download again after a dropped connection, waiting longer each time."""
    for attempt in range(1, attempts + 1):
        try:
            return action()
        except (OSError, HTTPException, RasterioError) as error:
            if attempt == attempts:
                raise
            print(f"Connection problem ({error}). Trying again...", flush=True)
            time.sleep(wait * attempt)


def _get(url):
    def download():
        with urllib.request.urlopen(url, timeout=60) as response:
            return response.read().decode()

    return with_retries(download)


def list_scenes(bucket, tile, year, month):
    """Return the description (STAC item) of every scene in one month."""
    prefix = f"sentinel-s2-l2a-cogs/{tile}/{year}/{month}/"
    listing = _get(f"{bucket}/?list-type=2&delimiter=/&prefix={prefix}")
    folders = re.findall(rf"<Prefix>({re.escape(prefix)}[^<]+)/</Prefix>", listing)
    items = []
    for folder in folders:
        name = folder.split("/")[-1]
        items.append(json.loads(_get(f"{bucket}/{folder}/{name}.json")))
    return items


def choose_scenes(items, max_cloud):
    """Keep clear enough scenes, one per date (the one with least cloud and gaps)."""
    best = {}
    for item in items:
        p = item["properties"]
        if p["eo:cloud_cover"] > max_cloud:
            continue
        date = p["datetime"][:10]
        score = p["eo:cloud_cover"] + p.get("s2:nodata_pixel_percentage", 0)
        if date not in best or score < best[date][0]:
            best[date] = (score, item)
    return [best[date][1] for date in sorted(best)]


def read_band(url, area, shape=None, resampling=Resampling.nearest):
    """Read only the study area from a remote image, not the whole file."""
    settings = {
        "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
        "GDAL_HTTP_CONNECTTIMEOUT": 30,
        # Give up on a download that has stood still for 60 seconds, then try again.
        "GDAL_HTTP_LOW_SPEED_TIME": 60,
        "GDAL_HTTP_LOW_SPEED_LIMIT": 1000,
    }

    def download():
        with rasterio.Env(**settings), rasterio.open(url) as src:
            window = from_bounds(*area, transform=src.transform)
            return src.read(1, window=window, out_shape=shape, resampling=resampling)

    return with_retries(download)


def offset_still_included(red):
    """Check the numbers themselves for the 1000 offset added since January 2022.

    The archive has normally removed the offset, but the label that says so is
    wrong for some early 2025 scenes. Dark plants store red values of about 150.
    With the offset still included, nothing real could be below 1000.
    """
    valid = red[red > 0]
    return valid.size > 0 and np.percentile(valid, 1) >= 1000


def to_reflectance(values, has_offset):
    """Convert stored numbers to reflectance (0 to 1). Zero means no data."""
    result = values.astype("float32")
    result[values == 0] = np.nan
    if has_offset:
        result -= 1000
    return result / 10_000


def ndvi(red, nir):
    """NDVI = (near infrared - red) / (near infrared + red)."""
    total = nir + red
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(total > 0, (nir - red) / total, np.nan)


def read_clear(links, area):
    """Return True for every clear pixel. This band is small, so it is read first."""
    west, south, east, north = area
    # The scene class band has 20 m pixels, so stretch it to the 10 m grid.
    shape = ((north - south) // 10, (east - west) // 10)
    return np.isin(read_band(links["scl"], area, shape=shape), CLEAR_CLASSES)


def read_ndvi(links, area, clear):
    """Return the NDVI image of the study area, with unclear pixels set to NaN."""
    red = read_band(links["red"], area)
    nir = read_band(links["nir"], area)
    has_offset = offset_still_included(red[clear])
    image = ndvi(to_reflectance(red, has_offset), to_reflectance(nir, has_offset))
    return np.where(clear, image, np.nan)
