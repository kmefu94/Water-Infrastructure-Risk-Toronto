import sys
import geopandas as gpd
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.utils.standardize_columns import col_to_snake
from src.utils.ward_assign import CRS, FIRST_25_WARD_YEAR, assign_points
INPUT_PATH = ROOT / "data/raw_data/watermain-breaks/watermain-breaks-1990-to-2016-excel.xlsx"
SHAPE_PATH = ROOT / "data/raw_data/watermain-breaks/Breaks_1990_2016_wgs84.shp"
OUTPUT_PATH = ROOT / "data/cleaned_data/watermain_breaks"
OUTPUT_PATH.mkdir(parents=True, exist_ok=True)


def clean(df):
    changes = {}

    df = col_to_snake(df)

    # Remove duplicates
    before = len(df)
    df = df.drop_duplicates()
    changes["duplicates_removed"] = before - len(df)

    # Parse break date
    df["break_date"] = pd.to_datetime(df["break_date"], errors="coerce")
    changes["break_date"] = "parsed to datetime"

    # Cast types
    df["break_year"] = pd.to_numeric(df["break_year"], errors="coerce").astype("Int64")
    df["x_coord"] = pd.to_numeric(df["x_coord"], errors="coerce")
    df["y_coord"] = pd.to_numeric(df["y_coord"], errors="coerce")
    changes["cast_to_int"] = ["break_year"]
    changes["cast_to_float"] = ["x_coord", "y_coord"]

    changes["rows_raw"] = before
    changes["rows_clean"] = len(df)
    changes["missing_per_col"] = {
        col: int(df[col].isna().sum()) for col in df.columns if df[col].isna().sum() > 0
    }

    return df, changes


def add_location(df, changes):
    """
    Add usable coordinates and wards.

    x_coord and y_coord are in an old system (MTM NAD27) and 4 rows are wrong. The City shapefile holds
    the same breaks with checked longitude and latitude, so locations come from there.
    """
    shape = gpd.read_file(SHAPE_PATH)
    keys = ["break_date", "x_key", "y_key"]
    shape["break_date"] = pd.to_datetime(shape["BREAK_DATE"])
    shape["x_key"], shape["y_key"] = shape["XCOORD"].round(2), shape["YCOORD"].round(2)
    shape = shape.drop_duplicates(keys).rename(columns={"POINT_X": "longitude", "POINT_Y": "latitude"})

    df["x_key"], df["y_key"] = df["x_coord"].round(2), df["y_coord"].round(2)
    df = df.merge(shape[keys + ["longitude", "latitude"]], on=keys, how="left", validate="many_to_one")
    if df["longitude"].isna().any():
        raise ValueError(f"{df['longitude'].isna().sum()} breaks not found in the shapefile")
    df = df.drop(columns=["x_key", "y_key"])

    # easting is about 290,000 to 340,000 and northing about 4,820,000 to 4,860,000
    bad = ~df["x_coord"].between(290_000, 340_000) | ~df["y_coord"].between(4_820_000, 4_860_000)
    df["location_note"] = pd.NA
    df.loc[bad, "location_note"] = "x_coord/y_coord wrong in source, location from City shapefile"

    points = gpd.GeoSeries(gpd.points_from_xy(df["longitude"], df["latitude"]), crs=4326).to_crs(CRS)
    df["x_2952"], df["y_2952"] = points.x.round(2), points.y.round(2)
    wards = assign_points(points)

    # ward in effect when the break happened, same join key as 311 and census
    old = df["break_year"] < FIRST_25_WARD_YEAR
    df["ward_model"] = old.map({True: 44, False: 25})
    df["ward_num"] = wards["ward_44_num"].where(old, wards["ward_25_num"])
    df["ward_name"] = wards["ward_44_name"].where(old, wards["ward_25_name"])
    df["ward_25_num"], df["ward_25_name"] = wards["ward_25_num"], wards["ward_25_name"]

    changes["coordinates_fixed"] = int(bad.sum())
    changes["snapped"] = int((wards["ward_44_snap_m"] > 0).sum())
    changes["no_ward"] = int(df["ward_num"].isna().sum())
    changes["year_mismatch"] = int((df["break_date"].dt.year != df["break_year"]).sum())
    return df


def write_report(changes, out_path):
    lines = ["WATERMAIN BREAKS — CLEANING REPORT", "=" * 50, ""]
    lines.append(f"Rows: {changes['rows_raw']:,} raw -> {changes['rows_clean']:,} clean")
    lines.append(f"Duplicates removed   : {changes['duplicates_removed']:,}")
    lines.append(f"break_date           : {changes['break_date']}")
    lines.append(f"Columns cast to int  : {changes['cast_to_int']}")
    lines.append(f"Columns cast to float: {changes['cast_to_float']}")
    lines.append(f"Bad coordinates fixed: {changes['coordinates_fixed']} (location from City shapefile)")
    lines.append(f"Just outside a ward  : {changes['snapped']} (assigned to nearest ward)")
    lines.append(f"No ward found        : {changes['no_ward']}")
    lines.append(f"break_year differs from break_date: {changes['year_mismatch']} (left as is)")
    lines.append("")
    if changes["missing_per_col"]:
        lines.append("Missing values (NaN) per column after cleaning:")
        for col, n in changes["missing_per_col"].items():
            lines.append(f"  {col}: {n:,}")
    (out_path / "watermain_breaks_cleaning_report.txt").write_text("\n".join(lines), encoding="utf-8")


def main():
    print("Loading watermain-breaks-1990-to-2016-excel.xlsx...")
    raw = pd.read_excel(INPUT_PATH)
    print(f"  {len(raw):,} rows, {len(raw.columns)} columns")

    print("Cleaning...")
    cleaned, changes = clean(raw)
    cleaned = add_location(cleaned.reset_index(drop=True), changes)

    cleaned.to_csv(OUTPUT_PATH / "watermain_breaks_clean.csv", index=False)
    write_report(changes, OUTPUT_PATH)

    print(f"  Duplicates removed: {changes['duplicates_removed']:,}")
    print(f"  Total rows        : {len(cleaned):,}")
    print(f"Output -> {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
