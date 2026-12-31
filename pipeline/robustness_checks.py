"""
Do the main dashboard findings hold up? 44 wards, 2010 to 2016.

Input : data/transformed_data/dashboard/ (run the other three scripts first), cleaned 311,
        basement flooding, weather and ward census
Output: check_links.csv      income and elevation links under different 311 controls, and without 2013
        check_rates.csv      flooding reports per resident, per 311 request and per house, by income third
        check_rain.csv       complaints a day by rain amount, with ranges, by season and request type
        check_forecast.csv   break forecast with features removed, and with weather not known ahead
        check_intervals.csv  city breaks a month with an 80% range
        check_wards.csv      wards furthest from their expected street flooding reports
        check_counts.csv     how many records each step keeps, so every total can be traced
"""
import sys
import numpy as np
import pandas as pd
from pathlib import Path
from scipy.stats import rankdata
from sklearn.ensemble import HistGradientBoostingRegressor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils.ward_assign import load_wards
from analyze_demographics import NeighbourTest, PIPES_AND_DENSITY, adjust
from build_dashboard_data import FLOOD_TYPES, RAIN_BANDS
from train_break_model import FEATURES, TEST_YEARS, WEATHER

CLEAN = ROOT / "data/cleaned_data"
OUT = ROOT / "data/transformed_data/dashboard"
FIRST_YEAR, LAST_YEAR = 2010, 2016
YEARS = LAST_YEAR - FIRST_YEAR + 1
STORM_YEAR = 2013
DRAWS = 2000
# anything about water, sewers or drainage, whichever division handles it
WATER_WORDS = r"toronto water|water ponding|/ ponding|catch ?basin|culvert|ditch|road - sinking|standing water"
RAIN_GROUPS = {"flood": "Street flooding", "sewer": "Blocked sewer line", "garbage": "Garbage and recycling", "dry_other": "All other non-water requests"}


def read_requests():
    """Requests per ward, year and group, and per day and group. A request can be in more than one group."""
    by_ward, by_day = 0, 0
    steps = dict.fromkeys(["all", "all_cancelled", "all_no_ward", "flood", "flood_cancelled"], 0)
    use = ["creation_date", "ward", "service_request_type", "division", "status"]
    for part in pd.read_csv(CLEAN / "311/explore_311.csv", usecols=use, dtype=str, chunksize=500_000):
        part["year"] = part["creation_date"].str[:4].astype(int)
        part = part[part["year"].between(FIRST_YEAR, LAST_YEAR)]
        cancelled, is_flood = part["status"] == "Cancelled", part["service_request_type"].isin(FLOOD_TYPES)
        steps["all"] += len(part)
        steps["all_cancelled"] += cancelled.sum()
        steps["all_no_ward"] += (~cancelled & ~part["ward"].str.contains(r"\(\d+\)", na=False)).sum()
        steps["flood"] += is_flood.sum()
        steps["flood_cancelled"] += (is_flood & cancelled).sum()
        part = part[~cancelled]         # the same rule for every count
        kind, division = part["service_request_type"].fillna(""), part["division"].fillna("")
        water = division.eq("Toronto Water") | kind.str.contains(WATER_WORDS, case=False)
        garbage = division.eq("Solid Waste Management Services")
        groups = pd.DataFrame({
            "all": 1, "water": water, "non_water": ~water, "garbage": garbage & ~water, "dry_other": ~water & ~garbage,
            "sewer": kind.eq("Sewer Service Line-Blocked")}).astype(int)
        ward = pd.to_numeric(part["ward"].str.extract(r"\((\d+)\)")[0]).rename("ward_num")
        by_ward = groups.groupby([ward, part["year"]]).sum().add(by_ward, fill_value=0)
        by_day = groups.groupby(pd.to_datetime(part["creation_date"].str[:10])).sum().add(by_day, fill_value=0)

    # flooding from the cleaned file, like the rest of the dashboard: it also drops a few repeats sent at the same second
    flood = pd.read_csv(CLEAN / "311/311_requests_clean.csv", usecols=["creation_date", "ward_model", "ward_num", "service_request_type"])
    flood["year"] = flood["creation_date"].str[:4].astype(int)
    flood = flood[(flood["ward_model"] == 44) & flood["year"].between(FIRST_YEAR, LAST_YEAR) & flood["service_request_type"].isin(FLOOD_TYPES)]
    by_ward["flood"] = flood.groupby(["ward_num", "year"]).size().reindex(by_ward.index, fill_value=0)
    by_day["flood"] = flood.groupby(pd.to_datetime(flood["creation_date"].str[:10])).size().reindex(by_day.index, fill_value=0)
    return by_ward, by_day, steps


def count_trail(steps, t, rain):
    """One row per step from the source files to the numbers shown."""
    flood, every = int(t["flood_requests"].sum()), int(t["all_311"].sum())
    month = pd.read_csv(OUT / "ward_month.csv").query("year <= @LAST_YEAR")
    breaks = pd.read_csv(CLEAN / "watermain_breaks/watermain_breaks_clean.csv", usecols=["break_date"], parse_dates=["break_date"])
    in_years = int(breaks["break_date"].dt.year.between(FIRST_YEAR, LAST_YEAR).sum())
    shown = rain[(rain["days_used"] == "All days") & (rain["request_group"] == RAIN_GROUPS["flood"])]
    rain_days, rain_reports = int(shown["days"].sum()), int(round((shown["days"] * shown["per_day"]).sum()))
    all_days = (pd.Timestamp(LAST_YEAR, 12, 31) - pd.Timestamp(FIRST_YEAR, 1, 1)).days + 1
    repeats = steps["flood"] - steps["flood_cancelled"] - flood

    assert 0 <= repeats < 10, "unexplained gap in flooding reports"
    assert steps["all"] - steps["all_cancelled"] - steps["all_no_ward"] == every, "unexplained gap in 311 requests"
    assert flood == month["flood_requests"].sum() and in_years == t["breaks"].sum() == month["breaks"].sum(), "tables disagree"
    rows = [
        ("Street flooding reports", "In the 311 files", steps["flood"]),
        ("Street flooding reports", "Cancelled, removed", -steps["flood_cancelled"]),
        ("Street flooding reports", "Repeats at the same second, removed", -repeats),
        ("Street flooding reports", "Used on this page", flood),
        ("Street flooding reports in the rain charts", "Used on this page", flood),
        ("Street flooding reports in the rain charts", f"On {all_days - rain_days} days with a missing rain reading, removed", rain_reports - flood),
        ("Street flooding reports in the rain charts", f"Used, over {rain_days:,} of {all_days:,} days", rain_reports),
        ("All 311 requests", "In the 311 files", steps["all"]),
        ("All 311 requests", "Cancelled, removed", -steps["all_cancelled"]),
        ("All 311 requests", "No ward given, removed", -steps["all_no_ward"]),
        ("All 311 requests", "Used on this page", every),
        ("Water main breaks", "In the City file, 1990 to 2016", len(breaks)),
        ("Water main breaks", "Before 2010, removed", in_years - len(breaks)),
        ("Water main breaks", "Used on this page", in_years),
    ]
    return pd.DataFrame(rows, columns=["what", "step", "records"])


def ward_table(by_ward):
    t = pd.read_csv(OUT / "ward_risk.csv").set_index("ward_num").sort_index()
    census = pd.read_csv(OUT / "ward_census.csv").groupby("ward_num")
    t["high_earner"] = census["pct_income_150k_plus"].mean()

    totals = by_ward.groupby("ward_num").sum()
    assert (totals["flood"] == t["flood_requests"]).all() and (totals["all"] == t["all_311"]).all(), "311 counts do not match ward_risk.csv"
    for name in ["non_water", "garbage"]:
        t[name] = totals[name]
        t[f"{name}_per_1k"] = totals[name] / YEARS / t["population_total"] * 1000

    basement = pd.read_csv(CLEAN / "basement_flooding/basement_flooding_clean.csv")
    basement = basement[(basement["ward_model"] == 44) & basement["year"].between(FIRST_YEAR, LAST_YEAR)]
    t["basement"] = basement.groupby("ward_num")["basement_requests"].sum()
    # homes likely to have their own basement: everything but apartment buildings. Average of 2011 and 2016
    homes = pd.read_csv(CLEAN / "ward_census/ward_census_standard.csv")
    homes = homes[(homes["ward_model"] == 44) & (homes["section"] == "dwelling_type") & (homes["level"] == "leaf")]
    homes = homes[~homes["label"].str.contains("storeys")]
    assert homes["year"].nunique() == 2, "expected two census years"
    t["houses"] = homes.groupby(["ward_num", "year"])["value"].sum().groupby("ward_num").mean()
    t["basement_per_1k_houses"] = t["basement"] / YEARS / t["houses"] * 1000

    dry = by_ward[by_ward.index.get_level_values("year") != STORM_YEAR].groupby("ward_num").sum()
    t["flood_no_2013"] = dry["flood"] / (YEARS - 1) / t["population_total"] * 1000
    kept = basement[basement["year"] != STORM_YEAR].groupby("ward_num")["basement_requests"].sum()
    t["basement_no_2013"] = kept / (YEARS - 1) / t["population_total"] * 1000
    t["basement_houses_no_2013"] = kept / (YEARS - 1) / t["houses"] * 1000
    if t.isna().any().any():
        raise ValueError("Ward table has gaps")
    return t


def rank_link(x, y, controls):
    """Rank correlation with controls held equal. NaN if a redraw leaves nothing to compare."""
    base = np.column_stack([np.ones(len(x)), *[rankdata(c) for c in controls.T]])
    left = lambda a: a - base @ np.linalg.lstsq(base, a, rcond=None)[0]
    x, y = left(rankdata(x)), left(rankdata(y))
    size = np.linalg.norm(x) * np.linalg.norm(y)
    return x @ y / size if size > 1e-9 else np.nan


def link_checks(t):
    test = NeighbourTest(load_wards(44).set_index("num").sort_index())
    rng = np.random.default_rng(0)
    draws = rng.integers(0, len(t), size=(DRAWS, len(t)))
    controls = {
        "Nothing": [],
        "Pipes and density": PIPES_AND_DENSITY,
        "Pipes, density, all 311 requests": PIPES_AND_DENSITY + ["all_311_per_1k"],
        "Pipes, density, non-water 311 requests": PIPES_AND_DENSITY + ["non_water_per_1k"],
        "Pipes, density, garbage requests only": PIPES_AND_DENSITY + ["garbage_per_1k"],
    }
    jobs = [("flood_per_1k", m, c) for m in ["pct_low_income_lim_at", "high_earner", "elevation_m"] for c in controls]
    outcomes = ["basement_per_1k", "basement_per_1k_houses", "flood_no_2013", "basement_no_2013", "basement_houses_no_2013",
                "breaks_per_km", "reports_per_break"]
    jobs += [(o, m, "Nothing") for o in outcomes for m in ["pct_low_income_lim_at", "high_earner", "elevation_m"]]
    jobs += [("basement_per_1k_houses", m, "Pipes and density") for m in ["pct_low_income_lim_at", "elevation_m"]]
    jobs += [("elevation_m", m, "Nothing") for m in ["pct_low_income_lim_at", "high_earner"]]
    rows = []
    for outcome, measure, name in jobs:
        x, y, c = t[measure].to_numpy(), t[outcome].to_numpy(), t[controls[name]].to_numpy()
        r, p = test.link(x, y, c)
        again = [rank_link(x[d], y[d], c[d]) for d in draws]
        rows.append((outcome, measure, name, r, *np.nanpercentile(again, [2.5, 97.5]), p))
    out = pd.DataFrame(rows, columns=["outcome", "measure", "held_equal", "r", "r_low", "r_high", "p"])
    out["p_adjusted"] = adjust(out["p"].to_numpy())
    return out


def rates(t):
    """Counts are added up inside each third first, so big wards count for more."""
    third = pd.qcut(t["pct_low_income_lim_at"], 3, labels=["Fewest low incomes", "Middle", "Most low incomes"])
    s = t.groupby(third, observed=True)[["flood_requests", "basement", "population_total", "all_311", "non_water", "houses"]].sum()
    return pd.DataFrame({
        "street_per_1k_people": s["flood_requests"] / YEARS / s["population_total"] * 1000,
        "street_per_1k_non_water": s["flood_requests"] / s["non_water"] * 1000,
        "basement_per_1k_people": s["basement"] / YEARS / s["population_total"] * 1000,
        "basement_per_1k_houses": s["basement"] / YEARS / s["houses"] * 1000,
        "non_water_per_1k_people": s["non_water"] / YEARS / s["population_total"] * 1000,
    }).rename_axis("income_third").reset_index()


def rain_checks(by_day):
    w = pd.read_csv(CLEAN / "weather/weather_clean.csv", parse_dates=["datetime"]).set_index("datetime")["total_precip_mm"].asfreq("D")
    rain = (w + w.shift(1)).loc[str(FIRST_YEAR):str(LAST_YEAR)].dropna()
    d = by_day.reindex(rain.index, fill_value=0)
    d["band"] = pd.cut(rain, [-1, *[high for _, high in RAIN_BANDS.values()]], labels=list(RAIN_BANDS))
    warm = d.index.month.isin(range(5, 11))
    sets = [("All days", "flood", d), ("May to October", "flood", d[warm]), ("November to April", "flood", d[~warm]),
            ("Without 2013", "flood", d[d.index.year != STORM_YEAR])]
    sets += [("All days", g, d) for g in RAIN_GROUPS if g != "flood"]
    rng = np.random.default_rng(0)
    rows = []
    for name, group, part in sets:
        # redraw whole months, since days close together are alike
        month = part.index.to_period("M")
        total = part.groupby([month, "band"], observed=False)[group].sum().unstack().to_numpy(float)
        days = part.groupby([month, "band"], observed=False)[group].size().unstack().to_numpy(float)
        pick = rng.integers(0, len(total), size=(DRAWS, len(total)))
        with np.errstate(invalid="ignore", divide="ignore"):
            again = total[pick].sum(1) / days[pick].sum(1)
            average = total.sum(0) / days.sum(0)
        low, high = np.nanpercentile(again, [2.5, 97.5], axis=0)
        rows += [(name, RAIN_GROUPS[group], b, int(n), a, lo, hi) for b, n, a, lo, hi in zip(RAIN_BANDS, days.sum(0), average, low, high)]
    return pd.DataFrame(rows, columns=["days_used", "request_group", "rain_two_days", "days", "per_day", "low", "high"])


def forecast_checks():
    data = pd.read_csv(OUT / "ward_month.csv")
    data["log_past"] = np.log(data["past_breaks_per_km"] + 0.02)
    known = data.dropna(subset=["breaks", "prev_avg_temp"])
    base = pd.read_csv(OUT / "break_backtest.csv").set_index(["ward_num", "year", "month"])
    pipes = ["pct_pipe_pre_1960", "pct_cast_iron"]
    sets = {
        "Full model, real weather": (FEATURES, False),
        "Full model, average weather": (FEATURES, True),
        "Without today's pipe records": ([f for f in FEATURES if f not in pipes], False),
        "Without weather": ([f for f in FEATURES if f not in WEATHER], False),
        "Past breaks and month only": (["log_past", "month"], False),
    }
    guesses = {"Simple past-average rule": base["simple_rule"]}
    for name, (features, average_weather) in sets.items():
        parts = []
        for year in TEST_YEARS:
            train, test = known[known["year"] < year], known[known["year"] == year].copy()
            if average_weather:         # what someone could know on January 1
                usual = train.drop_duplicates(["year", "month"]).groupby("month")[WEATHER].mean()
                test = test.drop(columns=WEATHER).merge(usual.reset_index(), on="month")
            model = HistGradientBoostingRegressor(loss="poisson", max_iter=120, learning_rate=0.05, max_leaf_nodes=8,
                                                  min_samples_leaf=60, random_state=0)       # same settings as train_break_model.py
            model.fit(train[features], train["breaks"] / train["pipe_km"], sample_weight=train["pipe_km"])
            test["guess"] = model.predict(test[features]) * test["pipe_km"]
            parts.append(test.set_index(["ward_num", "year", "month"])["guess"])
        guesses[name] = pd.concat(parts).reindex(base.index)
    assert np.allclose(guesses["Full model, real weather"], base["predicted"], atol=1e-3), "does not match break_backtest.csv"

    miss = pd.DataFrame({k: (v - base["breaks"]).abs() for k, v in guesses.items()})
    by_month = miss.groupby(["year", "month"]).mean()          # redraw months: wards share the same weather
    pick = np.random.default_rng(0).integers(0, len(by_month), size=(DRAWS, len(by_month)))
    rows = []
    for name in guesses:
        gain = (by_month["Simple past-average rule"] - by_month[name]).to_numpy()
        yearly = pd.DataFrame({"a": base["breaks"], "g": guesses[name]}).groupby(["year", "ward_num"]).sum()
        rank = np.mean([g["a"].corr(g["g"], method="spearman") for _, g in yearly.groupby("year")])
        rows.append((name, miss[name].mean(), gain.mean(), *np.percentile(gain[pick].mean(1), [2.5, 97.5]), rank))
    scores = pd.DataFrame(rows, columns=["method", "mean_error", "gain", "gain_low", "gain_high", "ward_rank_match"])

    # 80% range for the city each month, from how far off the other three test years were
    city = pd.DataFrame({"actual": base["breaks"], "real": guesses["Full model, real weather"],
                         "predicted": guesses["Full model, average weather"]}).groupby(["year", "month"]).sum().reset_index()
    for year in TEST_YEARS:
        other = city[city["year"] != year]
        low, high = np.quantile(other["actual"] / other["predicted"], [0.1, 0.9])
        here = city["year"] == year
        city.loc[here, "low"], city.loc[here, "high"] = city.loc[here, "predicted"] * low, city.loc[here, "predicted"] * high
    return scores, city.drop(columns="real")


def odd_wards(t):
    """Furthest from what pipes, density and demographics predict, using a model that never saw the ward."""
    o = t[["ward_name", "flood_per_1k", "flood_per_1k_expected", "elevation_m", "pct_low_income_lim_at", "non_water_per_1k"]].copy()
    o["times_expected"] = o["flood_per_1k"] / o["flood_per_1k_expected"]
    o["street_per_1k_non_water"] = t["flood_requests"] / t["non_water"] * 1000
    return o.sort_values("times_expected", ascending=False).reset_index()


def main():
    by_ward, by_day, steps = read_requests()
    t = ward_table(by_ward)
    scores, city = forecast_checks()
    tables = {"links": link_checks(t), "rates": rates(t), "rain": rain_checks(by_day), "forecast": scores,
              "intervals": city, "wards": odd_wards(t)}
    tables["counts"] = count_trail(steps, t, tables["rain"])
    old = pd.read_csv(OUT / "flood_by_rain.csv")["complaints_per_day"]
    assert np.allclose(tables["rain"]["per_day"][:len(old)], old), "rain averages do not match flood_by_rain.csv"
    pd.set_option("display.width", 220, "display.max_columns", 30)
    for name, table in tables.items():
        table.round(5).to_csv(OUT / f"check_{name}.csv", index=False)
        print(f"\n{name}\n{table.round(3).to_string(index=False)}")
    inside = city["actual"].between(city["low"], city["high"]).mean()
    print(f"\n80% range held the real number in {inside:.0%} of months")


if __name__ == "__main__":
    main()
