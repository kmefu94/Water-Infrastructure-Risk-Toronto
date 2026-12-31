"""
Build the small tables behind the dashboard. 44-ward model, 2010 to 2017.

Input : cleaned breaks, pipes, 311, weather, and ward_features_wide.csv
Output: data/transformed_data/dashboard/
"""
import sys
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils.ward_assign import load_wards

CLEAN = ROOT / "data/cleaned_data"
OUT = ROOT / "data/transformed_data/dashboard"

LAST_BREAK_YEAR = 2016      # no break records after this
FIRST_YEAR, LAST_YEAR = 2010, 2017
HISTORY_YEARS = 5
POSSIBLE_BREAK = "Watermain-Possible Break"
# water sitting on streets and sidewalks; private driveways and leaks are left out
FLOOD_TYPES = ["Catch Basin - Blocked / Flooding", "Road Water Ponding", "Sidewalk-Water Ponding"]
RAIN_BANDS = {"No rain": (-1, 0), "Up to 5 mm": (0, 5), "5 to 10 mm": (5, 10), "10 to 25 mm": (10, 25),
              "25 to 50 mm": (25, 50), "Over 50 mm": (50, 1000)}
MIN_DAYS = 20               # a month needs this many temperature readings


def weather_by_month():
    w = pd.read_csv(CLEAN / "weather/weather_clean.csv", parse_dates=["datetime"])
    # rain and melted snow; missing days are counted, not guessed, so those months read low
    rain = w.groupby(["year", "month"]).agg(
        precip_mm=("total_precip_mm", "sum"), precip_days_read=("total_precip_mm", "count")).reset_index()
    w = w.dropna(subset=["max_temp_c", "min_temp_c"])
    w["freeze_thaw"] = (w["max_temp_c"] > 0) & (w["min_temp_c"] < 0)
    w["very_cold"] = w["min_temp_c"] < -10
    m = w.groupby(["year", "month"]).agg(
        days_read=("datetime", "size"), avg_temp=("mean_temp_c", "mean"), avg_min_temp=("min_temp_c", "mean"),
        freeze_thaw_share=("freeze_thaw", "mean"), very_cold_share=("very_cold", "mean"),
    ).reset_index()
    if (m["days_read"] < MIN_DAYS).any():
        raise ValueError(f"Too few temperature readings:\n{m[m['days_read'] < MIN_DAYS]}")

    # shares are of days with a reading, scaled to the full month so missing days do not look mild
    days = pd.to_datetime(m[["year", "month"]].assign(day=1)).dt.days_in_month
    m["freeze_thaw_days"] = (m["freeze_thaw_share"] * days).round(1)
    m["very_cold_days"] = (m["very_cold_share"] * days).round(1)
    m["prev_avg_temp"] = m["avg_temp"].shift(1)
    return m.drop(columns=["freeze_thaw_share", "very_cold_share"]).merge(rain, on=["year", "month"], validate="one_to_one")


def flooding_by_rain(requests):
    """City-wide flooding complaints a day, by precipitation on that day and the day before."""
    w = pd.read_csv(CLEAN / "weather/weather_clean.csv", parse_dates=["datetime"]).set_index("datetime")["total_precip_mm"]
    w = w.asfreq("D")
    two_days = (w + w.shift(1)).loc[str(FIRST_YEAR):str(LAST_BREAK_YEAR)].dropna()     # both days need a reading
    flood = requests[requests["service_request_type"].isin(FLOOD_TYPES)]
    per_day = flood.groupby(flood["creation_date"].dt.normalize()).size().reindex(two_days.index, fill_value=0)
    rows = []
    for name, (low, high) in RAIN_BANDS.items():
        hit = per_day[(two_days > low) & (two_days <= high)]
        rows.append((name, len(hit), hit.mean()))
    out = pd.DataFrame(rows, columns=["rain_two_days", "days", "complaints_per_day"])
    assert out["days"].sum() == len(two_days)
    return out


def pipes_by_ward():
    pipes = pd.read_csv(CLEAN / "watermains/watermains_clean.csv")
    parts = pd.read_csv(CLEAN / "watermains/watermain_ward_lengths.csv")
    parts = parts[parts["ward_model"] == 44].merge(
        pipes[["watermain_asset_identification", "watermain_material", "watermain_construction_year"]],
        on="watermain_asset_identification", validate="many_to_one",
    )
    parts["km"] = parts["length_m"] / 1000
    known = parts["watermain_construction_year"].notna()
    g = lambda mask: parts[mask].groupby("ward_num")["km"].sum()
    out = pd.DataFrame({"pipe_km": g(parts["km"] > 0)})
    # today's pipes, shares of pipes with a known year or material
    out["pct_pipe_pre_1960"] = g(known & (parts["watermain_construction_year"] < 1960)) / g(known)
    has_material = parts["watermain_material"].notna() & (parts["watermain_material"] != "UNK")
    out["pct_cast_iron"] = g(parts["watermain_material"] == "CI") / g(has_material)
    return out.fillna(0).reset_index()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    wards = load_wards(44).rename(columns={"num": "ward_num", "name": "ward_name"})

    breaks = pd.read_csv(CLEAN / "watermain_breaks/watermain_breaks_clean.csv", parse_dates=["break_date"])
    breaks["year"], breaks["month"] = breaks["break_date"].dt.year, breaks["break_date"].dt.month
    requests = pd.read_csv(CLEAN / "311/311_requests_clean.csv", parse_dates=["creation_date"])
    requests = requests[requests["ward_model"] == 44]
    requests["year"], requests["month"] = requests["creation_date"].dt.year, requests["creation_date"].dt.month

    # one row per ward and month, months without breaks count as 0
    grid = pd.MultiIndex.from_product(
        [wards["ward_num"].sort_values(), range(FIRST_YEAR, LAST_YEAR + 1), range(1, 13)], names=["ward_num", "year", "month"]
    ).to_frame(index=False)
    keys = ["ward_num", "year", "month"]
    count = lambda df, name: df.groupby(keys).size().rename(name).reset_index()
    monthly = (
        grid.merge(count(breaks, "breaks"), how="left")
        .merge(count(requests, "requests_all"), how="left")
        .merge(count(requests[requests["service_request_type"] == POSSIBLE_BREAK], "possible_breaks"), how="left")
        .merge(count(requests[requests["service_request_type"].isin(FLOOD_TYPES)], "flood_requests"), how="left")
    )
    counts = ["breaks", "requests_all", "possible_breaks", "flood_requests"]
    monthly[counts] = monthly[counts].fillna(0)
    monthly["breaks"] = monthly["breaks"].where(monthly["year"] <= LAST_BREAK_YEAR)   # unknown, not zero

    # history known on January 1 of each year, so predictions never see the year they predict
    pipes = pipes_by_ward()
    history = []
    for year in range(FIRST_YEAR, LAST_YEAR + 1):
        past = breaks[breaks["year"].between(year - HISTORY_YEARS, year - 1)]
        per_ward = past.groupby("ward_num").size().reindex(wards["ward_num"], fill_value=0)
        history.append(per_ward.rename("past_breaks").reset_index().assign(year=year))
    history = pd.concat(history).merge(pipes)
    history["past_breaks_per_km"] = history["past_breaks"] / HISTORY_YEARS / history["pipe_km"]

    weather = weather_by_month()
    monthly = (
        monthly.merge(history, on=["ward_num", "year"], validate="many_to_one")
        .merge(weather, on=["year", "month"], validate="many_to_one")
        .merge(wards[["ward_num", "ward_name"]], on="ward_num", validate="many_to_one")
    )
    assert len(monthly) == 44 * 12 * (LAST_YEAR - FIRST_YEAR + 1)
    expected = breaks["year"].between(FIRST_YEAR, LAST_BREAK_YEAR).sum()
    assert monthly["breaks"].sum() == expected, "breaks lost while grouping"

    # census: 2011 for 2010-2013, 2016 for 2014 onward
    census = pd.read_csv(ROOT / "data/transformed_data/census_wards/ward_features_wide.csv")
    census = census[census["ward_model"] == 44].drop(columns=["ward_model", "ward_name"]).rename(columns={"year": "census_year"})

    monthly.to_csv(OUT / "ward_month.csv", index=False)
    weather.to_csv(OUT / "weather_month.csv", index=False)
    flooding_by_rain(requests).to_csv(OUT / "flood_by_rain.csv", index=False)
    census.to_csv(OUT / "ward_census.csv", index=False)
    shapes = wards.copy()
    shapes["geometry"] = shapes.geometry.simplify(15)      # metres, keeps the map light
    (OUT / "wards_44.geojson").write_text(shapes.to_crs(4326).to_json(), encoding="utf-8")
    print(f"ward_month {monthly.shape}, breaks {int(expected):,}, weather months {len(weather)} -> {OUT}")


if __name__ == "__main__":
    main()
