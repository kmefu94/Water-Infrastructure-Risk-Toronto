"""
Predict monthly water main breaks per ward. 44 wards.

Input : data/transformed_data/dashboard/ward_month.csv
Output: break_backtest.csv   2013 to 2016, each year predicted from earlier years only
        break_scores.csv     error of the model and of a simple rule
        break_scenarios.csv  2017 under a mild, typical and severe winter

2017 is the first year without break records, so those numbers cannot be checked.
"""
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_poisson_deviance

OUT = Path(__file__).resolve().parents[1] / "data/transformed_data/dashboard"
WEATHER = ["avg_temp", "prev_avg_temp", "freeze_thaw_days", "very_cold_days"]
FEATURES = ["log_past", "pct_pipe_pre_1960", "pct_cast_iron", "month"] + WEATHER
TEST_YEARS = range(2013, 2017)
NEXT_YEAR = 2017


def fit(train):
    model = HistGradientBoostingRegressor(
        loss="poisson", max_iter=120, learning_rate=0.05, max_leaf_nodes=8, min_samples_leaf=60, random_state=0)
    return model.fit(train[FEATURES], train["breaks"] / train["pipe_km"], sample_weight=train["pipe_km"])


def predict(model, rows):
    return model.predict(rows[FEATURES]) * rows["pipe_km"]


def main():
    data = pd.read_csv(OUT / "ward_month.csv")
    data["log_past"] = np.log(data["past_breaks_per_km"] + 0.02)
    known = data.dropna(subset=["breaks", "prev_avg_temp"])     # January 2010 has no earlier month

    tested = []
    for year in TEST_YEARS:
        train, test = known[known["year"] < year], known[known["year"] == year].copy()
        test["predicted"] = predict(fit(train), test)
        # simple rule: the ward's past 5-year rate, spread over months like past years
        share = train.groupby("month")["breaks"].sum() / train["breaks"].sum()
        test["simple_rule"] = (test["past_breaks_per_km"] * test["pipe_km"] * test["month"].map(share)).clip(lower=0.01)
        tested.append(test)
    tested = pd.concat(tested)

    rows = []
    for name in ["predicted", "simple_rule"]:
        for year, g in [*tested.groupby("year"), ("all", tested)]:
            by_ward = g.groupby(["year", "ward_num"])[["breaks", name]].sum()
            rank = by_ward.groupby("year").apply(lambda x: x["breaks"].corr(x[name], method="spearman")).mean()
            rows.append((name, year, mean_absolute_error(g["breaks"], g[name]), mean_poisson_deviance(g["breaks"], g[name]),
                         rank, g[name].sum() / g["breaks"].sum()))
    scores = pd.DataFrame(rows, columns=["method", "year", "mean_error", "poisson_deviance", "ward_rank_match", "predicted_over_actual"])

    # winters from this record, picked by total very cold days in January to March
    model = fit(known)
    winter = known[known["month"] <= 3].drop_duplicates(["year", "month"]).groupby("year")["very_cold_days"].sum()
    winter = winter[winter.index >= 2011].sort_values()          # 2010 has no full January
    picks = {"Mild": winter.index[0], "Typical": winter.index[len(winter) // 2], "Severe": winter.index[-1]}
    base = data[data["year"] == NEXT_YEAR].drop(columns=WEATHER)
    scenarios = []
    for name, year in picks.items():
        w = data[data["year"] == year].drop_duplicates("month")[["month", *WEATHER]]
        s = base.merge(w, on="month", validate="many_to_one")
        s["predicted"] = predict(model, s)
        scenarios.append(s.assign(scenario=name, weather_from=year))
    scenarios = pd.concat(scenarios)

    keep = ["ward_num", "ward_name", "year", "month", "pipe_km"]
    tested[keep + ["breaks", "predicted", "simple_rule"]].round(4).to_csv(OUT / "break_backtest.csv", index=False)
    scores.round(4).to_csv(OUT / "break_scores.csv", index=False)
    scenarios[keep + ["scenario", "weather_from", "predicted"]].round(4).to_csv(OUT / "break_scenarios.csv", index=False)
    print(scores.round(3).to_string(index=False))
    print(scenarios.groupby(["scenario", "weather_from"])["predicted"].sum().round(0))
    print("actual per year", known.groupby("year")["breaks"].sum().to_dict())


if __name__ == "__main__":
    main()
