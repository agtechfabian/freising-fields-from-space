"""Step 3: draw the season chart and the maps, and write the summary table."""
import geopandas as gpd
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config as c

SOURCE = (
    f"Contains modified Copernicus Sentinel data {c.YEAR}. "
    "Crop types: Thünen Institute crop type map v302, CC BY 4.0."
)


def summarise(table, min_fields=8):
    """Median and middle half of the fields, per crop and date."""
    groups = table.groupby(["crop", "date"])["ndvi"]
    summary = groups.agg(
        median="median", low=lambda x: x.quantile(0.25), high=lambda x: x.quantile(0.75), fields="count"
    ).reset_index()
    return summary[summary["fields"] >= min_fields]


def season_chart(summary):
    fig, ax = plt.subplots(figsize=(10, 5.6))
    for crop, colour in c.COLOURS.items():
        s = summary[summary["crop"] == crop]
        ax.fill_between(s["date"], s["low"], s["high"], color=colour, alpha=0.15, linewidth=0)
        ax.plot(s["date"], s["median"], color=colour, linewidth=2,
                marker=c.MARKERS[crop], markersize=6, label=crop)
    ax.set_ylim(0, 1)
    ax.set_ylabel("NDVI (higher = more green leaf)")
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.grid(axis="y", color="#e5e5e5", linewidth=0.8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0, 1.0), ncols=3)
    ax.set_title(f"Greenness of three crops north of Freising, {c.YEAR}", loc="left", fontsize=14, pad=26)
    ax.text(0, 1.03, "Line: median field. Shaded band: middle half of the fields.",
            transform=ax.transAxes, color="#666666", fontsize=10)
    fig.text(0.01, 0.01, SOURCE, fontsize=8, color="#666666")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(c.OUTPUTS / "season_ndvi.png", dpi=160)
    plt.close(fig)


def month_maps():
    images = np.load(c.DATA / "map_images.npz")
    dates = sorted(images.files)
    fields = gpd.read_file(c.DATA / "fields.gpkg")
    west, south, east, north = c.AREA
    fig, axes = plt.subplots(1, len(dates), figsize=(4 * len(dates) + 1, 6.4),
                             layout="constrained", squeeze=False)
    for ax, date in zip(axes[0], dates):
        picture = ax.imshow(images[date].astype("float32"), extent=(west, east, south, north), cmap="Greens", vmin=0, vmax=1)
        for crop, colour in c.COLOURS.items():
            points = fields[fields["crop"] == crop].centroid
            ax.scatter(points.x, points.y, s=44, color=colour, marker=c.MARKERS[crop],
                       edgecolor="white", linewidth=1.2, label=crop)
        ax.set_title(pd.Timestamp(date).strftime("%d %B %Y"), loc="left", fontsize=11)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_facecolor("#cccccc")
    axes[0][0].plot([west + 600, west + 2600], [south + 700] * 2, color="#191919", linewidth=3)
    axes[0][0].text(west + 600, south + 900, "2 km", color="#191919", fontsize=9)
    fig.colorbar(picture, ax=axes, shrink=0.6, label="NDVI")
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside upper left", ncols=3, frameon=False)
    fig.supxlabel(SOURCE + " Grey: cloud, shadow, water or other pixels left out.",
                  fontsize=8, color="#666666", x=0.01, ha="left")
    fig.savefig(c.OUTPUTS / "ndvi_maps.png", dpi=160)
    plt.close(fig)


def main():
    c.OUTPUTS.mkdir(exist_ok=True)
    table = pd.read_csv(c.DATA / "ndvi_by_field.csv", parse_dates=["date"])
    summary = summarise(table)
    summary.to_csv(c.OUTPUTS / "season_summary.csv", index=False, float_format="%.3f")
    season_chart(summary)
    month_maps()
    peaks = summary.loc[summary.groupby("crop")["median"].idxmax()]
    for row in peaks.itertuples():
        print(f"{row.crop}: highest median NDVI {row.median:.2f} on {row.date:%d %B} ({row.fields} fields)")
    print("Saved season_ndvi.png, ndvi_maps.png and season_summary.csv in outputs/")


if __name__ == "__main__":
    main()
