import geopandas as gpd
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data/raw_data"
OUTPUT_PATH = ROOT / "data/cleaned_data/ward_crosswalk"

SHP_NEIGHBOURHOODS = DATA_PATH / "neighbourhoods/Neighbourhoods - 4326.shp"
SHP_25WARD = DATA_PATH / "city-wards-boundaries/25-ward-model-december-2018/WARD_WGS84.shp"
SHP_44WARD = DATA_PATH / "city-wards-boundaries/44-ward-model-may-2010/icitw_wgs84.shp"

AREA_CRS = 2952          # metres, same CRS as the watermain data
MIN_SHARE = 0.01         # overlaps under 1% of an old ward are boundary noise


def load_layers():
    neighbourhoods = gpd.read_file(SHP_NEIGHBOURHOODS)[["AREA_SH5", "AREA_NA7", "geometry"]]
    neighbourhoods.columns = ["neighbourhood_code", "neighbourhood_name", "geometry"]

    wards_25 = gpd.read_file(SHP_25WARD)[["AREA_S_CD", "AREA_NAME", "geometry"]]
    wards_25.columns = ["ward_25_num", "ward_25_name", "geometry"]
    wards_25["ward_25_num"] = wards_25["ward_25_num"].astype(int)

    wards_44 = gpd.read_file(SHP_44WARD)[["SCODE_NAME", "NAME", "geometry"]]
    wards_44.columns = ["ward_44_num", "ward_44_name", "geometry"]
    wards_44["ward_44_num"] = wards_44["ward_44_num"].astype(int)
    wards_44["ward_44_name"] = wards_44["ward_44_name"].str.replace(r"\s*\(\d+\)$", "", regex=True)

    return tuple(layer.to_crs(AREA_CRS) for layer in (neighbourhoods, wards_25, wards_44))


def build_area_crosswalk(wards_44, wards_25):
    """One row per old ward / new ward overlap. Multiply old-ward counts by share_of_ward_44."""
    overlap = gpd.overlay(wards_44, wards_25, how="intersection", keep_geom_type=True)
    overlap["overlap_sq_km"] = overlap.area / 1e6

    old_total = overlap.groupby("ward_44_num")["overlap_sq_km"].transform("sum")
    overlap = overlap[overlap["overlap_sq_km"] / old_total >= MIN_SHARE].copy()

    # rescale so every old ward adds up to exactly 1 after dropping noise
    old_total = overlap.groupby("ward_44_num")["overlap_sq_km"].transform("sum")
    overlap["share_of_ward_44"] = overlap["overlap_sq_km"] / old_total
    overlap["is_primary"] = (
        overlap["share_of_ward_44"] == overlap.groupby("ward_44_num")["share_of_ward_44"].transform("max")
    )

    cols = ["ward_44_num", "ward_44_name", "ward_25_num", "ward_25_name", "overlap_sq_km", "share_of_ward_44", "is_primary"]
    return (
        overlap[cols]
        .sort_values(["ward_44_num", "share_of_ward_44"], ascending=[True, False])
        .round({"overlap_sq_km": 4, "share_of_ward_44": 6})
        .reset_index(drop=True)
    )


def build_neighbourhood_crosswalk(neighbourhoods, wards_25, wards_44):
    """Ward that holds each neighbourhood's centre point, in both ward models."""
    centres = neighbourhoods.copy()
    centres["geometry"] = neighbourhoods.geometry.representative_point()

    n_to_25 = gpd.sjoin(centres, wards_25, how="left", predicate="within").drop(columns="index_right")
    both = gpd.sjoin(n_to_25, wards_44, how="left", predicate="within").drop(columns="index_right")
    return pd.DataFrame(both.drop(columns="geometry"))


def main():
    neighbourhoods, wards_25, wards_44 = load_layers()
    print(f"Neighbourhoods {len(neighbourhoods)}, 25-ward {len(wards_25)}, 44-ward {len(wards_44)}")

    area = build_area_crosswalk(wards_44, wards_25)
    hoods = build_neighbourhood_crosswalk(neighbourhoods, wards_25, wards_44)

    # every ward in both models must be covered
    assert area["ward_44_num"].nunique() == 44 and area["ward_25_num"].nunique() == 25
    assert area.groupby("ward_44_num")["share_of_ward_44"].sum().between(0.9999, 1.0001).all()
    assert len(hoods) == len(neighbourhoods) and hoods.notna().all().all()

    OUTPUT_PATH.mkdir(parents=True, exist_ok=True)
    area.to_csv(OUTPUT_PATH / "ward_44_to_25_area.csv", index=False)
    hoods.to_csv(OUTPUT_PATH / "neighbourhood_ward_crosswalk.csv", index=False)
    print(f"44->25 area crosswalk: {len(area)} rows")
    print(f"Neighbourhood crosswalk: {len(hoods)} rows")
    print(f"Output -> {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
