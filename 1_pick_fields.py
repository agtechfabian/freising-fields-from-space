"""Step 1: pick wheat, maize and hop field patches from the Thuenen crop map."""
import geopandas as gpd
import pandas as pd
import rasterio
from rasterio.warp import transform_bounds
from rasterio.windows import from_bounds

import config as c
from src.fields import find_patches, sample_patches


def main():
    c.DATA.mkdir(exist_ok=True)
    with rasterio.open(c.CROP_MAP) as src:
        bounds = transform_bounds(c.UTM, src.crs, *c.AREA)
        window = from_bounds(*bounds, transform=src.transform).round_offsets().round_lengths()
        codes = src.read(1, window=window)
        transform, crs = src.window_transform(window), src.crs

    study_area = gpd.GeoSeries.from_wkt(
        ["POLYGON(({0} {1},{2} {1},{2} {3},{0} {3},{0} {1}))".format(*c.AREA)], crs=c.UTM
    ).iloc[0]
    chosen = []
    for code, crop in c.CROPS.items():
        patches = find_patches(
            codes, transform, crs, code, c.EDGE_PIXELS, c.MIN_HA, c.MAX_HA
        ).to_crs(c.UTM)
        patches = patches[patches.within(study_area)]
        sample = sample_patches(patches, c.FIELDS_PER_CROP, c.RANDOM_SEED).copy()
        sample.insert(0, "crop", crop)
        sample.insert(0, "field_id", [f"{crop.split()[-1].lower()}_{i:02d}" for i in range(1, len(sample) + 1)])
        print(f"{crop}: {len(patches)} suitable patches, {len(sample)} picked")
        if sample.empty:
            raise SystemExit(f"No {crop} patches found. Check AREA and CROPS in config.py.")
        chosen.append(sample)

    fields = gpd.GeoDataFrame(pd.concat(chosen, ignore_index=True), crs=c.UTM)
    fields["area_ha"] = fields["area_ha"].round(2)
    fields.to_file(c.DATA / "fields.gpkg", driver="GPKG")
    print("Saved data/fields.gpkg (open it in QGIS to check it)")


if __name__ == "__main__":
    main()
