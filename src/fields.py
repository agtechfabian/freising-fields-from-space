"""Turn a crop type map into a small sample of single-crop field patches."""
import geopandas as gpd
import numpy as np
from rasterio.features import shapes
from scipy import ndimage
from shapely.geometry import shape


def find_patches(codes, transform, crs, code, edge_pixels, min_ha, max_ha):
    """Return connected patches of one crop code, with their edges trimmed."""
    mask = codes == code
    if edge_pixels:
        mask = ndimage.binary_erosion(
            mask, structure=np.ones((3, 3)), iterations=edge_pixels
        )
    # Pixels that touch only at a corner are treated as separate patches.
    labels, _ = ndimage.label(mask)
    geometries = [
        shape(geometry)
        for geometry, _ in shapes(labels.astype("int32"), mask=mask, transform=transform)
    ]
    patches = gpd.GeoDataFrame(geometry=geometries, crs=crs)
    patches["area_ha"] = patches.area / 10_000
    return patches[patches["area_ha"].between(min_ha, max_ha)].reset_index(drop=True)


def sample_patches(patches, count, seed):
    """Pick patches at random. The fixed seed gives the same fields every run."""
    return patches.sample(n=min(count, len(patches)), random_state=seed)
