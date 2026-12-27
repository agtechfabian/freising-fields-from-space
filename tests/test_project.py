import numpy as np
import pytest
from rasterio.transform import from_origin

from src.fields import find_patches, sample_patches
from src.scenes import choose_scenes, ndvi, offset_still_included, to_reflectance, with_retries


def item(date, cloud, nodata=0):
    return {"properties": {"datetime": f"{date}T10:00:00Z", "eo:cloud_cover": cloud,
                           "s2:nodata_pixel_percentage": nodata}}


def test_ndvi_known_value():
    assert ndvi(np.array([0.1]), np.array([0.5]))[0] == pytest.approx(0.6667, abs=1e-3)


def test_offset_is_found_from_the_numbers():
    dark_plants = np.array([150, 200, 900, 1500], dtype="uint16")
    assert not offset_still_included(dark_plants)
    assert offset_still_included(dark_plants + 1000)


def test_reflectance_and_no_data():
    stored = np.array([1500, 0], dtype="uint16")
    assert to_reflectance(stored, has_offset=False)[0] == pytest.approx(0.15)
    assert to_reflectance(stored, has_offset=True)[0] == pytest.approx(0.05)
    assert np.isnan(to_reflectance(stored, has_offset=False)[1])


def test_one_scene_per_date_and_cloud_limit():
    chosen = choose_scenes([item("2025-06-02", 5), item("2025-06-01", 30),
                            item("2025-06-01", 10), item("2025-06-01", 0, 80),
                            item("2025-06-03", 90)], max_cloud=60)
    assert [(i["properties"]["datetime"][:10], i["properties"]["eo:cloud_cover"])
            for i in chosen] == [("2025-06-01", 10), ("2025-06-02", 5)]


def test_patch_edges_are_trimmed_and_size_filtered():
    codes = np.zeros((40, 40), dtype="uint16")
    codes[2:16, 2:16] = 1300   # 14 x 14 pixels, 12 x 12 after trimming = 1.44 ha
    codes[20:24, 20:24] = 1300  # too small
    patches = find_patches(codes, from_origin(0, 400, 10, 10), "EPSG:3035", 1300, 1, 1.0, 8.0)
    assert patches["area_ha"].tolist() == [1.44]
    assert len(sample_patches(patches, 12, 42)) == 1


def test_download_is_tried_again_after_a_dropped_connection():
    results = iter([ConnectionResetError("dropped"), TimeoutError("slow"), "data"])

    def action():
        result = next(results)
        if isinstance(result, Exception):
            raise result
        return result

    assert with_retries(action, wait=0) == "data"


def test_download_gives_up_in_the_end():
    def action():
        raise ConnectionResetError("dropped")

    with pytest.raises(ConnectionResetError):
        with_retries(action, attempts=2, wait=0)
