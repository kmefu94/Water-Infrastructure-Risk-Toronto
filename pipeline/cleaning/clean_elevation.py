"""
Turn the City's 2.6 million elevation triangles into one row per 50 m square of land.

Input : data/raw_data/elevation/triangular-irregular-network.zip (2023 survey, bare ground)
Output: data/cleaned_data/elevation/elevation_grid_50m.csv
"""
import sys
import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from pathlib import Path
from scipy.ndimage import convolve

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.utils.ward_assign import CRS, load_wards

SOURCE = "/vsizip/" + (ROOT / "data/raw_data/elevation/triangular-irregular-network.zip").as_posix() + "/2023_TIN.shp"
PIPES = ROOT / "data/raw_data/watermains"
OUTPUT_PATH = ROOT / "data/cleaned_data/elevation"
OUTPUT_PATH.mkdir(parents=True, exist_ok=True)

CELL_M = 50
AROUND_M = 500          # a square is compared with the land this far around it
LAKE_BELOW_M = 75       # Lake Ontario is drawn flat at about 74.7 m


def load_triangles():
    t = gpd.read_file(SOURCE, columns=["Avg_Elev", "Ptg_Slope"], engine="pyogrio")
    if t.crs.to_epsg() != CRS:
        raise ValueError(f"Unexpected map system: {t.crs}")
    if t[["Avg_Elev", "Ptg_Slope"]].isna().any().any() or not t["Avg_Elev"].between(60, 250).all():
        raise ValueError("Elevation has blanks or impossible heights")
    return t


def sample_grid(t, city):
    """Read elevation and slope at the middle of each square, a little past the city line."""
    x0, y0, x1, y1 = (np.array(city.bounds) // CELL_M * CELL_M) + np.array([-1, -1, 1, 1]) * (AROUND_M + CELL_M)
    xs, ys = np.arange(x0 + CELL_M / 2, x1, CELL_M), np.arange(y0 + CELL_M / 2, y1, CELL_M)
    gx, gy = np.meshgrid(xs, ys)
    points = shapely.points(gx.ravel(), gy.ravel())
    # corners of a triangle can touch a point twice, keep the first
    where, triangle = shapely.STRtree(t.geometry.values).query(points, predicate="intersects")
    where, first = np.unique(where, return_index=True)
    grid = pd.DataFrame({"x_2952": gx.ravel(), "y_2952": gy.ravel()})
    for col, name in [("Avg_Elev", "elevation_m"), ("Ptg_Slope", "slope_pct")]:
        values = np.full(len(grid), np.nan)
        values[where] = t[col].to_numpy()[triangle[first]]
        grid[name] = values
    return grid, gx.shape


def height_above_surroundings(grid, shape):
    """Metres above (+) or below (-) the average land within AROUND_M. The lake is not land."""
    z = grid["elevation_m"].to_numpy().reshape(shape)
    lake = (grid["elevation_m"] < LAKE_BELOW_M) & (grid["slope_pct"] == 0)
    land = ~np.isnan(z) & ~lake.to_numpy().reshape(shape)
    r = AROUND_M // CELL_M
    dy, dx = np.mgrid[-r:r + 1, -r:r + 1]
    circle = (dx ** 2 + dy ** 2 <= r ** 2).astype(float)
    total = convolve(np.where(land, z, 0.0), circle, mode="constant")
    count = convolve(land.astype(float), circle, mode="constant")
    grid["is_lake"] = lake
    grid["height_vs_500m"] = np.where(land, z - total / np.maximum(count, 1), np.nan).ravel()


def on_street(grid, shape):
    """Squares crossed by a distribution water main. Mains follow streets, so ravines and parks drop out."""
    pipes = gpd.read_file(PIPES / "Distribution Watermain - 2952.shp").to_crs(CRS)
    points = shapely.get_coordinates(shapely.segmentize(pipes.geometry.values, CELL_M / 4))
    x0, y0 = grid["x_2952"].min() - CELL_M / 2, grid["y_2952"].min() - CELL_M / 2
    col, row = ((points - [x0, y0]) // CELL_M).astype(int).T
    ok = (col >= 0) & (col < shape[1]) & (row >= 0) & (row < shape[0])
    hit = np.zeros(shape, dtype=bool)
    hit[row[ok], col[ok]] = True
    return hit.ravel()


def main():
    wards = {m: load_wards(m) for m in (44, 25)}
    triangles = load_triangles()
    print(f"  {len(triangles):,} triangles")
    grid, shape = sample_grid(triangles, wards[44].union_all())
    height_above_surroundings(grid, shape)
    grid["on_street"] = on_street(grid, shape)

    points = gpd.GeoSeries(gpd.points_from_xy(grid["x_2952"], grid["y_2952"]), crs=CRS)
    for model, w in wards.items():
        found = gpd.GeoDataFrame(geometry=points).sjoin(w, predicate="within")
        grid[f"ward_{model}_num"] = found[~found.index.duplicated()]["num"].reindex(grid.index).astype("Int64")
    inside = grid[grid["ward_44_num"].notna()]
    blank, lake = int(inside["elevation_m"].isna().sum()), int(inside["is_lake"].sum())
    out = inside[inside["elevation_m"].notna() & ~inside["is_lake"]].drop(columns="is_lake").round(3)

    out.to_csv(OUTPUT_PATH / "elevation_grid_50m.csv", index=False)
    by_ward = out[out["on_street"]].groupby("ward_44_num").agg(squares=("elevation_m", "size"), elevation_m=("elevation_m", "mean"),
                                                              slope_pct=("slope_pct", "median"), lowest_m=("elevation_m", "min"), highest_m=("elevation_m", "max"))
    report = [
        "ELEVATION — CLEANING REPORT", "=" * 50, "",
        f"Source: City TIN, 2023 survey, {len(triangles):,} triangles, bare ground",
        f"Squares of {CELL_M} m inside the 44 wards: {len(inside):,}",
        f"Dropped: {lake:,} on the lake, {blank:,} with no elevation",
        f"Kept: {len(out):,}, of which {int(out['on_street'].sum()):,} are on a street with a water main", "",
        "elevation_m     height of the triangle under the middle of the square, not the square's average",
        "slope_pct       steepness of that triangle",
        f"height_vs_500m  metres above or below average land within {AROUND_M} m, negative means low-lying",
        "on_street       a distribution water main crosses the square", "",
        "Street squares by ward:", by_ward.round(1).to_string(),
    ]
    (OUTPUT_PATH / "elevation_cleaning_report.txt").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
