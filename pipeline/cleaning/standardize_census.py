"""
Standardize ward census data across years and ward models.

Reads the original City workbooks (raw data is not changed) and writes one long table:
    data/cleaned_data/ward_census/ward_census_standard.csv

How to use the table
- Join key is ward_model + ward_num. Ward 5 in the 44-ward model is not ward 5 in the 25-ward model.
- For comparable counts: keep level == "leaf", then sum value by standard_label.
- level: total     = published section total
         leaf      = one part of the section, leaves add up to the total
         subtotal  = published rollup or extra detail, do not add to leaves
         statistic = median, average, rate or percent, never sum
- nhs_2011 ethnic_origin: a ward value of 0 can mean hidden for privacy, not zero people.
- population_age: the 44-ward files count everyone, the 25-ward files count private households only (about 1.5% fewer).
- occupation: codes changed in 2021, managers moved between groups. Do not compare 2021 with earlier years.
- ethnic_origin leaves do not add up to the total, people can report several origins.
"""
import re
import sys
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.utils.ward_map import WARD_25_NAMES

RAW_25 = ROOT / "data/raw_data/ward-profiles-25-ward-model/2023-wardprofiles-2011-2021-censusdata_rev0719.xlsx"
RAW_44 = ROOT / "data/raw_data/ward-profiles-44-ward-model"
CROSSWALK = ROOT / "data/cleaned_data/ward_crosswalk/ward_44_to_25_area.csv"
OUTPUT_FILE = ROOT / "data/cleaned_data/ward_census/ward_census_standard.csv"

# ward_model, year, source, file, sheet
# nhs_2011 = National Household Survey, voluntary, less reliable for small areas
SHEETS = [
    (44, 2011, "census", RAW_44 / "ward-profiles-2011-census-data.xlsx", "2011"),
    (44, 2011, "nhs_2011", RAW_44 / "ward-profiles-2011-national-household-survey-data.xlsx", "One Variable"),
    (44, 2016, "census", RAW_44 / "ward-profiles-2016-census-data.xlsx", "One Variable"),
    (25, 2011, "census", RAW_25, "2011 Census"),
    (25, 2016, "census", RAW_25, "2016 Census One Variable"),
    (25, 2021, "census", RAW_25, "2021 One Variable"),
]

SAMPLE = r"( - 25% sample data)?$"


def same(*labels):
    return {label: label for label in labels}


# ----------------------------
# SECTIONS
# ----------------------------
# start    = header rows that open the section, one per workbook wording
# leaves   = source label -> standard label
# subtotal = known labels that must not be added to the leaves
# check    = False when leaves are not expected to add up to the section total

LONE_PARENT_START = [
    r"^Total lone-parent families by sex of parent and number of children$",   # 2011
    r"^Total - Lone-parent census families in private households" + SAMPLE,    # 2016
    r"^Total one-parent families$",                                            # 2021
]
COUPLE_START = [
    r"^Total couple families by family structure and number of children$",     # 2011
    r"^Total - Couple census families in private households" + SAMPLE,         # 2016
    r"^Total couple families$",                                                # 2021
]
COUPLE_LABELS = {
    "With children at home": "Couples with children",         # 2011
    "Couples with children": "Couples with children",         # 2016
    "With children": "Couples with children",                 # 2021
    "Without children at home": "Couples without children",
    "Couples without children": "Couples without children",
    "Without children": "Couples without children",
}
CHILD_COUNT_LABELS = same("1 child", "2 children", "3 or more children")
PARENT_SEX_LABELS = {
    "Female parent": "Lone parent, woman",
    "in which the parent is a woman+": "Lone parent, woman",
    "Male parent": "Lone parent, man",
    "in which the parent is a man+": "Lone parent, man",
}

SECTIONS = {
    "population_age": {
        "topic": "population",
        "start": [r"^Total - Age$", r"^Total population by age groups$", r"^Total population in private households$"],
        "leaves": {
            **same(*[f"{a} to {a + 4} years" for a in range(0, 85, 5)]),
            "85 to 89 years": "85 years and over",
            "90 years and over": "85 years and over",
            "85 years and over": "85 years and over",
        },
        "subtotal": {f"{a} years" for a in range(15, 20)},
    },
    "dwelling_type": {
        "topic": "dwellings",
        "start": [r"^Total( number of| -) [Oo]ccupied private dwellings by structural type of dwelling" + SAMPLE],
        "leaves": {
            **same("Single-detached house", "Semi-detached house", "Row house", "Other single-attached house", "Movable dwelling"),
            "Apartment, duplex": "Apartment or flat in a duplex",
            "Apartment or flat in a duplex": "Apartment or flat in a duplex",
            "Apartment, building that has five or more storeys": "Apartment, five or more storeys",
            "Apartment in a building that has five or more storeys": "Apartment, five or more storeys",
            "Apartment, building that has fewer than five storeys": "Apartment, fewer than five storeys",
            "Apartment in a building that has fewer than five storeys": "Apartment, fewer than five storeys",
        },
    },
    "tenure": {
        "topic": "dwellings",
        "start": [r"^Total - Tenure( \(includes band housing\))?$", r"^Total number of private households by tenure$"],
        "leaves": {"Owned": "Owned", "Owner": "Owned", "Rented": "Rented", "Renter": "Rented"},
        "subtotal": {
            "Part of a condominium", "Not part of a condominium",
            "Owned - Part of a condominium", "Owned - Not part of a condominium",
            "Rented - Part of a condominium", "Rented - Not part of a condominium",
        },
    },
    "condo": {
        "topic": "dwellings",
        "start": [r"^Total - Tenure( \(includes band housing\))?$"],
        "leaves": {
            "Part of a condominium": "Condo",                 # listed under Owned and again under Rented
            "Owned - Part of a condominium": "Condo",
            "Rented - Part of a condominium": "Condo",
            "Not part of a condominium": "Not condo",
            "Owned - Not part of a condominium": "Not condo",
            "Rented - Not part of a condominium": "Not condo",
        },
        "subtotal": {"Owned", "Rented"},
    },
    "dwelling_age": {
        "topic": "dwellings",
        "start": [r"^Total( number of| -) [Oo]ccupied private dwellings by period of construction" + SAMPLE],
        "leaves": {
            **same("1960 or before", "1961 to 1980", "1981 to 1990", "1991 to 2000", "2001 to 2005", "2006 to 2010"),
            "2006 to 2011": "2006 to 2010",                   # 2011 survey, runs to May 2011
            "2011 to 2015": "2011 to census year",
            "2011 to 2016": "2011 to census year",
            "2016 to 2021": "2011 to census year",
        },
    },
    "household_size": {
        "topic": "households",
        "start": [r"^Total( number of| -) [Pp]rivate households by household size" + SAMPLE],
        "leaves": {
            **same("1 person", "2 persons", "3 persons", "4 persons", "5 or more persons"),
            "5 persons": "5 or more persons",
            "6 or more persons": "5 or more persons",
        },
    },
    "household_type": {
        "topic": "households",
        "start": [r"^Total( number of| -) [Pp]rivate households by household type" + SAMPLE, r"^Total - Household type" + SAMPLE],
        "leaves": {
            # 2011
            "One-family only households": "One-family",
            "One-family households with persons not in a census family": "One-family",
            "Two-or-more-family households": "Multiple-family",
            "Two-or-more-person households": "Non-family",
            "One-person households": "Non-family",            # also 2021
            # 2016
            "One-census-family households": "One-family",
            "Multiple-census-family households": "Multiple-family",
            "Non-census-family households": "Non-family",
            # 2021
            "One-census-family households without additional persons": "One-family",
            "One-census-family households with additional persons": "One-family",
            "Multigenerational households": "Multigenerational",
            "Two-or-more-person non-census-family households": "Non-family",
        },
        "subtotal": {
            "Census family households", "Couple family households", "With children", "Without children",
            "Lone-parent family households", "Other family households", "Non-census family households",
            "Couple-family households", "One-parent-family households",
        },
    },
    "couples": {
        "topic": "families",
        "start": COUPLE_START,
        "leaves": COUPLE_LABELS,
        "subtotal": {"Married couples", "Common-law couples", *CHILD_COUNT_LABELS},
    },
    "couple_child_count": {
        "topic": "families",
        "start": COUPLE_START[:2],                            # not published for 2021
        "leaves": CHILD_COUNT_LABELS,
        "subtotal": {"Married couples", "Common-law couples", *COUPLE_LABELS},
        "check": False,                                       # total includes couples without children
    },
    "lone_parent_child_count": {
        "topic": "families",
        "start": LONE_PARENT_START[:2],                       # not published for 2021
        "leaves": CHILD_COUNT_LABELS,
        "subtotal": set(PARENT_SEX_LABELS),
    },
    "lone_parent_sex": {
        "topic": "families",
        "start": [LONE_PARENT_START[0], LONE_PARENT_START[2]],  # not published for 2016
        "leaves": PARENT_SEX_LABELS,
        "subtotal": set(CHILD_COUNT_LABELS),
    },
    "children_age": {
        "topic": "families",
        "start": [r"^Total children in census families in private households$"],
        "leaves": {
            **same("Under 6 years of age", "6 to 14 years", "15 to 17 years", "18 to 24 years", "25 years and over"),
            "Under six years of age": "Under 6 years of age",
        },
    },
    "education": {
        "topic": "education",
        "start": [
            r"^Total - Highest certificate, diploma or degree for the population aged 15 years and over in private households" + SAMPLE,
            r"^Total population aged 15 years and over by highest certificate, diploma or degree$",
        ],
        "leaves": {
            "No certificate, diploma or degree": "No certificate, diploma or degree",
            "High school diploma or equivalent": "High school",
            "Secondary (high) school diploma or equivalency certificate": "High school",
            "High (secondary) school diploma or equivalency certificate": "High school",
            "Apprenticeship or trades certificate or diploma": "Apprenticeship or trades",
            "College, CEGEP or other non-university certificate or diploma": "College or other non-university",
            "University certificate or diploma below bachelor level": "University below bachelor",
            "Bachelor's degree": "Bachelor's degree",
            "University certificate, diploma or degree above bachelor level": "Above bachelor",   # 2011
            "University certificate or diploma above bachelor level": "Above bachelor",
            "Degree in medicine, dentistry, veterinary medicine or optometry": "Above bachelor",
            "Master's degree": "Above bachelor",
            "Earned doctorate": "Above bachelor",
        },
        "subtotal": {
            "Postsecondary certificate, diploma or degree",
            "Postsecondary certificate or diploma below bachelor level",
            "University certificate, diploma or degree at bachelor level or above",
            "Bachelor's degree or higher",
            "Trades certificate or diploma other than Certificate of Apprenticeship or Certificate of Qualification",
            "Certificate of Apprenticeship or Certificate of Qualification",
            "Non-apprenticeship trades certificate or diploma",
            "Apprenticeship certificate",
        },
    },
    "ethnic_origin": {
        "topic": "ethnicity",
        "start": [
            r"^Total population in private households by ethnic origins$",
            r"^Total - Ethnic origin for the population in private households" + SAMPLE,
            r"^Total - Ethnic or cultural origin for the population in private households" + SAMPLE,
        ],
        # too many to list: every label is a leaf except rollups such as "European origins"
        "open": True,
        "leaves": {
            "French": "French, n.o.s.",
            "First Nations (North American Indian)": "First Nations (North American Indian), n.o.s.",
            "Inuit": "Inuit, n.o.s.",
            "Hispanic": "Hispanic, n.o.s.",
            "Akan": "Akan, n.o.s.",
            "East Indian": "Indian (India)",
            "Turk": "Turkish",
            "Kurd": "Kurdish",
            "Roma (Gypsy)": "Roma",
            "Ibo": "Igbo",
            "Maya": "Mayan",
            "Peulh": "Fulani",
            "Tigrian": "Tigrinya",
            "Vincentian/Grenadinian": "Vincentian",
        },
        "check": False,
    },
    "visible_minority": {
        "topic": "ethnicity",
        "start": [
            r"^Total population in private households by visible minority$",
            r"^Total - Visible minority for the population in private households" + SAMPLE,
        ],
        "leaves": same(
            "South Asian", "Chinese", "Black", "Filipino", "Latin American", "Arab", "Southeast Asian",
            "West Asian", "Korean", "Japanese", "Visible minority, n.i.e.", "Multiple visible minorities",
            "Not a visible minority",
        ),
        "subtotal": {"Total visible minority population"},
    },
    "labour_status": {
        "topic": "labour",
        "start": [
            r"^Total population aged 15 years and over by labour force status$",
            r"^Total - Population aged 15 years and over by Labour force status" + SAMPLE,
        ],
        "leaves": same("Employed", "Unemployed", "Not in the labour force"),
        "subtotal": {
            "In the labour force", "Participation rate", "Employment rate", "Unemployment rate",
            "Participation rate - Male", "Participation rate - Female",
        },
    },
    "occupation": {
        "topic": "labour",
        "start": [r"^All occupations$"],
        "leaves": same(
            "0 Management occupations",
            "1 Business, finance and administration occupations",
            "2 Natural and applied sciences and related occupations",
            "3 Health occupations",
            "4 Occupations in education, law and social, community and government services",
            "5 Occupations in art, culture, recreation and sport",
            "6 Sales and service occupations",
            "7 Trades, transport and equipment operators and related occupations",
            "8 Natural resources, agriculture and related production occupations",
            "9 Occupations in manufacturing and utilities",
        ),
    },
    "industry": {
        "topic": "labour",
        "start": [r"^All industry categories$", r"^All industries$"],
        "leaves": same(
            "11 Agriculture, forestry, fishing and hunting",
            "21 Mining, quarrying, and oil and gas extraction",
            "22 Utilities",
            "23 Construction",
            "31-33 Manufacturing",
            "41 Wholesale trade",
            "44-45 Retail trade",
            "48-49 Transportation and warehousing",
            "51 Information and cultural industries",
            "52 Finance and insurance",
            "53 Real estate and rental and leasing",
            "54 Professional, scientific and technical services",
            "55 Management of companies and enterprises",
            "56 Administrative and support, waste management and remediation services",
            "61 Educational services",
            "62 Health care and social assistance",
            "71 Arts, entertainment and recreation",
            "72 Accommodation and food services",
            "81 Other services (except public administration)",
            "91 Public administration",
        ),
    },
    "work_location": {
        "topic": "labour",
        "start": [
            r"^Total employed population aged 15 years and over by place of work status$",
            r"^Total - Place of work status for the employed labour force aged 15 years and over in private households" + SAMPLE,
        ],
        "leaves": same("Worked at home", "Worked outside Canada", "No fixed workplace address", "Worked at usual place"),
    },
    "household_income": {
        "topic": "income",
        "start": [
            r"^Household total income in 2010 of private households$",
            r"^Total - Household total income groups in \d{4} for private households" + SAMPLE,
        ],
        # 2011 brackets are the widest, later years are merged into them
        "leaves": {
            **same("Under $5,000", "$5,000 to $9,999", "$10,000 to $14,999", "$15,000 to $19,999",
                   "$20,000 to $29,999", "$30,000 to $39,999", "$40,000 to $49,999", "$50,000 to $59,999",
                   "$60,000 to $79,999", "$80,000 to $99,999", "$100,000 to $124,999", "$125,000 to $149,999",
                   "$150,000 and over"),
            "$20,000 to $24,999": "$20,000 to $29,999",
            "$25,000 to $29,999": "$20,000 to $29,999",
            "$30,000 to $34,999": "$30,000 to $39,999",
            "$35,000 to $39,999": "$30,000 to $39,999",
            "$40,000 to $44,999": "$40,000 to $49,999",
            "$45,000 to $49,999": "$40,000 to $49,999",
            "$60,000 to $69,999": "$60,000 to $79,999",
            "$70,000 to $79,999": "$60,000 to $79,999",
            "$80,000 to $89,999": "$80,000 to $99,999",
            "$90,000 to $99,999": "$80,000 to $99,999",
            "$150,000 to $199,999": "$150,000 and over",
            "$200,000 and over": "$150,000 and over",
        },
        "subtotal": {"$100,000 and over"},
    },
}

# sections the City did not publish in each sheet, anything else missing is an error
SURVEY_SECTIONS = {
    "dwelling_age", "education", "ethnic_origin", "visible_minority", "labour_status",
    "occupation", "industry", "work_location", "household_income",
}
NOT_PUBLISHED = {
    (44, 2011, "census"): SURVEY_SECTIONS | {"tenure", "condo"},
    (44, 2011, "nhs_2011"): set(SECTIONS) - SURVEY_SECTIONS - {"tenure"},
    (44, 2016, "census"): {"lone_parent_sex"},
    (25, 2011, "census"): SURVEY_SECTIONS,
    (25, 2016, "census"): {"lone_parent_sex"},
    (25, 2021, "census"): {"couple_child_count", "lone_parent_child_count"},
}

# rows that end a section but are not used themselves
STOP_ROWS = [
    r"^Males, total$",
    r"^(Total n|N)umber of persons in private households$",
    r"^Total number of persons in private households$",
    r"^Total - (Males|Females|Men\+|Woman\+) aged 15 years and over",
    r"^Total - Housing tenure including presence of mortgage",
    r"^Total labour force population aged 15 years and over by",
    r"^Household income in 2010 of private households$",
]

# standard label -> (topic, source wordings). The first match in the sheet is the all-persons figure.
STATISTICS = {
    "Median age": ("population", [r"^Median age$", r"^Median age of the total population$"]),
    "Average household size": ("households", [r"^Average household size$", r"^Average number of persons in private households$"]),
    "Median household income ($)": ("income", [r"^Median household total income \$$", r"^Median total income of households in \d{4} \(\$\)$"]),
    "Average household income ($)": ("income", [r"^Average household total income \$$", r"^Average total income of households in \d{4} \(\$\)$"]),
    "Average monthly rent cost ($)": ("income", [r"^Average monthly shelter costs for rented dwellings \(\$\)$"]),
    "Average monthly owner cost ($)": ("income", [r"^Average monthly shelter costs for owned dwellings \(\$\)$"]),
    "Tenants spending 30% or more on shelter (%)": ("income", [r"^% of tenant households spending 30% or more"]),
    "Owners spending 30% or more on shelter (%)": ("income", [r"^% of owner households spending 30% or more"]),
    "Low income, LIM-AT (%)": ("income", [r"^Prevalence of low income"]),
    "Employment income (%)": ("income", [r"^Employment income %$"]),
    "Government transfers (%)": ("income", [r"^Government transfers? ?(payments )?%$"]),
}


def matches(patterns, label):
    return any(re.search(p, label) for p in patterns)


def load_sheet(path, sheet, ward_model):
    """Return the sheet with clean labels and one column per area (Toronto, 1, 2 ...)."""
    df = pd.read_excel(path, sheet_name=sheet, header=None)
    headers = df[df.eq("Toronto").any(axis=1) | df.apply(lambda s: s.astype(str).str.strip().eq("Ward 1")).any(axis=1)]

    # the header repeats above each block, ward columns must stay in the same place
    names = headers.apply(lambda row: row.astype(str).str.strip(), axis=1)
    ward_cols = {}
    for col in names.columns[1:]:
        found = {v for v in names[col] if re.fullmatch(r"Ward \d+", v)}
        if len(found) > 1:
            raise ValueError(f"{path.name} / {sheet}: column {col} changes ward {found}")
        if found:
            ward_cols[col] = int(found.pop().split()[1])
    if sorted(ward_cols.values()) != list(range(1, ward_model + 1)):
        raise ValueError(f"{path.name} / {sheet}: expected {ward_model} wards, got {sorted(ward_cols.values())}")

    label = df[0].where(df[0].isna(), df[0].astype(str).str.replace("\u2019", "'").str.strip())
    data = df[[1, *ward_cols]].rename(columns={1: "Toronto", **ward_cols}).apply(pd.to_numeric, errors="coerce")
    data.insert(0, "label", label)
    return data


def extract_section(sheet, name, spec, all_starts):
    """Return rows of one section with standard_label and level, or None if the sheet does not have it."""
    starts = [i for i, l in sheet["label"].items() if isinstance(l, str) and matches(spec["start"], l)]
    if not starts:
        return None
    if len(starts) > 1:
        raise ValueError(f"{name}: section header found {len(starts)} times")

    rows = [(starts[0], "Total", "total")]
    for i in range(starts[0] + 1, len(sheet)):
        label = sheet.at[i, "label"]
        # a blank row, another section or a stop row ends the section
        if not isinstance(label, str) or matches(all_starts, label) or matches(STOP_ROWS, label):
            break
        if label in spec.get("subtotal", ()):
            rows.append((i, label, "subtotal"))
        elif label in spec["leaves"]:
            rows.append((i, spec["leaves"][label], "leaf"))
        elif spec.get("open"):
            is_rollup = "origins" in label and "n.i.e." not in label
            rows.append((i, label, "subtotal" if is_rollup else "leaf"))
        else:
            raise ValueError(f"{name}: label not mapped: {label!r}")

    out = sheet.loc[[r[0] for r in rows]].copy()
    out["standard_label"] = [r[1] for r in rows]
    out["level"] = [r[2] for r in rows]
    return out.assign(topic=spec["topic"], section=name)


def extract_statistics(sheet):
    found = []
    for standard, (topic, patterns) in STATISTICS.items():
        rows = [i for i, l in sheet["label"].items() if isinstance(l, str) and matches(patterns, l)]
        if rows:
            found.append(sheet.loc[[rows[0]]].assign(standard_label=standard, level="statistic", topic=topic, section="statistics"))
    return pd.concat(found) if found else None


def fix_swapped_labels(df):
    """The 2021 workbook has Arab and Latin American swapped. Swap back only if 2016 confirms it."""
    vm = df[(df["ward_model"] == 25) & (df["section"] == "visible_minority")]
    wide = vm.pivot(index="ward_num", columns=["year", "label"], values="value")
    to_arab = wide[(2021, "Arab")].corr(wide[(2016, "Arab")])
    to_latin = wide[(2021, "Arab")].corr(wide[(2016, "Latin American")])
    print(f"2021 Arab vs 2016 Arab {to_arab:.2f}, vs 2016 Latin American {to_latin:.2f}")
    df["note"] = ""
    if to_latin > to_arab:
        rows = df["section"].eq("visible_minority") & df["year"].eq(2021)
        df.loc[rows, "standard_label"] = df.loc[rows, "standard_label"].replace(
            {"Arab": "Latin American", "Latin American": "Arab"}
        )
        changed = rows & df["label"].isin(["Arab", "Latin American"])
        df.loc[changed, "note"] = "2021 Arab and Latin American swapped back, City file has them reversed"
        print(f"  swapped back in standard_label, {changed.sum()} rows noted, label keeps the source wording")
    return df


def check_totals(df):
    """Leaves must add up to the published total. Small gaps come from rounding to the nearest 5."""
    checked = [n for n, s in SECTIONS.items() if s.get("check", True)]
    part = df[df["section"].isin(checked)]
    keys = ["ward_model", "year", "source", "section", "ward_num"]
    leaves = part[part["level"] == "leaf"].groupby(keys)["value"].sum()
    totals = part[part["level"] == "total"].set_index(keys)["value"]
    both = pd.concat([leaves.rename("leaves"), totals.rename("total")], axis=1).dropna()
    both["gap"] = (both["leaves"] - both["total"]).abs()
    bad = both[(both["gap"] > 60) & (both["gap"] > 0.01 * both["total"])]
    if len(bad):
        raise ValueError(f"Leaves do not add up to the total:\n{bad.head(20)}")
    print(f"Totals check: {len(both):,} ward sections ok, largest gap {both['gap'].max():.0f}")


def main():
    all_starts = [p for spec in SECTIONS.values() for p in spec["start"]]
    frames = []
    for ward_model, year, source, path, sheet_name in SHEETS:
        sheet = load_sheet(path, sheet_name, ward_model)
        parts = [extract_section(sheet, name, spec, all_starts) for name, spec in SECTIONS.items()]
        parts = pd.concat([p for p in [*parts, extract_statistics(sheet)] if p is not None])

        missing = set(SECTIONS) - set(parts["section"]) - NOT_PUBLISHED[(ward_model, year, source)]
        if missing:
            raise ValueError(f"{ward_model}-ward {year} {source}: sections not found {sorted(missing)}")

        # wards must add up to the City column
        counts = parts[parts["level"] != "statistic"]
        gap = (counts[list(range(1, ward_model + 1))].sum(axis=1) - counts["Toronto"]).abs()
        limit = (0.005 * counts["Toronto"]).clip(lower=150)
        # the 2011 survey sets small ethnic groups to 0 in some wards for privacy, up to 250 people per group
        if source == "nhs_2011":
            limit = limit.mask(counts["section"].eq("ethnic_origin"), limit.clip(lower=300))
        # rate rows are listed as subtotals inside labour_status
        is_rate = counts["label"].str.contains(r"\brate\b", case=False)
        if (gap > limit)[~is_rate].any():
            raise ValueError(f"{sheet_name}: wards do not add up to Toronto\n{counts[(gap > limit) & ~is_rate][['section', 'label', 'Toronto']]}")

        parts["row_order"] = range(len(parts))
        long = parts.drop(columns="Toronto").melt(
            id_vars=["label", "standard_label", "level", "topic", "section", "row_order"],
            var_name="ward_num", value_name="value"
        )
        long = long.assign(ward_model=ward_model, year=year, source=source)
        long.loc[long["label"].str.contains(r"\brate\b", case=False), "level"] = "statistic"
        frames.append(long)
        print(f"{ward_model}-ward {year} {source}: {parts['section'].nunique()} sections, {len(parts)} labels")

    df = pd.concat(frames, ignore_index=True)
    df = fix_swapped_labels(df)

    # 2021 counts multigenerational households on their own, so this group is narrower than before
    narrower = df["year"].eq(2021) & df["section"].eq("household_type") & df["standard_label"].eq("Multiple-family")
    df.loc[narrower, "standard_label"] = "Multiple-family, excluding multigenerational"
    check_totals(df)

    names_44 = pd.read_csv(CROSSWALK).drop_duplicates("ward_44_num").set_index("ward_44_num")["ward_44_name"]
    df["ward_name"] = df["ward_num"].map(WARD_25_NAMES).where(df["ward_model"] == 25, df["ward_num"].map(names_44))

    empty = df["value"].isna()
    if empty.any():
        raise ValueError(f"Empty values:\n{df[empty].groupby(['ward_model', 'year', 'section', 'label']).size()}")

    df = df.sort_values(["ward_model", "year", "source", "ward_num", "row_order"], ascending=[False, True, True, True, True])
    cols = ["ward_model", "ward_num", "ward_name", "year", "source", "topic", "section", "label", "standard_label", "level", "value", "note"]
    df[cols].to_csv(OUTPUT_FILE, index=False)
    print(f"{len(df):,} rows -> {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
