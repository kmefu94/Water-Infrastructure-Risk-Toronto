"""
Water risk and demographics by ward. Run from the project root:
    .venv/Scripts/python.exe -m streamlit run dashboard/app.py

Reads data/transformed_data/dashboard/, built by pipeline/build_dashboard_data.py,
analyze_demographics.py, train_break_model.py and robustness_checks.py, in that order.
"""
import json
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pathlib import Path
from plotly.subplots import make_subplots

DATA = Path(__file__).resolve().parents[1] / "data/transformed_data/dashboard"

BLUE, ORANGE, AQUA, GREY = "#257de0", "#f47230", "#00b894", "#d9d9d9"
INK, INK_SOFT, GRID = "#191919", "#666666", "#ececec"
BLUES = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
ORANGES = ["#fde3d3", "#fac3a3", "#f79c6b", "#f47230", "#cf5716", "#a3410d", "#752c06"]
DIVERGING = [[0, "#257de0"], [0.5, "#efefef"], [1, "#ec4647"]]

RISKS = {
    "flood_per_1k": ("Street flooding reports per 1,000 residents a year", "{:.2f}"),
    "basement_per_1k": ("Basement flooding reports per 1,000 residents a year", "{:.2f}"),
    "storm_per_1k": ("Storm basement reports per 1,000 residents, 2013-16", "{:.2f}"),
    "breaks_per_km": ("Water main breaks per km of pipe a year", "{:.3f}"),
}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
LOW_IS_NOTABLE = ("median_household_income", "pct_university_plus", "pct_vm_not_visible_minority", "elevation_m")
FEATURE_NAMES = {
    "Pipes and density": "Pipes, crowding", "Demographics": "Residents", "Terrain": "Land",
    "Pipes, density, demographics": "Pipes, crowding, residents", "Same + terrain": "...plus land",
    "Same + terrain + overall 311 use": "...plus land and 311 use",
}
CONTROL_NAMES = {
    "none": "No allowance made",
    "pipes_density": "Allowing for pipes and crowding",
    "pipes_density_311use": "Allowing for pipes, crowding and overall 311 use",
}


@st.cache_data
def load(built):        # built: file times, so rebuilt tables are read again
    names = ["ward_risk", "demographic_links", "area_test", "ward_month", "break_backtest", "break_scores", "break_scenarios", "flood_by_rain", "income_terrain", "ward_census",
             "check_links", "check_rates", "check_rain", "check_forecast", "check_intervals", "check_wards", "check_counts"]
    tables = {n: pd.read_csv(DATA / f"{n}.csv") for n in names}
    for t in tables.values():
        if "ward_name" in t:        # two wards share each name, the number tells them apart
            t["ward_name"] = t["ward_name"] + " (" + t["ward_num"].astype(str) + ")"
    return tables, json.loads((DATA / "wards_44.geojson").read_text(encoding="utf-8"))


def fmt(measure, value):
    if measure in RISKS:
        return RISKS[measure][1].format(value)
    if measure == "elevation_m":
        return f"{value:.0f} m"
    return f"${value:,.0f}" if measure == "median_household_income" else f"{value:.1%}"


def ticks(measure):
    return {"median_household_income": "$,.0f", "elevation_m": ".0f"}.get(measure, ".0%")


def style(fig, height, **layout):
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=36, b=8), plot_bgcolor="white", paper_bgcolor="white",
                      font=dict(color=INK, size=13), hoverlabel=dict(bgcolor="white", font_color=INK),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0), **layout)
    fig.update_xaxes(gridcolor=GRID, zeroline=False, automargin=True)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True)
    return fig


def draw(fig, key):
    st.plotly_chart(fig, key=key, theme=None, config={"displayModeBar": False})


def ward_map(df, values, hover, colors, height=330, title="", picked=None, mid=None, tickformat=None):
    limit = {} if mid is None else dict(zmid=mid)
    fig = go.Figure(go.Choropleth(
        geojson=SHAPES, featureidkey="properties.ward_num", locations=df["ward_num"], z=values, text=hover,
        hovertemplate="%{text}<extra></extra>", colorscale=colors, marker=dict(line=dict(color="white", width=1)),
        colorbar=dict(orientation="h", y=-0.02, yanchor="top", thickness=10, len=0.8, tickformat=tickformat, nticks=5), **limit))
    return finish_map(fig, title, height, picked)


def finish_map(fig, title, height, picked):
    if picked is not None:
        fig.add_trace(go.Choropleth(
            geojson=SHAPES, featureidkey="properties.ward_num", locations=[picked], z=[0], showscale=False, hoverinfo="skip",
            colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]], marker=dict(line=dict(color=INK, width=3)), showlegend=False))
    fig.update_geos(visible=False, projection_type="mercator", bgcolor="white", lonaxis_range=[-79.66, -79.10], lataxis_range=[43.57, 43.87])
    style(fig, height, title=dict(text=title, font=dict(size=14), x=0), dragmode=False)
    fig.update_layout(margin=dict(l=0, r=0, t=36, b=36))
    return fig


def overlap_map(df, risk, measure, measure_name, high_is_risk, picked):
    """Top third of wards on each measure, and where the two meet."""
    a = df[risk].rank(pct=True) > 2 / 3
    b = df[measure].rank(pct=True) > 2 / 3 if high_is_risk else df[measure].rank(pct=True) <= 1 / 3
    side = "high" if high_is_risk else "low"
    groups = [("Neither", ~a & ~b, GREY), ("High on water problem only", a & ~b, BLUE),
              (f"{side.capitalize()} on the comparison only", ~a & b, AQUA), ("Both", a & b, ORANGE)]
    fig = go.Figure()
    for name, mask, color in groups:
        d = df[mask]
        fig.add_trace(go.Choropleth(
            geojson=SHAPES, featureidkey="properties.ward_num", locations=d["ward_num"], z=[0] * len(d), showscale=False,
            colorscale=[[0, color], [1, color]], marker=dict(line=dict(color="white", width=1)), name=f"{name} ({len(d)})",
            showlegend=False, text=d["ward_name"] + f"<br>{name}", hovertemplate="%{text}<extra></extra>"))
    finish_map(fig, "Where the two overlap", 330, picked)
    return fig, [(n, c, int(m.sum())) for n, m, c in groups], df[a & b]


def key_row(items):
    """Legend drawn as text, so names never depend on color alone."""
    chips = "".join(f"<span style='margin-right:14px;white-space:nowrap'><span style='display:inline-block;width:11px;height:11px;"
                    f"border-radius:2px;background:{c};margin-right:5px'></span>{n} ({k})</span>" for n, c, k in items)
    st.markdown(f"<div style='font-size:13px;color:{INK_SOFT}'>{chips}</div>", unsafe_allow_html=True)


st.set_page_config(page_title="Toronto water infrastructure risk", layout="wide")
needed = ["ward_risk.csv", "income_terrain.csv", "flood_by_rain.csv", "break_scenarios.csv", "ward_month.csv", "check_links.csv", "check_wards.csv", "check_counts.csv"]
if not all((DATA / n).exists() for n in needed):
    st.error("Data tables are missing. Run build_dashboard_data.py, analyze_demographics.py, train_break_model.py and robustness_checks.py in pipeline/ first.")
    st.stop()
T, SHAPES = load(tuple(f.stat().st_mtime for f in sorted(DATA.iterdir())))
wards, links, monthly = T["ward_risk"], T["demographic_links"], T["ward_month"]
LABELS = links.drop_duplicates("measure").set_index("measure")["label"].to_dict()
LABELS.update({"pct_low_income_lim_at": "People with low incomes", "median_household_income": "Typical household income", "unemployment_rate": "People out of work",
               "pct_university_plus": "People with a university degree", "pct_apartment": "People living in apartments", "elevation_m": "Average height of the land",
               "pct_low_lying": "Streets lower than the land around them"})
links["label"] = links["measure"].map(LABELS)


def link(outcome, measure, controls):
    return links[(links["outcome"] == outcome) & (links["measure"] == measure) & (links["controls"] == controls)].iloc[0]


st.title("Do flooding complaints show where Toronto really floods?")
st.markdown("When a street floods in Toronto, people can report it to the city. We compared those reports with income, height of the land, rain and broken water pipes, "
            "to see what they can and cannot tell us.")
st.warning("**This is history, not today.** The data covers 2010 to 2016. It counts the times people *reported* flooding. Nobody measured the floods themselves.")
simple, details = st.tabs(["Summary", "Explore the data (more technical)"])

with simple:
    poor, rich, ground = "pct_low_income_lim_at", "high_earner", "elevation_m"
    street, basement, houses, calls = "flood_per_1k", "basement_per_1k", "basement_per_1k_houses", "all_311_per_1k"
    checks, rates, rain, tests, months, odd = (T[f"check_{n}"] for n in ["links", "rates", "rain", "forecast", "intervals", "wards"])
    score = checks.set_index(["outcome", "measure", "held_equal"])
    thirds = rates.set_index("income_third")
    few, many = thirds.loc["Fewest low incomes"], thirds.loc["Most low incomes"]
    less = lambda col: 1 - many[col] / few[col]
    per_day = rain[rain["request_group"] == "Street flooding"].set_index(["days_used", "rain_two_days"])["per_day"]
    times = {v: per_day[(v, "25 to 50 mm")] / per_day[(v, "No rain")] for v in ["All days", "Without 2013"]}

    st.header("The main finding")
    st.markdown("### No. Complaints show who reports flooding, not everywhere it happens.")
    st.markdown("Poorer areas report less street flooding. But they also report less of everything else, such as missed garbage pickup. "
                "So fewer flooding reports may mean **fewer people reporting**, not **fewer floods**.")
    a, b, c = st.columns(3)
    a.metric("Poorer areas: street flooding reports", f"{less('street_per_1k_people'):.0%} fewer")
    a.caption("Compared with wealthier areas, for the same number of residents.")
    b.metric("Poorer areas: all other reports", f"{less('non_water_per_1k_people'):.0%} fewer")
    b.caption("Reports about anything except water, compared the same way. The gap is almost as big.")
    c.metric("After heavy rain: street flooding reports", f"{times['All days']:.0f} times as many")
    c.caption("Across the whole city, compared with a dry day. Heavy rain here means 25 to 50 mm over two days.")

    st.markdown("""
**The other findings**
- **Rain clearly matters.** Heavy rain brings many more flooding reports. Light rain barely changes them.
- **High ground is not clearly safer.** We found no reliable link between an area's average height and its street flooding reports.
- **Broken water pipes are hard to predict.** Breaks rise in cold months, but nobody knows the weather months ahead.
- **The lesson for the city:** do not decide which areas need help by counting complaints alone.
""")

    with st.expander("**New to this? Six terms used on this page**", expanded=True):
        st.markdown("""
| Term | What it means |
|---|---|
| **311** | The phone number and website people use to tell the city about a problem, such as a flooded road or missed garbage |
| **Street flooding report** | Someone told 311 about water on a road or sidewalk, or a blocked street drain |
| **Basement flooding report** | Someone reported water or sewage in a basement. This includes blocked drains, not only storms |
| **Ward** | One of the 44 areas the city was divided into. Each had about 60,000 people |
| **Water main** | A large pipe under the street that carries drinking water. When one cracks, it is called a break |
| **Poorer and wealthier areas** | We sorted the wards by how many people live on low incomes, then split them into three groups. "Poorer" is the third with the most, "wealthier" is the third with the fewest |
""")

    st.header("Why we did this")
    st.markdown("""
We wanted to find which parts of Toronto are most likely to flood, and whether income or other social factors help predict it.

There was a problem: **we could not find accurate records of where it flooded.** The best public data we found was 311 reports and the city's records of its water pipes.
So we used reports as a stand-in for floods, and then had to ask how far reports can be trusted. That question became the main finding.

**What we can and cannot say about income:** we found no clear evidence that income affects *where it floods*. This data cannot prove it or rule it out.
""")

    # ---------------------------------------------------------------- 1
    st.header("1. What do we actually know?")
    st.markdown("A report is not the same as a flood. Some floods are never reported. Some are reported several times.")
    st.markdown(f"""
| | What it tells us | How many, 2010 to 2016 |
|---|---|---|
| **A report** | Someone told the city about street flooding | {wards['flood_requests'].sum():,.0f} |
| **A confirmed break** | The city recorded a broken water main | {wards['breaks'].sum():,.0f} |
| **A real flood** | Water was there, whether or not anyone reported it | **Unknown. We have no record of this** |
""")
    st.write("")
    st.markdown("**Four maps of the same city.** Each shape is one ward. Darker means more, or higher ground. Point at a ward, or tap it, to see its name and number.")
    areas = wards.merge(T["ward_census"].groupby("ward_num", as_index=False)["pct_income_150k_plus"].mean().rename(columns={"pct_income_150k_plus": rich}), on="ward_num")
    for col, (key, title, colors, words, tick) in zip([*st.columns(2), *st.columns(2)], [
            (poor, "Where more people have low incomes", ORANGES, "{:.0%} of people have low incomes", ".0%"),
            (rich, "Where more homes earn $150,000 or more", ORANGES, "{:.0%} of homes earn $150,000 or more", ".0%"),
            (ground, "Where the land is higher (metres above sea level)", BLUES, "{:.0f} metres above sea level", ".0f"),
            (street, "Where street flooding is reported more", BLUES, "{:.1f} reports a year for every 1,000 residents", ".1f")]):
        with col:
            draw(ward_map(areas, areas[key], areas["ward_name"] + "<br>" + areas[key].map(words.format), colors,
                          title=title, tickformat=tick), f"simple_{key}")
    st.markdown("**What to notice:** compare the first map with the last. Areas with more low incomes often have fewer flooding reports. Section 2 asks why.")

    # ---------------------------------------------------------------- 2
    st.header("2. Do poorer areas flood less, or just report less?")
    st.markdown("Picture two streets with the same flood. On one, people call the city about every problem. On the other, they rarely call. "
                "The first street looks worse on paper, even though both flooded.")
    st.markdown("To check for this, we counted flooding reports in two ways:")
    fig = make_subplots(rows=1, cols=2, horizontal_spacing=0.08, subplot_titles=["For every 1,000 residents, per year", "For every 1,000 other reports"])
    names = ["Wealthier", "Middle", "Poorer"]
    for i, (col, words) in enumerate([("street_per_1k_people", "{:.1f}"), ("street_per_1k_non_water", "{:.1f}")], 1):
        fig.add_trace(go.Bar(x=names, y=rates[col], marker=dict(color=BLUE, cornerradius=4), width=0.55, showlegend=False,
                             text=rates[col].map(words.format), textposition="outside", cliponaxis=False,
                             hovertemplate="%{x} areas: %{text} street flooding reports<extra></extra>"), row=1, col=i)
        fig.update_yaxes(range=[0, rates[col].max() * 1.2], showticklabels=False, showgrid=False, row=1, col=i)
    style(fig, 290)
    fig.update_xaxes(showgrid=False)
    fig.update_annotations(font_size=14)
    draw(fig, "simple_rates")
    st.caption("Number of street flooding reports. \"Other reports\" means everything people told 311 about, except water problems.")
    st.markdown(f"""
- **Left:** counted by residents, poorer areas report {less('street_per_1k_people'):.0%} less flooding. They look safer.
- **Right:** counted against how much each area reports other problems, the gap shrinks to {less('street_per_1k_non_water'):.0%}. They look about the same.
""")
    st.info("**Fewer reports does not mean fewer floods.** Poorer areas may flood just as often and report it less. The data fits that idea, but does not prove it.")
    st.markdown("""
**Why we are not certain**
- People may contact the city more *because* their area has more problems.
- There are only 44 wards, so our estimates are rough.
- One check does not fit the idea. The city confirms water main breaks itself, so we could compare reports with real breaks. Poorer areas reported about as many per break as other areas did.
""")

    with st.expander("See the test behind this (optional)"):
        st.markdown("Other things could explain the link, such as older pipes or how closely people live together. So we compared wards again while allowing for those differences. "
                    "**If a dot moves towards 0, the link is getting weaker.**")
        s = checks[(checks["outcome"] == street) & (checks["measure"] == poor)].iloc[::-1]
        plain = {"Nothing": "No allowance made", "Pipes and density": "Allowing for pipes and crowding",
                 "Pipes, density, all 311 requests": "...and all 311 reports", "Pipes, density, non-water 311 requests": "...and 311 reports, except water",
                 "Pipes, density, garbage requests only": "...and garbage reports only"}
        fig = go.Figure(go.Scatter(
            x=s["r"], y=s["held_equal"].map(plain), mode="markers+text", text=s["r"].map("{:+.2f}".format), textposition="top center",
            marker=dict(size=11, color=BLUE), customdata=s[["r_low", "r_high"]],
            error_x=dict(type="data", symmetric=False, array=s["r_high"] - s["r"], arrayminus=s["r"] - s["r_low"], color=INK_SOFT, thickness=1.5),
            hovertemplate="%{y}<br>%{x:+.2f}, likely between %{customdata[0]:+.2f} and %{customdata[1]:+.2f}<extra></extra>"))
        style(fig, 340)
        fig.add_vline(x=0, line=dict(color=INK_SOFT, width=1))
        fig.update_xaxes(title="Link between low income and street flooding reports (0 = no link)", range=[-1, 0.6])
        draw(fig, "simple_controls")
        st.caption("A score of -1 would mean that the more low incomes a ward has, the fewer reports it makes, every time. Lines show the range the true answer likely falls in. "
                   "If a line crosses 0, there may be no link at all. "
                   f"The water main check scored {score.loc[('reports_per_break', poor, 'Nothing'), 'r']:+.2f}, close to no link.")

    # ---------------------------------------------------------------- 3
    st.header("3. Do rain and high ground make a difference?")
    st.subheader("Rain: yes, clearly")
    st.markdown("The more it rains, the more flooding is reported. Light rain changes little. Once 5 to 10 mm falls over two days, reports are about double those of a dry day.")
    left, right = st.columns(2)
    with left:
        st.markdown("**How many street flooding reports come in each day?**")
        view = st.radio("Which days to count", ["All days", "May to October", "November to April", "Without 2013"], horizontal=True,
                        help="Start with All days. It includes every year, 2013 too. The other choices check whether the pattern still holds.")
        s = rain[(rain["days_used"] == view) & (rain["request_group"] == "Street flooding")]
        fig = go.Figure(go.Bar(
            x=s["rain_two_days"], y=s["per_day"], marker=dict(color=BLUE, cornerradius=4), width=0.6, customdata=s[["low", "high", "days"]],
            error_y=dict(type="data", symmetric=False, array=s["high"] - s["per_day"], arrayminus=s["per_day"] - s["low"], color=INK_SOFT, thickness=1.5),
            hovertemplate="%{x}: %{y:.0f} reports a day<br>Likely between %{customdata[0]:.0f} and %{customdata[1]:.0f}<br>Based on %{customdata[2]:.0f} days<extra></extra>"))
        style(fig, 340)
        fig.update_xaxes(title="Rain or melted snow over two days", showgrid=False)
        fig.update_yaxes(title="Reports a day, whole city", rangemode="tozero")
        draw(fig, "simple_rain")
        st.caption(f"Taller bars mean more reports. The thin line on each bar shows how far off the number could be. The last bar is rough, because it rests on only {s['days'].iloc[-1]:.0f} "
                   f"day{'' if s['days'].iloc[-1] == 1 else 's'}.")
    with right:
        st.markdown("**Is it the rain, or do people just report more of everything?**")
        fig = go.Figure()
        for name, color in [("Street flooding", BLUE), ("Blocked sewer line", ORANGE), ("Garbage and recycling", INK_SOFT)]:
            s = rain[(rain["days_used"] == "All days") & (rain["request_group"] == name)].iloc[:5]
            fig.add_trace(go.Scatter(x=s["rain_two_days"], y=s["per_day"] / s["per_day"].iloc[0], name=name, mode="lines+markers",
                                     line=dict(color=color, width=2), marker=dict(size=8), hovertemplate="%{y:.1f} times a dry day"))
        style(fig, 400, hovermode="x unified")
        fig.update_xaxes(title="Rain or melted snow over two days", showgrid=False)
        fig.update_yaxes(title="Times as many as a dry day", rangemode="tozero")
        draw(fig, "simple_rain_types")
        st.caption("It is the rain. A value of 1 means the same as a dry day, and 6 means six times as many. Flooding reports climb, while garbage reports stay flat. Days with over 50 mm are left out here, because there were only 9.")

    st.markdown(f"""
**Did one big storm cause this pattern? No.** An extreme storm hit Toronto in July 2013. All our results include that year.
To be sure it was not skewing them, we also did the sums without 2013. Heavy rain (25 to 50 mm) still brought about {times['Without 2013']:.0f} times the reports of a dry day, the same as before.
You can see this by choosing "Without 2013" above the chart.

**The exception is basements flooded by storms.** About 90% of those reports are from 2013, so they mostly describe that one year.
""")

    st.subheader("High ground: not clearly")
    st.markdown("You might expect low areas to flood more. We found no reliable link between a ward's average height and its street flooding reports. "
                "**That does not mean height is unimportant.** Water collects in small dips, and an average for a whole ward hides them.")
    st.markdown("**One clue worth following up:** lower wards reported more *basement* flooding for each house. But older neighbourhoods also tend to sit lower, "
                "and their older pipes may be part of the reason. The link could also be chance.")

    st.subheader("All the links we checked, side by side")
    st.markdown("A link means two things tend to change together from ward to ward. It does **not** mean that one causes the other.")
    pairs = [("Low incomes", "Street flooding reports", street, poor), ("High incomes", "Street flooding reports", street, rich),
             ("Low incomes", "Basement flooding reports, for each resident", basement, poor), ("Low incomes", "Basement flooding reports, for each house", houses, poor),
             ("Higher ground", "Street flooding reports", street, ground), ("Higher ground", "Basement flooding reports, for each resident", basement, ground),
             ("Higher ground", "Basement flooding reports, for each house", houses, ground), ("Low incomes", "Higher ground", ground, poor), ("High incomes", "Higher ground", ground, rich),
             ("Low incomes", "Confirmed water main breaks", "breaks_per_km", poor)]
    rows = []
    for first, second, outcome, measure_name in pairs:
        r = score.loc[(outcome, measure_name, "Nothing")]
        size = abs(r["r"])
        strength = "Little or none" if size < 0.2 else "Weak" if size < 0.4 else "Medium" if size < 0.6 else "Strong"
        rows.append((first, second, "No real pattern" if size < 0.2 else "More" if r["r"] > 0 else "Fewer" if outcome != ground else "Less", strength,
                     "Unlikely" if r["p_adjusted"] < 0.05 else "Possible", f"{r['r']:+.2f}", f"{r['r_low']:+.2f} to {r['r_high']:+.2f}"))
    st.dataframe(pd.DataFrame(rows, columns=["Wards with more...", "...tend to have", "How much", "Strength of link", "Could it be chance?", "Score", "Likely range of score"]),
                 hide_index=True, height=388)
    st.caption("Read across. The first row says: wards with more low incomes tend to have fewer street flooding reports, the link is strong, and it is unlikely to be chance. "
               "Scores run from -1 to +1, and 0 means no link. Strength words are our own simple labels: under 0.2 little or none, under 0.4 weak, under 0.6 medium, otherwise strong. "
               "We also count by house because people in apartments rarely have a basement to report.")

    # ---------------------------------------------------------------- 4
    st.header("4. Can we predict when water mains will break?")
    f = tests.set_index("method")
    known, usual, rule = f.loc["Full model, real weather"], f.loc["Full model, average weather"], f.loc["Simple past-average rule"]
    a_month = wards["breaks"].sum() / (len(wards) * 7 * 12)
    st.markdown(f"""
**Not well enough to plan months ahead.** Water mains break more in cold weather, and nobody knows next winter's weather yet.

We built a computer model that learns from past breaks, pipe age, pipe material and weather. Then we tested it on years it had not seen.
We compared it with a simple guess: *this ward will have about as many breaks as it usually does.*

A ward has about {a_month:.0f} breaks in an average month. This is how far off each method was:

| Method | Average error, for each ward and month |
|---|---|
| Simple guess from past years | {rule['mean_error']:.2f} breaks |
| Our model, told the real weather | {known['mean_error']:.2f} breaks, slightly better |
| Our model, given only typical weather | {usual['mean_error']:.2f} breaks, no better |

The last row is the fair test, because a real forecast cannot know the weather in advance.
""")
    st.write("")
    st.markdown("**What happened, and what the model expected when it did not know the weather**")
    dates = pd.to_datetime(months[["year", "month"]].assign(day=1))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=dates, y=months["high"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=dates, y=months["low"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(244,114,48,0.2)",
                             name="Range the model expected", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=dates, y=months["predicted"], name="Model's prediction", mode="lines", line=dict(color=ORANGE, width=2), hovertemplate="%{y:.0f}"))
    fig.add_trace(go.Scatter(x=dates, y=months["actual"], name="What happened", mode="lines", line=dict(color=BLUE, width=2), hovertemplate="%{y:.0f}"))
    style(fig, 360, hovermode="x unified")
    fig.update_xaxes(hoverformat="%b %Y")
    fig.update_yaxes(title="Breaks a month, whole city", rangemode="tozero")
    draw(fig, "simple_range")
    inside = months["actual"].between(months["low"], months["high"]).mean()
    st.caption(f"Each peak is a winter. Where the blue line leaves the shaded band, the model was caught out, mostly in very cold or very mild winters. "
               f"The band was meant to hold 80% of months. It held {inside:.0%}.")

    with st.expander("See what helped the model and what did not (optional)"):
        st.markdown("We ran the model several times with different information. **Dots to the right of the line beat the simple guess. Dots to the left did worse.**")
        s = tests[tests["method"] != "Simple past-average rule"].iloc[::-1]
        names = {"Full model, real weather": "Everything, real weather", "Full model, average weather": "Everything, typical weather",
                 "Without today's pipe records": "No pipe information", "Without weather": "No weather", "Past breaks and month only": "Past breaks and month only"}
        fig = go.Figure(go.Scatter(
            x=s["gain"], y=s["method"].map(names), mode="markers", marker=dict(size=11, color=BLUE), customdata=s[["mean_error", "gain_low", "gain_high"]],
            error_x=dict(type="data", symmetric=False, array=s["gain_high"] - s["gain"], arrayminus=s["gain"] - s["gain_low"], color=INK_SOFT, thickness=1.5),
            hovertemplate="%{y}<br>%{x:+.2f} breaks (%{customdata[1]:+.2f} to %{customdata[2]:+.2f})<br>Average error %{customdata[0]:.2f}<extra></extra>"))
        style(fig, 340)
        fig.add_vline(x=0, line=dict(color=INK_SOFT, width=1))
        fig.update_xaxes(title="Worse than the guess  ←  breaks  →  Better than the guess")
        draw(fig, "simple_forecast")
        st.caption("Lines show the likely range. If a line crosses the middle, the model may be no better than the guess. "
                   "Pipe information is from today, not from 2010 to 2016, so we also tried leaving it out. That changed little.")

    # ----------------------------------------------------------------
    st.header("What this could mean for the city")
    st.markdown("""
| If the city is deciding... | This data suggests | Be careful |
|---|---|---|
| **Where to send drain crews** | Look at flooding reports *and* how much each area reports in general | Going by complaints alone could miss poorer areas |
| **When to have more staff ready** | Expect more reports when over 10 mm of rain is forecast | We used rain that had already fallen, not forecasts |
| **Which areas' pipes to fix first** | An area's past breaks are as good a guide as our model | We cannot say which single pipe will break |
| **How many repair crews for winter** | Cold winters bring far more breaks, so keep extra crews available | We cannot give an exact number months ahead |
| **What to measure next** | Visit some streets after rain and record real flooding, reported or not | Collecting more complaints will not settle the question |
""")

    # ----------------------------------------------------------------
    st.header("What this page cannot tell you")
    st.markdown("""
- **Where it floods today.** The data stops in 2016. Pipes, drains, residents and weather may have changed.
- **Whether your street or home will flood.** Every number covers a whole ward of about 60,000 people.
- **What causes flooding.** Two things can rise together without one causing the other.
- **Small differences.** With only 44 wards to compare, we could miss weak links.
""")
    with st.expander("See which years each kind of data covers"):
        st.markdown("""
| Data | Years | Keep in mind |
|---|---|---|
| **311 reports** | 2010 to 2016 | Shows who contacted the city, not every flood |
| **Water main breaks** | 2010 to 2016, plus earlier years for past averages | The city's file stops in 2016. We found nothing newer |
| **Test of the break model** | 2013 to 2016 | Only four years, so other years could differ |
| **Income and residents** | Average of the 2011 and 2016 census | Areas may have changed since |
| **Height of the land** | 2023 survey | One average for each ward hides its low streets |
| **Pipes** | As they are today | A replaced pipe shows its new age, not its old one |
""")

    # ----------------------------------------------------------------
    st.header("Three areas that may surprise you")
    st.markdown("We picked these by hand, because they do not fit what you might expect. **1st means the highest of the 44 wards, and 44th means the lowest.**")

    def place(num, measure):
        n = int(areas.set_index("ward_num")[measure].rank(ascending=False, method="min")[num])
        return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"

    surprises = [       # ward number, what is odd, a possible reason
        (16, "High ground and wealthy, yet the most street flooding reports",
         "Possible reasons: people here contact the city a lot, and some streets sit in dips even though the ward is high."),
        (11, "Poorer, yet many flooding reports",
         "Poorer wards usually report less. This one does not, so it may be worth a closer look."),
        (28, "The lowest ground, yet few flooding reports",
         "Possible reasons: people here contact the city less, and most live in apartments, so few have a basement to report.")]
    for col, (num, headline, reason) in zip(st.columns(3), surprises):
        me = wards[wards["ward_num"] == num].iloc[0]
        with col:
            fig = go.Figure(go.Choropleth(
                geojson=SHAPES, featureidkey="properties.ward_num", locations=wards["ward_num"], z=(wards["ward_num"] == num).astype(int),
                zmin=0, zmax=1, colorscale=[[0, GREY], [1, ORANGE]], showscale=False, marker=dict(line=dict(color="white", width=1)),
                text=wards["ward_name"], hovertemplate="%{text}<extra></extra>"))
            draw(finish_map(fig, me["ward_name"], 230, None), f"surprise_{num}")
            st.markdown(f"""**{headline}**

- Height of the land: {place(num, ground)} ({me[ground]:.0f} metres)
- People with low incomes: {place(num, poor)} ({me[poor]:.0%})
- Street flooding reports: {place(num, street)} ({me[street]:.1f} a year for every 1,000 residents)
- Basement flooding reports: {place(num, basement)} ({me[basement]:.1f} a year for every 1,000 residents)
- Reports to 311 about anything: {place(num, calls)}""")
            st.caption(reason)
    st.caption("The reasons are guesses that fit the numbers. We have not tested them. The number after each name is the ward number, because some wards share a name.")
    st.markdown("**Wards picked by the numbers instead.** We estimated how many street flooding reports each ward should have, based on its pipes, crowding and residents. These were furthest from the estimate.")
    left, right = st.columns(2)
    for col, title, s in [(left, "More reports than expected", odd.head(3)), (right, "Fewer reports than expected", odd.tail(3).iloc[::-1])]:
        col.markdown(f"{title}, for every 1,000 residents a year\n" + "".join(f"\n- {w.ward_name}: {w.flood_per_1k:.1f} reported, {w.flood_per_1k_expected:.1f} expected" for w in s.itertuples()))

details.markdown("**This tab is for exploring the numbers yourself.** If you only want the findings, the \"Summary\" tab has them all. "
                 "It compares Toronto's 44 wards from 2010 to 2016. It shows patterns between wards, not causes, and not single homes.")
with details.expander("**How to read the numbers on this tab**", expanded=True):
    st.markdown("""
| You will see | What it means |
|---|---|
| **Score** | How closely two things change together, from -1 to +1. Near 0 means no link. Plus means both rise together. Minus means one rises as the other falls |
| **Clear link** | Unlikely to be chance, even after allowing for neighbouring wards being alike and for testing many things at once |
| **p-value** | How often a link this strong would show up by luck alone, if there were no real link. We call it clear when this is under 0.05, or 1 time in 20 |
| **Allowing for...** | Comparing wards as if they were alike in those ways. For example, as if they had pipes of the same age |
| **Crowding** | How many people live in each square kilometre |
| **Per 1,000 residents, per km of pipe** | Makes big and small wards fair to compare |
""")

low = {c: link("flood_per_1k", "pct_low_income_lim_at", c)["r"] for c in CONTROL_NAMES}
height = {c: link("flood_per_1k", "elevation_m", c) for c in CONTROL_NAMES}
break_links = links[(links["outcome"] == "breaks_per_km") & (links["controls"] == "none") & (links["group"] == "Demographic")]
strongest, any_break_link = break_links["r"].abs().max(), (break_links["p_adjusted"] < 0.05).any()
a, b, d, c = details.columns(4)
d.metric("Street flooding and height of the land", f"{height['none']['r']:+.2f}")
d.caption(f"{'Clear link' if height['none']['p_adjusted'] < 0.05 else 'Not a clear link'}. "
          f"Allowing for crowding, pipes and 311 use: {height['pipes_density_311use']['r']:+.2f}.")
a.metric("Street flooding and low income", f"{low['none']:+.2f}", help="Rank correlation (Spearman): -1 to +1, 0 means no link.")
a.caption("Wards with more low incomes make fewer flooding reports per resident.")
b.metric("Same, allowing for 311 use", f"{low['pipes_density_311use']:+.2f}")
b.caption("Also allows for pipes and crowding. The link mostly goes away, so it may reflect who contacts 311, not where it floods.")
c.metric("Strongest link between breaks and residents", f"{strongest:.2f}")
c.caption("Some links pass the test." if any_break_link else "No fact about residents, such as income or age, has a clear link to water main breaks.")

row = details.columns([2, 2, 2])
risk = row[0].selectbox("1. Pick a water problem", list(RISKS), format_func=lambda k: RISKS[k][0])
measure = row[1].selectbox("2. Compare it with", list(LABELS), index=list(LABELS).index("pct_low_income_lim_at"), format_func=LABELS.get)
ward_names = wards.sort_values("ward_name")
picked = row[2].selectbox("3. Highlight a ward (optional)", [None, *ward_names["ward_num"]],
                          format_func=lambda n: "None" if n is None else wards.set_index("ward_num").loc[n, "ward_name"])

tab_patterns, tab_forecast, tab_time, tab_ward, tab_limits = details.tabs(
    ["Compare wards", "Predict pipe breaks", "Weather, year by year", "Look up one ward", "Limits and sources"])

with tab_patterns:
    st.markdown("**Left:** the water problem you picked. **Middle:** what you are comparing it with. **Right:** wards in the top third for both are orange.")
    hover = lambda col: wards["ward_name"] + "<br>" + wards[col].map(lambda v: fmt(col, v))
    m1, m2, m3 = st.columns(3)
    with m1:
        draw(ward_map(wards, wards[risk], hover(risk), BLUES, title=RISKS[risk][0], picked=picked), "map_risk")
    with m2:
        draw(ward_map(wards, wards[measure], hover(measure), ORANGES, title=LABELS[measure], picked=picked,
                      tickformat=ticks(measure)), "map_demo")
    with m3:
        fewer = measure in LOW_IS_NOTABLE
        fig, items, both = overlap_map(wards, risk, measure, LABELS[measure], not fewer, picked)
        draw(fig, "map_overlap")
        key_row(items)
        if fewer:
            st.caption("For this comparison we use the lowest third instead of the top third.")
    st.caption("Wards in both: " + (", ".join(both["ward_name"].sort_values()) or "no wards") + ". By chance alone, about 5 of 44 would overlap. "
               "The top third is a simple cutoff, so wards just above and just below it are much alike.")

    left, right = st.columns(2)
    with left:
        st.subheader("Each dot is one ward")
        st.markdown("If the dots slope up or down together, the two things are linked. If they are scattered, they are not.")
        fig = go.Figure(go.Scatter(
            x=wards[measure], y=wards[risk], mode="markers", marker=dict(size=11, color=BLUE, line=dict(color="white", width=2)),
            text=[f"<b>{n}</b><br>{LABELS[measure]}: {fmt(measure, x)}<br>{RISKS[risk][0]}: {fmt(risk, y)}"
                  for n, x, y in zip(wards["ward_name"], wards[measure], wards[risk])],
            hovertemplate="%{text}<extra></extra>", showlegend=False))
        if picked is not None:
            p = wards[wards["ward_num"] == picked]
            fig.add_trace(go.Scatter(x=p[measure], y=p[risk], mode="markers+text", text=p["ward_name"], textposition="top center",
                                     marker=dict(size=14, color=ORANGE, line=dict(color="white", width=2)), hoverinfo="skip", showlegend=False))
        style(fig, 420)
        fig.update_xaxes(title=LABELS[measure] + (", metres" if measure == "elevation_m" else ""), tickformat=ticks(measure))
        fig.update_yaxes(title=dict(text=RISKS[risk][0], font=dict(size=12)), rangemode="tozero")
        draw(fig, "scatter")
        for name, words in CONTROL_NAMES.items():
            r = link(risk, measure, name)
            st.markdown(f"- {words}: **{r['r']:+.2f}**, {'clear link' if r['p_adjusted'] < 0.05 else 'not clear'} (p-value {r['p_adjusted']:.3f})")
    with right:
        st.subheader("Every comparison at once")
        st.markdown("Each row is something we compared with the water problem you picked. Stronger colour means a stronger link. Reading left to right shows what happens once we allow for other differences.")
        g = links[links["outcome"] == risk].pivot(index="label", columns="controls", values="r")[list(CONTROL_NAMES)]
        p = links[links["outcome"] == risk].pivot(index="label", columns="controls", values="p_adjusted")[list(CONTROL_NAMES)]
        kind = links.drop_duplicates("label").set_index("label")["group"]
        order = pd.DataFrame({"kind": kind.reindex(g.index) == "Demographic", "r": g["none"]}).sort_values(["kind", "r"]).index   # terrain last
        g, p = g.loc[order], p.loc[order]
        cells = g.map("{:+.2f}".format) + np.where(p < 0.05, " ●", "")
        fig = go.Figure(go.Heatmap(
            z=g, x=["No allowance<br>made", "Allowing for<br>pipes, crowding", "Pipes, crowding,<br>311 use"], y=g.index, text=cells, texttemplate="%{text}",
            textfont=dict(color=INK), colorscale=DIVERGING, zmin=-1, zmax=1, xgap=2, ygap=2, showscale=False,
            hovertemplate="%{y}<br>%{x}<br>%{z:+.2f}<extra></extra>"))
        style(fig, 600)
        fig.update_xaxes(side="top")
        fig.update_layout(margin=dict(t=60))
        draw(fig, "links")
        st.caption("● marks a clear link (p-value under 0.05). Red: both rise together. Blue: one rises as the other falls. The bottom three rows are about the land.")

    left, right = st.columns(2)
    with left:
        st.subheader("What helps predict a ward's number?")
        st.markdown("We hid part of the city and tried to predict it from the rest. Longer bars to the right mean better predictions. Bars to the left of 0 are worse than guessing the average.")
        s = T["area_test"][T["area_test"]["outcome"] == risk].iloc[::-1]
        fig = go.Figure(go.Bar(
            x=s["r2"], y=s["features"].replace(FEATURE_NAMES), orientation="h", marker=dict(color=BLUE, cornerradius=4), width=0.5,
            error_x=dict(type="data", symmetric=False, array=s["r2_high"] - s["r2"], arrayminus=s["r2"] - s["r2_low"], color=INK_SOFT, thickness=1.5),
            customdata=s[["r2_low", "r2_high"]], hovertemplate="%{y}<br>%{x:.2f} (%{customdata[0]:.2f} to %{customdata[1]:.2f})<extra></extra>"))
        style(fig, 330)
        fig.add_vline(x=0, line=dict(color=INK_SOFT, width=1))
        fig.update_xaxes(title="Share of ward differences explained (1 = all)")
        draw(fig, "area_test")
        st.caption("We cut the city into 6 parts and predicted each from the other 5, then repeated this with 20 different cuts. Thin lines show how much the answer moved. This measure is called R².")
    with right:
        gap = wards[risk] - wards[f"{risk}_expected"]
        text = (wards["ward_name"] + "<br>Actual " + wards[risk].map(lambda v: fmt(risk, v))
                + "<br>Expected " + wards[f"{risk}_expected"].map(lambda v: fmt(risk, v)))
        st.subheader("Which wards are higher or lower than expected?")
        st.markdown("We estimated each ward's number from its pipes, crowding and residents. Red wards came in above the estimate. Blue wards came in below it.")
        draw(ward_map(wards, gap, text, DIVERGING, title="Actual number minus our estimate",
                      picked=picked, mid=0, tickformat="+.3~g"), "map_gap")

    st.subheader("Do poorer wards sit lower, and do lower wards flood more?")
    third = pd.qcut(wards["elevation_m"], 3, labels=["Lowest", "Middle", "Highest"])
    panels = [("pct_low_income_lim_at", "People with low incomes", ORANGE), ("flood_per_1k", "Street flooding reports*", BLUE),
              ("basement_per_1k", "Basement flooding reports*", BLUE), ("storm_per_1k", "Storm basement reports, 2013-16*", BLUE)]
    middle = wards.groupby(third, observed=True)[[p[0] for p in panels]].median()
    fig = make_subplots(rows=1, cols=4, horizontal_spacing=0.05, subplot_titles=[p[1] for p in panels])
    for i, (col, _, color) in enumerate(panels, 1):
        fig.add_trace(go.Bar(x=list(middle.index), y=middle[col], marker=dict(color=color, cornerradius=4), width=0.6, showlegend=False,
                             text=[fmt(col, v) for v in middle[col]], textposition="outside", cliponaxis=False,
                             hovertemplate="%{x} third: %{text}<extra></extra>"), row=1, col=i)
        fig.update_yaxes(range=[0, middle[col].max() * 1.2], showticklabels=False, row=1, col=i)
    style(fig, 300)
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(showgrid=False)
    fig.update_annotations(font_size=13)
    draw(fig, "elevation_thirds")
    inc = T["income_terrain"].set_index("measure").loc["elevation_m"]
    st.caption(f"*For every 1,000 residents, per year. The 2013-16 bars are the total for those years. Wards are split into three groups by average height. Each bar is the typical (middle) ward of its group. Low income and height score {inc['r']:+.2f}, "
               f"{'a clear link' if inc['p_adjusted'] < 0.05 else 'not a clear link'}. "
               f"Street flooding and height score {height['none']['r']:+.2f}, and {height['pipes_density_311use']['r']:+.2f} "
               "allowing for pipes, crowding and 311 use.")

with tab_forecast:
    st.markdown("**Choose a kind of winter to see how many water main breaks the model would expect in 2017.** It uses past breaks, pipe age, pipe material and weather. "
                "Facts about residents are left out, because they do not help predict breaks. **Treat this as a what-if, not a forecast:** it assumes we already know the weather.")
    choice = st.radio("What kind of winter?", ["Mild", "Typical", "Severe"], index=1, horizontal=True)
    s = T["break_scenarios"]
    year_used = int(s.loc[s["scenario"] == choice, "weather_from"].iloc[0])
    f = s[s["scenario"] == choice].groupby(["ward_num", "ward_name", "pipe_km"], as_index=False)["predicted"].sum()
    f["per_km"] = f["predicted"] / f["pipe_km"]
    score = T["break_scores"].set_index(["method", "year"])
    err, rule = score.loc[("predicted", "all")], score.loc[("simple_rule", "all")]
    a, b, c = st.columns(3)
    a.metric(f"Predicted 2017 breaks, {choice.lower()} winter", f"{f['predicted'].sum():,.0f}")
    a.caption(f"Uses {year_used} weather. No 2017 break records exist to check it.")
    b.metric("Average error, for each ward and month", f"{err['mean_error']:.2f} breaks")
    b.caption(f"Simply guessing from past years is off by {rule['mean_error']:.2f}.")
    c.metric("How well it ranks the wards", f"{err['ward_rank_match']:.2f}")
    c.caption(f"1 would be a perfect order. Guessing from past years scores {rule['ward_rank_match']:.2f}, so the model is no better at this.")
    left, right = st.columns([3, 2])
    with left:
        draw(ward_map(f, f["per_km"], f["ward_name"] + "<br>" + f["predicted"].map("{:.0f} breaks".format) + "<br>" + f["per_km"].map("{:.2f} per km".format),
                      BLUES, height=430, title="Predicted breaks for each km of pipe, 2017", picked=picked), "map_forecast")
    with right:
        top = f.sort_values("per_km", ascending=False)[["ward_name", "predicted", "per_km"]]
        st.dataframe(top, hide_index=True, height=430, column_config={
            "ward_name": "Ward", "predicted": st.column_config.NumberColumn("Breaks", format="%.0f"),
            "per_km": st.column_config.NumberColumn("Per km", format="%.2f")})
    st.subheader("How close was the model in past years?")
    st.markdown("The closer the two lines, the better the model did.")
    bt = T["break_backtest"]
    if picked is not None:
        bt = bt[bt["ward_num"] == picked]
    bt = bt.groupby(["year", "month"], as_index=False)[["breaks", "predicted"]].sum()
    dates = pd.to_datetime(bt[["year", "month"]].assign(day=1))
    fig = go.Figure()
    for col, name, color in [("breaks", "Actual", BLUE), ("predicted", "Predicted", ORANGE)]:
        fig.add_trace(go.Scatter(x=dates, y=bt[col], name=name, mode="lines", line=dict(color=color, width=2), hovertemplate="%{y:.0f}"))
    style(fig, 320, hovermode="x unified")
    fig.update_xaxes(hoverformat="%b %Y")
    fig.update_yaxes(title="Breaks a month", rangemode="tozero")
    draw(fig, "backtest")
    st.caption(f"{'Whole city' if picked is None else 'Outlined ward'}. Each year predicted from earlier years only, but with that month's real weather. "
               "Yearly city totals were off by 15% to 25%.")

with tab_time:
    st.markdown("**Pick a year and compare the charts from top to bottom.** Look for breaks rising in the coldest months, and flooding reports rising in the wettest.")
    year = st.slider("Pick a year", 2010, 2016, 2014)
    left, right = st.columns([2, 3])
    y = monthly[monthly["year"] == year]
    w = y.groupby(["ward_num", "ward_name", "pipe_km"], as_index=False)["breaks"].sum()
    w["per_km"] = w["breaks"] / w["pipe_km"]
    with left:
        fig = ward_map(w, w["per_km"], w["ward_name"] + "<br>" + w["breaks"].map("{:.0f} breaks".format) + "<br>" + w["per_km"].map("{:.2f} per km".format),
                       BLUES, height=430, title=f"Water main breaks for each km of pipe, {year}", picked=picked)
        per_year = monthly[monthly["year"] <= 2016].groupby(["year", "ward_num"]).agg(b=("breaks", "sum"), k=("pipe_km", "first"))
        fig.data[0].update(zmin=0, zmax=float((per_year["b"] / per_year["k"]).max()))      # same scale every year
        draw(fig, "map_year")
    with right:
        c = y.groupby("month").agg(breaks=("breaks", "sum"), cold=("very_cold_days", "first"), thaw=("freeze_thaw_days", "first"),
                                  flood=("flood_requests", "sum"), rain=("precip_mm", "first"), read=("precip_days_read", "first")).reset_index()
        fig = make_subplots(rows=5, cols=1, shared_xaxes=True, vertical_spacing=0.06,
                            subplot_titles=["Water main breaks, whole city", "Very cold days (below -10 °C)", "Days it froze and thawed",
                                            "Street flooding reports, whole city", "Rain and melted snow, mm"])
        for i, (col, color) in enumerate([("breaks", BLUE), ("cold", AQUA), ("thaw", AQUA), ("flood", BLUE), ("rain", AQUA)], 1):
            fig.add_trace(go.Bar(x=MONTHS, y=c[col], marker=dict(color=color, cornerradius=4), width=0.6, showlegend=False,
                                 hovertemplate="%{x}: %{y:.0f}<extra></extra>"), row=i, col=1)
        style(fig, 720)
        fig.update_annotations(font_size=13, x=0, xanchor="left")
        draw(fig, "months")
    st.caption("Weather is one station, Toronto City (downtown), so it is the same for every ward.")
    gaps = c[c["read"] < pd.to_datetime(dict(year=year, month=c["month"], day=1)).dt.days_in_month]
    if len(gaps):
        st.caption("Some days have no rain reading, so these months may look drier than they were: "
                   + ", ".join(f"{MONTHS[int(m) - 1]} ({int(n)} days read)" for m, n in zip(gaps["month"], gaps["read"])) + ".")

    st.subheader("More rain, more flooding reports")
    fr = T["flood_by_rain"]
    fig = go.Figure(go.Bar(
        x=fr["rain_two_days"], y=fr["complaints_per_day"], marker=dict(color=BLUE, cornerradius=4), width=0.6,
        text=fr["complaints_per_day"].map("{:.0f}".format), textposition="outside", cliponaxis=False, customdata=fr["days"],
        hovertemplate="%{x}: %{y:.1f} reports a day<br>%{customdata} days<extra></extra>"))
    style(fig, 340)
    fig.update_xaxes(title="Rain or melted snow over two days")
    fig.update_yaxes(title="Street flooding reports a day, whole city")
    draw(fig, "rain")
    st.caption(f"All years, 2010 to 2016. Only {int(fr['days'].iloc[-1])} days fall in the top group, so its average is rough.")

with tab_ward:
    num = picked if picked is not None else int(wards.sort_values(risk).iloc[-1]["ward_num"])
    me = wards[wards["ward_num"] == num].iloc[0]
    st.subheader(me["ward_name"])
    if picked is None:
        st.caption("This ward has the highest number for the water problem you picked. To see another, use \"Highlight a ward\" above.")
    rank = lambda col: f"Number {int(wards[col].rank(ascending=False, method='min')[me.name])} of 44 (1 = highest)"
    cols = st.columns(5)
    for col, (k, title, text) in zip(cols, [
            ("breaks_per_km", "Pipe breaks per km a year", fmt("breaks_per_km", me["breaks_per_km"])),
            ("flood_per_1k", "Street flooding reports*", fmt("flood_per_1k", me["flood_per_1k"])),
            ("basement_per_1k", "Basement flooding reports*", fmt("basement_per_1k", me["basement_per_1k"])),
            ("all_311_per_1k", "All reports to 311*", f"{me['all_311_per_1k']:.0f}"),
            ("pct_pipe_pre_1960", "Pipes from before 1960", f"{me['pct_pipe_pre_1960']:.0%}")]):
        col.metric(title, text)
        col.caption(rank(k))
    st.caption("*For every 1,000 residents, per year.")
    left, right = st.columns(2)
    with left:
        h = monthly[(monthly["ward_num"] == num) & (monthly["year"] <= 2016)].groupby("year", as_index=False)["breaks"].sum()
        fig = go.Figure(go.Bar(x=h["year"], y=h["breaks"], marker=dict(color=BLUE, cornerradius=4), width=0.6, hovertemplate="%{x}: %{y:.0f} breaks<extra></extra>"))
        draw(style(fig, 380, title=dict(text="Water main breaks each year", font=dict(size=14), x=0)), "ward_years")
    with right:
        rows = [(LABELS[m], fmt(m, me[m]), fmt(m, wards[m].median()), int(wards[m].rank(ascending=False, method="min")[me.name])) for m in LABELS]
        st.dataframe(pd.DataFrame(rows, columns=["Measure", "This ward", "Typical ward", "Place of 44 (1 = highest)"]), hide_index=True, height=640)

with tab_limits:
    st.markdown("""
- **Flooding means reports.** They show who called, not every flood. Street flooding counts blocked street drains, and water pooling on roads and sidewalks.
- **Basement flooding includes blocked drains.** Many requests are not about rain. Homes without basements cannot report one, so wards with many apartments look lower than they may be.
- **Storm flooding is mostly one storm.** About 90% of reports are from 2013. Where the rain fell hardest that July matters, and we have no rain map.
- **Height is a ward average.** A few low streets can flood in a high ward, and this cannot show it. "Lower than the land around" means over 2 m below the land within 500 m.
- **Overall 311 use is an imperfect check.** Wards may call more because they have more problems, so it can also hide real differences.
- **44 wards is a small sample.** Weak patterns can be missed. Patterns inside a ward are invisible.
- **Pipes are today's pipes.** Replaced pipes show their new age, so older risk may look lower.
- **No break records after 2016.** 2017 predictions cannot be checked.
- **The break predictions assume we know the weather.** With typical weather instead, the model does no better than guessing from past years.
- **311 use is hard to separate from flooding.** The main check counts all requests, water ones included. Leaving water requests out gives nearly the same result.
- **Height may still matter.** Drainage areas and small dips were not tested.
- **Houses are counted as homes outside apartment buildings.** We do not know which ones have basements.
- **Not checked against real floods.** That needs flood records we do not have.
- **2018 onward is left out.** The city moved to 25 wards; the two maps cannot be converted safely.
- **2011 income comes from a voluntary survey.** It is less reliable than 2016.
""")
    st.subheader("Where the counts come from")
    st.markdown("Every total on this page, traced from the source files. Cancelled requests are left out of all 311 counts. "
                "The rain charts use fewer reports, because some days have no rain reading.")
    st.dataframe(T["check_counts"].rename(columns={"what": "Count", "step": "Step", "records": "Records"}), hide_index=True, height=528,
                 column_config={"Records": st.column_config.NumberColumn(format="localized")})
    st.subheader("All the numbers for every ward")
    st.caption("The full table behind this page, with its original column names.")
    st.dataframe(wards, hide_index=True)
