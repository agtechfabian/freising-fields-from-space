# Freising fields from space

How green are wheat, maize and hop fields north of Freising, Bavaria, from March to October 2025?
This project answers that with free Sentinel-2 satellite images and a few short Python scripts.

![Season chart](outputs/season_ndvi.png)

## What I found

- **Winter wheat** greened up first. Its median NDVI rose from 0.31 on 11 March to a peak of 0.84 on 6 June, then fell to 0.27 by 8 August as the crop ripened and was harvested.
- **Maize** was close to bare soil at the start of May (0.16), then grew fast in June and reached the highest value of the three crops, 0.88 on 8 August.
- **Hops** started later than wheat and rose more slowly than maize, from 0.24 on 20 May to 0.84 on 8 August, then fell to 0.50 by 21 September, around harvest time.

Cloud hid most of July, so the true peaks of maize and hops may have been earlier.

![NDVI maps](outputs/ndvi_maps.png)

## How it works

1. `1_pick_fields.py` reads a national crop type map for a 12 x 16 km area and picks 12 field patches each of winter wheat, maize and hops. It trims 10 m from every edge so that roads and neighbouring crops do not mix in. A fixed random seed picks the same patches every time.
2. `2_measure_ndvi.py` finds the Sentinel-2 scenes of the season, reads only the study area from each one, removes cloud and shadow, and saves the mean NDVI of each field on each clear date.
   The satellite values it needs are already saved in `data/scenes`, so it runs in seconds. To download them again from the archive, delete `data/scenes` and `data/map_images.npz`. That is up to about 900 MB. You can stop at any time and it continues where it left off.
3. `3_make_figures.py` draws the chart and maps and writes `outputs/season_summary.csv`.

NDVI = (near infrared - red) / (near infrared + red). Green leaves absorb red light and reflect near infrared, so a dense crop is close to 0.9 and bare soil is around 0.2.

## Run it

You need Python 3.11 or newer. No account is needed. Step 1 uses the internet; steps 2 and 3 use the saved data.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS or Linux
pip install -r requirements.txt
python -m pytest
python 1_pick_fields.py
python 2_measure_ndvi.py
python 3_make_figures.py
```

All settings (year, area, crops, cloud limits) are in `config.py`.

## A data problem worth knowing

Since January 2022, Sentinel-2 values have included an offset of 1000 that must be removed before calculating NDVI. The archive used here has already removed it, but the scene labels for early March 2025 say it has not. Trusting the label gave impossible NDVI values above 1. The code therefore checks the pixel values instead of the label (`offset_still_included` in `src/scenes.py`).

## Limits

- The crop names come from a map made by a model, not from farmers or field visits. Its authors report F1 scores of 0.95 for wheat and maize for 2024, but say hops could not be evaluated reliably.
- That map was itself made from Sentinel-2 and Landsat images. So this project describes how the mapped crops look through the season. It does not independently prove the crop types.
- I checked the 12 hop patches by eye on satellite photos in QGIS, with AI help. Ten clearly show hop rows, one is half hidden by cloud, and one shows bare soil with no hop rows. The photos may be from another year. Leaving out the two unclear patches does not change the peak.
- The patches are groups of same-crop pixels, not official field boundaries. Two neighbouring fields can be counted as one, with a farm track between them.
- 12 fields per crop in one area and one year is a small sample.
- In hop gardens the satellite sees rows, soil and any plants between the rows, not only the hops.
- Cloud leaves gaps, the longest from early July to early August. The true peak of maize and hops may fall inside that gap.
- NDVI shows greenness. It is not a measurement of yield.

## Data and licences

- Contains modified Copernicus Sentinel data 2025, read from the [Sentinel-2 Cloud-Optimized GeoTIFFs](https://registry.opendata.aws/sentinel-2-l2a-cogs/) archive on AWS.
- Crop type map v302 (2025), Thünen Institute, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), changed here by selecting and trimming patches. Method: [Pham et al., 2024](https://doi.org/10.1016/j.jag.2024.103867). Data: [thuenen.de/theo](https://eodata.thuenen.de/browser/collections/crop-type-map-v302).
- The official [Bavarian field parcel map](https://inspire-geoportal.ec.europa.eu/srv/api/records/2609fe6a-9f26-4b28-ba9d-7c51047e6a8f) was not used, because its CC BY-ND licence does not allow sharing changed versions.
- The code is under the MIT licence.
