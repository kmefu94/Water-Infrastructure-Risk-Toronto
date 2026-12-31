"""
Basement flooding counts by ward and year, one tidy table.

Input : data/raw_data/basement-flooding-by-ward/, data/raw_data/flood-reporting/
Output: data/cleaned_data/basement_flooding/basement_flooding_clean.csv
"""
import sys
import geopandas as gpd
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.utils.ward_assign import load_wards

RAW = ROOT / "data/raw_data"
WORKBOOK = RAW / "basement-flooding-by-ward/basaement-flooding-by-ward-open-data_jun-30-2023.xlsx"     # City's spelling
STORM = RAW / "flood-reporting/flood-reporting-wgs84.zip"
OUTPUT_PATH = ROOT / "data/cleaned_data/basement_flooding"
OUTPUT_PATH.mkdir(parents=True, exist_ok=True)

SHEETS = {"Basement Flooding by Ward": "basement_requests", "BFPSP by Ward": "subsidies_approved"}
FIRST_25_WARD_YEAR = 2019       # this file moved to 25 wards a year later than the 311 files
PARTIAL = {2023: "January to June only"}
STORM_PARTIAL = {2017: "storm requests to May 10 only"}


def read_sheet(sheet, name):
    """Long table: ward, year, count. Stops if the City's own totals do not add up."""
    df = pd.read_excel(WORKBOOK, sheet_name=sheet, header=1)
    df = df.rename(columns={df.columns[0]: "ward"}).dropna(subset=["ward"])
    df = df[~df["ward"].astype(str).str.startswith("Note")]
    years = {c: int(str(c)[:4]) for c in df.columns if str(c)[:4].isdigit()}
    df = df[["ward", *years]].rename(columns=years)
    total = df[df["ward"].isin(["Grand Total", "Total"])].iloc[0]
    rows = df[~df["ward"].isin(["Grand Total", "Total"])]
    gap = (rows.drop(columns="ward").sum() - total.drop("ward")).astype(float)
    gap = gap[gap != 0]
    long = rows.melt("ward", var_name="year", value_name=name).dropna(subset=[name])
    unknown = long[long["ward"] == "Missing Ward Info"].groupby("year")[name].sum()
    long = long[long["ward"] != "Missing Ward Info"].astype({"ward": int, "year": int, name: int})
    # each year must list exactly the wards of its own model
    for year, g in long.groupby("year"):
        expected = 25 if year >= FIRST_25_WARD_YEAR else 44
        if sorted(g["ward"]) != list(range(1, expected + 1)):
            raise ValueError(f"{sheet} {year}: wards do not match the {expected}-ward model")
    return long, gap, unknown


def read_storm():
    df = gpd.read_file(STORM).drop(columns="geometry")
    years = [c for c in df.columns if c.isdigit()]
    df["ward"] = df["AREA_NAME"].str.extract(r"\((\d+)\)")[0].astype(int)
    if sorted(df["ward"]) != list(range(1, 45)):
        raise ValueError("Storm file does not have the 44 wards")
    total_col = next(c for c in df.columns if c.startswith("Grand"))
    off = df[df[years].sum(axis=1) != df[total_col]][["ward", *years, total_col]]
    long = df.melt("ward", years, var_name="year", value_name="storm_requests").astype(int)
    return long, off


def main():
    tables, notes = [], []
    for sheet, name in SHEETS.items():
        long, gap, unknown = read_sheet(sheet, name)
        tables.append(long)
        notes += [f"{name}: {int(long[name].sum()):,} in {long['year'].min()} to {long['year'].max()}",
                  f"  years where wards do not add to the City total: {gap.to_dict() or 'none'}",
                  f"  requests with no ward, left out: {({int(y): int(v) for y, v in unknown.items() if v})}"]
    storm, off = read_storm()
    notes += [f"storm_requests: {int(storm['storm_requests'].sum()):,}, by year {storm.groupby('year')['storm_requests'].sum().to_dict()}",
              "  wards where years do not add to the City total: " + ("none" if off.empty else "\n" + off.to_string(index=False))]

    out = tables[0].merge(tables[1], how="outer", on=["ward", "year"]).merge(storm, how="left", on=["ward", "year"])
    out["ward_model"] = (out["year"] >= FIRST_25_WARD_YEAR).map({True: 25, False: 44})
    names = pd.concat([load_wards(m).drop(columns="geometry").assign(ward_model=m) for m in (44, 25)])
    out = out.rename(columns={"ward": "ward_num"}).merge(
        names.rename(columns={"num": "ward_num", "name": "ward_name"}), on=["ward_model", "ward_num"], validate="many_to_one")
    out["note"] = out["year"].map({**PARTIAL, **STORM_PARTIAL}).fillna("")
    counts = [*SHEETS.values(), "storm_requests"]
    out[counts] = out[counts].astype("Int64")       # blank means not collected that year, not zero
    out = out[["ward_model", "ward_num", "ward_name", "year", *counts, "note"]].sort_values(["ward_model", "year", "ward_num"], ascending=[False, True, True])
    if out.duplicated(["ward_model", "ward_num", "year"]).any() or out["ward_name"].isna().any():
        raise ValueError("Repeated or unnamed wards")

    out.to_csv(OUTPUT_PATH / "basement_flooding_clean.csv", index=False)
    report = ["BASEMENT FLOODING — CLEANING REPORT", "=" * 50, "", f"Rows: {len(out)}", *notes, "",
              "basement_requests   water or sewage in a basement: blocked drain, sewer backup or storm",
              "storm_requests      basement flooding from a storm (City code STEVN), created after July 8, 2013",
              "subsidies_approved  approved flood-protection subsidies, from 2013",
              f"44 wards to {FIRST_25_WARD_YEAR - 1}, 25 wards after. The 311 files switch one year earlier.",
              "Blank means not collected that year. It does not mean zero."]
    (OUTPUT_PATH / "basement_flooding_cleaning_report.txt").write_text("\n".join(report), encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
