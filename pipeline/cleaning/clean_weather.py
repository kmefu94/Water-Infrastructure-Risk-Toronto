import sys
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.utils.standardize_columns import col_to_snake

DATA_PATH = ROOT / "data/raw_data/weather-toronto"
OUTPUT_PATH = ROOT / "data/cleaned_data/weather"
OUTPUT_PATH.mkdir(parents=True, exist_ok=True)


TEXT_COLS = ["station_name", "climate_id", "datetime"]

# this station does not report these, total_precip_mm covers rain and snow together
NOT_REPORTED = [
    "data_quality", "total_rain_mm", "total_rain_flag", "total_snow_cm", "total_snow_flag",
    "dir_of_max_gust_10s_deg", "dir_of_max_gust_flag", "spd_of_max_gust_kmh", "spd_of_max_gust_flag",
]


def load_all():
    files = sorted(DATA_PATH.glob("weather_????.csv"))
    frames = []
    for f in files:
        try:
            frames.append(pd.read_csv(f, dtype=str, low_memory=False))
        except Exception as e:
            print(f"  WARNING: could not read {f.name}: {e}")
    return pd.concat(frames, ignore_index=True)


def clean(df):
    df = col_to_snake(df)
    before = len(df)
    df = df.drop_duplicates()
    dupes = before - len(df)

    for col in NOT_REPORTED:
        measured = pd.to_numeric(df[col], errors="coerce").notna().mean()
        if measured > 0.01:
            raise ValueError(f"{col} has data for {measured:.1%} of days, do not drop it")
    df = df.drop(columns=NOT_REPORTED)

    # numbers as numbers, flags stay text (M = missing, E = estimated, T = trace)
    for col in df.columns:
        if col not in TEXT_COLS and not col.endswith("_flag"):
            df[col] = pd.to_numeric(df[col])
    df["datetime"] = pd.to_datetime(df["datetime"])

    # one row per day, no days skipped
    days = pd.date_range(df["datetime"].min(), df["datetime"].max())
    if len(days) != len(df) or not df["datetime"].is_unique:
        raise ValueError("Weather has missing or repeated days")
    return df, dupes


def main():
    print("Loading weather CSVs...")
    raw = load_all()
    print(f"  Loaded {len(raw):,} rows from {len(list(DATA_PATH.glob('weather_????.csv')))} files")

    clean_df, dupes = clean(raw)
    print(f"  {len(raw):,} -> {len(clean_df):,} rows  |  dupes removed: {dupes:,}")

    clean_df.to_csv(OUTPUT_PATH / "weather_clean.csv", index=False)
    missing = clean_df.groupby("year")[["max_temp_c", "min_temp_c", "total_precip_mm"]].agg(lambda s: s.isna().sum())
    report = [
        "WEATHER — CLEANING REPORT", "=" * 50, "",
        f"Station: {clean_df['station_name'].iloc[0]} ({clean_df['climate_id'].iloc[0]})",
        f"Days: {len(clean_df):,}, none skipped",
        f"Dropped, not reported by this station: {', '.join(NOT_REPORTED)}",
        "", "Days with no reading, left blank:", missing.to_string(),
    ]
    (OUTPUT_PATH / "weather_cleaning_report.txt").write_text("\n".join(report), encoding="utf-8")
    print(f"\nOutput -> {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
