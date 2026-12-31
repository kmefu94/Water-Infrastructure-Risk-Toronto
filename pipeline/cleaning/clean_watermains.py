import sys
import geopandas as gpd
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.utils.standardize_columns import col_to_snake
from src.utils.ward_assign import line_lengths
DIST_CSV = ROOT / "data/raw_data/watermains/distribution-watermain-4326.csv"
TRANS_CSV = ROOT / "data/raw_data/watermains/transmission-watermain-4326.csv"
SHAPES = [
    ROOT / "data/raw_data/watermains/Distribution Watermain - 2952.shp",
    ROOT / "data/raw_data/watermains/Transmission Watermain - 2952.shp",
]
OUTPUT_PATH = ROOT / "data/cleaned_data/watermains"
OUTPUT_PATH.mkdir(parents=True, exist_ok=True)

INT_COLS = ["_id", "watermain_type", "watermain_diameter", "watermain_construction_year"]
FLOAT_COLS = ["watermain_measured_length"]


def clean(df):
    changes = {}

    df = col_to_snake(df)

    # Drop geometry — spatial data, used only in transformations
    if "geometry" in df.columns:
        df = df.drop(columns=["geometry"])
        changes["geometry"] = "dropped (spatial column, used only in transformations)"

    # Remove duplicates
    before = len(df)
    df = df.drop_duplicates()
    changes["duplicates_removed"] = before - len(df)

    # Parse install date
    df["watermain_install_date"] = pd.to_datetime(
        df["watermain_install_date"], errors="coerce", utc=False
    ).dt.normalize()
    changes["watermain_install_date"] = "parsed to date (time component removed)"

    # Cast integer columns
    for col in INT_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    # Cast float columns
    for col in FLOAT_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    changes["cast_to_int"] = [c for c in INT_COLS if c in df.columns]
    changes["cast_to_float"] = [c for c in FLOAT_COLS if c in df.columns]

    # Strip whitespace on string columns
    str_cols = ["watermain_asset_identification", "watermain_material", "watermain_location_description"]
    for col in str_cols:
        if col in df.columns:
            df[col] = df[col].str.strip().replace("", pd.NA)

    changes["rows_raw"] = before
    changes["rows_clean"] = len(df)
    changes["missing_per_col"] = {
        col: int(df[col].isna().sum()) for col in df.columns if df[col].isna().sum() > 0
    }

    return df, changes


def add_wards(df):
    """
    Add wards in both models. A pipe belongs to the ward holding most of its length.

    Also returns the metres of every pipe in every ward, use that table for ward totals.
    """
    pipe = "watermain_asset_identification"
    shapes = pd.concat([gpd.read_file(p) for p in SHAPES], ignore_index=True)
    shapes = shapes.rename(columns={"Waterma2": pipe})
    shapes[pipe] = shapes[pipe].str.strip()
    lengths = line_lengths(shapes, pipe)

    df["mapped_length_m"] = df[pipe].map(shapes.set_index(pipe).length.round(2))
    for model in (44, 25):
        part = lengths[lengths["ward_model"] == model]
        main = part.sort_values("length_m", ascending=False).drop_duplicates(pipe).set_index(pipe)
        df[f"ward_{model}_num"] = df[pipe].map(main["ward_num"]).astype("Int64")
        df[f"ward_{model}_name"] = df[pipe].map(main["ward_name"])
        df[f"wards_crossed_{model}"] = df[pipe].map(part.groupby(pipe).size()).fillna(0).astype(int)

    lengths["length_m"] = lengths["length_m"].round(2)
    return df, lengths


def write_report(dist_changes, trans_changes, combined_len, out_path):
    lines = ["WATERMAINS — CLEANING REPORT", "=" * 50, ""]
    for label, ch in [("Distribution", dist_changes), ("Transmission", trans_changes)]:
        lines.append(f"{label}: {ch['rows_raw']:,} raw rows -> {ch['rows_clean']:,} clean rows")
        lines.append(f"  Duplicates removed         : {ch['duplicates_removed']:,}")
        lines.append(f"  geometry column            : {ch['geometry']}")
        lines.append(f"  watermain_install_date     : {ch['watermain_install_date']}")
        lines.append(f"  Columns cast to int        : {ch['cast_to_int']}")
        lines.append(f"  Columns cast to float      : {ch['cast_to_float']}")
        if ch["missing_per_col"]:
            lines.append("  Missing values (NaN) per column:")
            for col, n in ch["missing_per_col"].items():
                lines.append(f"    {col}: {n:,}")
        lines.append("")
    lines.append(f"COMBINED TOTAL: {combined_len:,} rows")
    (out_path / "watermains_cleaning_report.txt").write_text("\n".join(lines), encoding="utf-8")


def main():
    print("Loading distribution watermain CSV...")
    dist_raw = pd.read_csv(DIST_CSV)
    dist_clean, dist_changes = clean(dist_raw)
    print(f"  Distribution: {len(dist_raw):,} -> {len(dist_clean):,} rows")

    print("Loading transmission watermain CSV...")
    trans_raw = pd.read_csv(TRANS_CSV)
    trans_clean, trans_changes = clean(trans_raw)
    print(f"  Transmission: {len(trans_raw):,} -> {len(trans_clean):,} rows")

    combined = pd.concat([dist_clean, trans_clean], ignore_index=True)
    combined, lengths = add_wards(combined)
    combined.to_csv(OUTPUT_PATH / "watermains_clean.csv", index=False)
    lengths.to_csv(OUTPUT_PATH / "watermain_ward_lengths.csv", index=False)
    print(f"  Pipes without a ward: {combined['ward_44_num'].isna().sum()} (44), {combined['ward_25_num'].isna().sum()} (25)")

    write_report(dist_changes, trans_changes, len(combined), OUTPUT_PATH)

    print(f"\nCombined total: {len(combined):,} rows")
    print(f"Output -> {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
