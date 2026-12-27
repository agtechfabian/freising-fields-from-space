"""Step 2: measure the mean NDVI of every field on every clear date.

Every finished scene is saved in data/scenes, so the script can be stopped at
any time and continues where it left off. Delete that folder to start again.
"""
import json
import zlib
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
from rasterio.features import rasterize
from rasterio.transform import from_origin

import config as c
from src.scenes import choose_scenes, list_scenes, read_clear, read_ndvi

SAVED = c.DATA / "scenes"


def save(path, **arrays):
    """Write to a temporary file first, so stopping halfway leaves no broken file."""
    temporary = path.with_name("unfinished_" + path.name)
    np.savez_compressed(temporary, **arrays)
    temporary.replace(path)


def number_pixels(fields):
    """Give every pixel the number of the field it belongs to (0 = no field)."""
    west, south, east, north = c.AREA
    return rasterize(
        zip(fields.geometry, range(1, len(fields) + 1)),
        out_shape=((north - south) // 10, (east - west) // 10),
        transform=from_origin(west, north, 10, 10), dtype="int32",
    )


def load_scene_list(pool):
    """List the season's scenes, or reuse the saved list if the settings match."""
    path = SAVED / "scene_list.json"
    settings = [c.TILE, c.YEAR, list(c.MONTHS), c.MAX_CLOUD]
    if path.exists():
        saved = json.loads(path.read_text())
        if saved["settings"] == settings:
            return saved["scenes"]
    months = pool.map(lambda m: list_scenes(c.BUCKET, c.TILE, c.YEAR, m), c.MONTHS)
    scenes = [
        {"id": item["id"], "date": item["properties"]["datetime"][:10],
         "links": {band: item["assets"][band]["href"] for band in ("red", "nir", "scl")}}
        for items in months for item in choose_scenes(items, c.MAX_CLOUD)
    ]
    path.write_text(json.dumps({"settings": settings, "scenes": scenes}, indent=1))
    return scenes


def measure_scene(scene, numbers, check):
    """Return the NDVI of all field pixels in one scene, from disk if possible."""
    path = SAVED / f"{scene['id']}.npz"
    if path.exists():
        with np.load(path) as saved:
            if saved["check"] == check:
                return saved["ndvi"]
    inside = numbers > 0
    clear = read_clear(scene["links"], c.AREA)
    shares = pd.Series(clear[inside]).groupby(numbers[inside]).mean()
    if (shares >= c.MIN_CLEAR).any():
        values = read_ndvi(scene["links"], c.AREA, clear)[inside]
    else:  # too cloudy to use, so skip the large downloads
        values = np.full(inside.sum(), np.nan)
    save(path, ndvi=values.astype("float32"), check=check)
    return values


def save_map_images(scenes, pool):
    """Save one whole NDVI image, the clearest, for each month shown as a map."""
    path = c.DATA / "map_images.npz"
    if path.exists():
        with np.load(path) as saved:
            months = {(int(date[:4]), int(date[5:7])) for date in saved.files}
            if months == {(c.YEAR, m) for m in c.MAP_MONTHS}:
                return
    images = {}
    for month in c.MAP_MONTHS:
        candidates = [s for s in scenes if int(s["date"][5:7]) == month]
        if not candidates:
            continue
        masks = list(pool.map(lambda s: read_clear(s["links"], c.AREA), candidates))
        best = max(range(len(candidates)), key=lambda i: masks[i].mean())
        scene = candidates[best]
        print(f"Map image for {scene['date']}", flush=True)
        # Two decimals are plenty for a map and keep the file small.
        images[scene["date"]] = read_ndvi(scene["links"], c.AREA, masks[best]).round(2).astype("float16")
    save(path, **images)


def main():
    SAVED.mkdir(parents=True, exist_ok=True)
    fields = gpd.read_file(c.DATA / "fields.gpkg")
    numbers = number_pixels(fields)
    check = zlib.crc32(numbers.tobytes())  # changes when the fields change
    owner = numbers[numbers > 0]

    rows = []
    with ThreadPoolExecutor(c.DOWNLOADS_AT_ONCE) as pool:
        scenes = load_scene_list(pool)
        print(f"{len(scenes)} scenes to read", flush=True)
        results = pool.map(lambda s: measure_scene(s, numbers, check), scenes)
        for count, (scene, values) in enumerate(zip(scenes, results), start=1):
            usable = 0
            for i, field in enumerate(fields.itertuples(), start=1):
                field_values = values[owner == i]
                clear = np.isfinite(field_values).mean()
                if clear < c.MIN_CLEAR:
                    continue
                usable += 1
                rows.append((scene["date"], field.field_id, field.crop,
                             round(float(np.nanmean(field_values)), 4),
                             round(float(clear), 2), scene["id"]))
            print(f"{count}/{len(scenes)}  {scene['date']}: {usable} of {len(fields)} fields clear", flush=True)
        save_map_images(scenes, pool)

    if not rows:
        raise SystemExit("No clear observations found. Check YEAR and MAX_CLOUD in config.py.")
    table = pd.DataFrame(rows, columns=["date", "field_id", "crop", "ndvi", "clear_share", "scene"])
    table.to_csv(c.DATA / "ndvi_by_field.csv", index=False)
    print(f"Saved data/ndvi_by_field.csv: {len(table)} rows, {table['date'].nunique()} dates")


if __name__ == "__main__":
    main()
