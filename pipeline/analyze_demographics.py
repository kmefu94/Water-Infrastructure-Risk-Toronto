"""
Do ward demographics or terrain go with water main breaks or flooding? 44 wards, 2010 to 2016.

Input : data/transformed_data/dashboard/ (run build_dashboard_data.py first), cleaned 311,
        basement flooding and elevation
Output: ward_risk.csv          one row per ward: outcomes, controls, demographics, expected values
        demographic_links.csv  one row per outcome, demographic or terrain measure, and control set
        income_terrain.csv    do lower-income wards sit lower?
        area_test.csv          how well each feature set predicts parts of the city it never saw

These are ward averages. They show patterns between places, not causes and not households.
"""
import sys
import numpy as np
import pandas as pd
from pathlib import Path
from scipy.stats import rankdata
from sklearn.cluster import KMeans
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils.ward_assign import load_wards
from build_dashboard_data import FLOOD_TYPES

CLEAN = ROOT / "data/cleaned_data"
OUT = ROOT / "data/transformed_data/dashboard"
FIRST_YEAR, LAST_YEAR = 2010, 2016
YEARS = LAST_YEAR - FIRST_YEAR + 1

DEMOGRAPHICS = {
    "median_household_income": "Median household income",
    "pct_low_income_lim_at": "Low income",
    "unemployment_rate": "Unemployment",
    "pct_university_plus": "University degree",
    "pct_apartment": "Lives in apartment",
    "pct_single_parent": "Single-parent families",
    "pct_age_65_plus": "Age 65 and over",
    "pct_vm_not_visible_minority": "Not a visible minority",
    "pct_vm_black": "Black",
    "pct_vm_east_asian": "East Asian",
    "pct_vm_south_asian": "South Asian",
    "pct_vm_southeast_asian": "Southeast Asian",
    "pct_vm_latin_american": "Latin American",
    "pct_vm_middle_eastern": "Middle Eastern",
}
# along streets with a water main, so ravines and parks do not count
TERRAIN = {
    "elevation_m": "Average elevation",
    "pct_flat": "Nearly flat streets",
    "pct_low_lying": "Low-lying streets",
}
FLAT_SLOPE_PCT = 1
LOW_BY_M = 2            # this far below the average land within 500 m
GROUPS = {"Demographic": DEMOGRAPHICS, "Terrain": TERRAIN}
OUTCOMES = {
    "breaks_per_km": "Water main breaks per km",
    "flood_per_1k": "Street flooding complaints per 1,000 residents",
    "basement_per_1k": "Basement flooding requests per 1,000 residents",
    "storm_per_1k": "Storm basement flooding per 1,000 residents, 2013 to 2016",
    "reports_per_break": "311 break reports per confirmed break",
}
PIPES_AND_DENSITY = ["pct_pipe_pre_1960", "pct_cast_iron", "density"]
CONTROLS = {
    "none": [],
    "pipes_density": PIPES_AND_DENSITY,
    "pipes_density_311use": PIPES_AND_DENSITY + ["all_311_per_1k"],
}
SHUFFLES = 9999
AREAS, SPLITS = 6, 20
MAIN_SET = "Pipes, density, demographics"


def ward_table(wards):
    monthly = pd.read_csv(OUT / "ward_month.csv")
    monthly = monthly[monthly["year"].between(FIRST_YEAR, LAST_YEAR)]
    g = monthly.groupby("ward_num")
    t = g[["ward_name", "pipe_km", "pct_pipe_pre_1960", "pct_cast_iron"]].first()
    t[["breaks", "possible_breaks"]] = g[["breaks", "possible_breaks"]].sum()

    req = pd.read_csv(CLEAN / "311/311_requests_clean.csv", usecols=["creation_date", "ward_model", "ward_num", "service_request_type"])
    req = req[(req["ward_model"] == 44) & req["creation_date"].str[:4].astype(int).between(FIRST_YEAR, LAST_YEAR)]
    t["flood_requests"] = req[req["service_request_type"].isin(FLOOD_TYPES)].groupby("ward_num").size()

    # every 311 request of any kind: how much each ward uses 311 at all. Cancelled ones are left out, as in the cleaned file
    total = 0
    for part in pd.read_csv(CLEAN / "311/explore_311.csv", usecols=["creation_date", "ward", "status"], dtype=str, chunksize=500_000):
        part = part[(part["status"] != "Cancelled") & part["creation_date"].str[:4].astype(int).between(FIRST_YEAR, LAST_YEAR)]
        nums = pd.to_numeric(part["ward"].str.extract(r"\((\d+)\)")[0])
        total = nums.value_counts().add(total, fill_value=0)
    t["all_311"] = total

    census = pd.read_csv(OUT / "ward_census.csv").groupby("ward_num")[["population_total", *DEMOGRAPHICS]].mean()
    t = t.join(census)      # average of the 2011 and 2016 census
    t["area_km2"] = wards.geometry.area / 1e6
    t["density"] = t["population_total"] / t["area_km2"]
    t["breaks_per_km"] = t["breaks"] / YEARS / t["pipe_km"]
    t["flood_per_1k"] = t["flood_requests"] / YEARS / t["population_total"] * 1000
    t["all_311_per_1k"] = t["all_311"] / YEARS / t["population_total"] * 1000
    basement = pd.read_csv(CLEAN / "basement_flooding/basement_flooding_clean.csv")
    basement = basement[(basement["ward_model"] == 44) & basement["year"].between(FIRST_YEAR, LAST_YEAR)].groupby("ward_num")
    t["basement_per_1k"] = basement["basement_requests"].sum() / YEARS / t["population_total"] * 1000
    t["storm_per_1k"] = basement["storm_requests"].sum() / t["population_total"] * 1000       # total, almost all July 2013
    grid = pd.read_csv(CLEAN / "elevation/elevation_grid_50m.csv")
    streets = grid[grid["on_street"]].groupby("ward_44_num")
    t["elevation_m"] = streets["elevation_m"].mean()
    t["pct_flat"] = streets["slope_pct"].apply(lambda s: (s < FLAT_SLOPE_PCT).mean())
    t["pct_low_lying"] = streets["height_vs_500m"].apply(lambda h: (h < -LOW_BY_M).mean())
    t["reports_per_break"] = t["possible_breaks"] / t["breaks"]
    if len(t) != 44 or t.isna().any().any():
        raise ValueError(f"Ward table has gaps:\n{t.isna().sum()[lambda s: s > 0]}")
    return t


class NeighbourTest:
    """
    Rank correlation with a p-value that allows for neighbouring wards being alike.
    It compares against made-up maps that are just as clustered as the real one
    (Moran spectral randomisation), so clustering alone cannot look like a link.
    """
    def __init__(self, wards):
        near = np.array([wards.geometry.intersects(g.buffer(20)) for g in wards.geometry], dtype=float)
        np.fill_diagonal(near, 0)
        self.w = np.maximum(near, near.T)
        n = len(wards)
        centre = np.eye(n) - 1 / n
        _, self.vectors = np.linalg.eigh(centre @ self.w @ centre)
        self.signs = np.random.default_rng(0).choice([-1, 1], size=(SHUFFLES, n))

    @staticmethod
    def scale(a):
        a = a - a.mean(-1, keepdims=True)
        return a / np.linalg.norm(a, axis=-1, keepdims=True)

    def clustering(self, y):
        y = self.scale(rankdata(y))
        return len(y) / self.w.sum() * (y @ self.w @ y)

    def link(self, x, y, controls):
        base = np.column_stack([np.ones(len(x)), *[rankdata(c) for c in controls.T]])
        left = lambda a: a - base @ np.linalg.lstsq(base, a, rcond=None)[0]
        x, y = self.scale(left(rankdata(x))), self.scale(left(rankdata(y)))
        fake = self.scale((self.signs * (self.vectors.T @ y)) @ self.vectors.T)
        r = x @ y
        return r, (1 + (np.abs(fake @ x) >= abs(r) - 1e-12).sum()) / (SHUFFLES + 1)


def adjust(p):
    """Benjamini-Hochberg: allow for testing many measures at once."""
    order = np.argsort(p)[::-1]
    out = np.empty(len(p))
    out[order] = np.minimum.accumulate(np.asarray(p)[order] * len(p) / np.arange(len(p), 0, -1))
    return out


def demographic_links(t, test):
    rows = []
    for outcome in OUTCOMES:
        for name, controls in CONTROLS.items():
            for group, measures in GROUPS.items():
                block = [(m, *test.link(t[m], t[outcome], t[controls].to_numpy())) for m in measures]
                block = pd.DataFrame(block, columns=["measure", "r", "p"])
                block["p_adjusted"] = adjust(block["p"].to_numpy())
                rows.append(block.assign(outcome=outcome, controls=name, group=group, label=block["measure"].map(measures)))
    return pd.concat(rows)[["outcome", "controls", "group", "measure", "label", "r", "p", "p_adjusted"]]


def hidden_area_predictions(X, y, points, seed):
    """Cut the city into areas, predict each one from the others."""
    area = KMeans(AREAS, n_init=5, random_state=seed).fit_predict(points)
    guess, average = np.zeros(len(y)), np.zeros(len(y))
    for a in range(AREAS):
        hide = area == a
        model = make_pipeline(StandardScaler(), RidgeCV(np.logspace(-1, 4, 30)))
        guess[hide] = model.fit(X[~hide], y[~hide]).predict(X[hide])
        average[hide] = y[~hide].mean()
    return guess, 1 - ((y - guess) ** 2).sum() / ((y - average) ** 2).sum()


def area_test(t, wards):
    points = np.column_stack([wards.geometry.centroid.x, wards.geometry.centroid.y])
    demo = [m for m in DEMOGRAPHICS if m != "pct_vm_not_visible_minority"]     # the groups already add up to it
    sets = {
        "Pipes and density": PIPES_AND_DENSITY,
        "Demographics": demo,
        "Terrain": list(TERRAIN),
        MAIN_SET: PIPES_AND_DENSITY + demo,
        "Same + terrain": PIPES_AND_DENSITY + demo + list(TERRAIN),
        "Same + terrain + overall 311 use": PIPES_AND_DENSITY + demo + list(TERRAIN) + ["all_311_per_1k"],
    }
    rows = []
    for outcome in ["breaks_per_km", "flood_per_1k", "basement_per_1k", "storm_per_1k"]:
        y = np.log(t[outcome].to_numpy())
        for name, cols in sets.items():
            runs = [hidden_area_predictions(t[cols].to_numpy(), y, points, s) for s in range(SPLITS)]
            scores = [s for _, s in runs]
            rows.append((outcome, name, np.mean(scores), min(scores), max(scores)))
            if name == MAIN_SET:
                t[f"{outcome}_expected"] = np.exp(np.mean([g for g, _ in runs], axis=0))
    return pd.DataFrame(rows, columns=["outcome", "features", "r2", "r2_low", "r2_high"])


def main():
    wards = load_wards(44).set_index("num").sort_index()
    t = ward_table(wards).sort_index()
    test = NeighbourTest(wards)
    links = demographic_links(t, test)
    scores = area_test(t, wards)
    income = pd.DataFrame([(m, TERRAIN[m], *test.link(t["pct_low_income_lim_at"], t[m], t[[]].to_numpy())) for m in TERRAIN],
                          columns=["measure", "label", "r", "p"])
    income["p_adjusted"] = adjust(income["p"].to_numpy())

    t.reset_index().to_csv(OUT / "ward_risk.csv", index=False)
    links.to_csv(OUT / "demographic_links.csv", index=False)
    income.to_csv(OUT / "income_terrain.csv", index=False)
    scores.to_csv(OUT / "area_test.csv", index=False)

    print("Clustering on map (0 = none):", {o: round(test.clustering(t[o]), 2) for o in OUTCOMES})
    show = links.assign(cell=links["r"].map("{:+.2f}".format) + np.where(links["p_adjusted"] < 0.05, "*", ""))
    print(show.pivot(index=["group", "label"], columns=["outcome", "controls"], values="cell").to_string())
    print(income.round(3).to_string(index=False))
    print(scores.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
