"""
Assign locations to wards, using the real boundaries of both ward models.

44-ward model: in effect to 2017 in the 311 data
25-ward model: from 2018
Breaks and pipes have exact locations, so nothing is estimated.
"""
import geopandas as gpd
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BOUNDARIES = ROOT / "data/raw_data/city-wards-boundaries"
CRS = 2952              # metres, same as the watermain files
MAX_SNAP_M = 250        # points just outside a ward line (shoreline, city edge) go to the nearest ward
FIRST_25_WARD_YEAR = 2018


def load_wards(ward_model):
    if ward_model == 25:
        wards = gpd.read_file(BOUNDARIES / "25-ward-model-december-2018/WARD_WGS84.shp")
        wards = wards.rename(columns={"AREA_S_CD": "num", "AREA_NAME": "name"})
    else:
        wards = gpd.read_file(BOUNDARIES / "44-ward-model-may-2010/icitw_wgs84.shp")
        wards = wards.rename(columns={"SCODE_NAME": "num", "NAME": "name"})
        wards["name"] = wards["name"].str.replace(r"\s*\(\d+\)$", "", regex=True)
    wards["num"] = wards["num"].astype(int)
    return wards[["num", "name", "geometry"]].to_crs(CRS)


def assign_points(points):
    """Return ward_44_* and ward_25_* columns for a GeoSeries of points, same index."""
    points = gpd.GeoDataFrame(geometry=points.to_crs(CRS))
    out = pd.DataFrame(index=points.index)
    for model in (44, 25):
        # distance is 0 for points inside a ward
        found = points.sjoin_nearest(load_wards(model), max_distance=MAX_SNAP_M, distance_col="dist")
        found = found[~found.index.duplicated()]      # a point exactly on a line touches two wards
        out[f"ward_{model}_num"] = found["num"].reindex(out.index).astype("Int64")
        out[f"ward_{model}_name"] = found["name"].reindex(out.index)
        out[f"ward_{model}_snap_m"] = found["dist"].reindex(out.index).round(1)
    return out


def line_lengths(lines, id_col):
    """Metres of each line inside each ward: id, ward_model, ward_num, ward_name, length_m."""
    lines = lines[[id_col, "geometry"]].to_crs(CRS)
    parts = []
    for model in (44, 25):
        cut = gpd.overlay(lines, load_wards(model), how="intersection", keep_geom_type=True)
        cut["length_m"] = cut.length
        cut["ward_model"] = model
        parts.append(cut.groupby([id_col, "ward_model", "num", "name"], as_index=False)["length_m"].sum())
    out = pd.concat(parts, ignore_index=True).rename(columns={"num": "ward_num", "name": "ward_name"})
    return out[out["length_m"] > 0.01]
