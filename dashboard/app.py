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
    "flood_per_1k": ("Street flooding per 1,000 residents a year", "{:.2f}"),
    "basement_per_1k": ("Basement flooding per 1,000 residents a year", "{:.2f}"),
    "storm_per_1k": ("Storm basement flooding per 1,000, 2013-16", "{:.2f}"),
    "breaks_per_km": ("Water main breaks per km of pipe a year", "{:.3f}"),
}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
LOW_IS_NOTABLE = ("median_household_income", "pct_university_plus", "pct_vm_not_visible_minority", "elevation_m")
CONTROL_NAMES = {
    "none": "Nothing held equal",
    "pipes_density": "Same pipes and density",
    "pipes_density_311use": "Same pipes, density and overall 311 use",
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
    groups = [("Neither", ~a & ~b, GREY), ("High on water measure only", a & ~b, BLUE),
              (f"{side.capitalize()} on second measure only", ~a & b, AQUA), ("Both", a & b, ORANGE)]
    fig = go.Figure()
    for name, mask, color in groups:
        d = df[mask]
        fig.add_trace(go.Choropleth(
            geojson=SHAPES, featureidkey="properties.ward_num", locations=d["ward_num"], z=[0] * len(d), showscale=False,
            colorscale=[[0, color], [1, color]], marker=dict(line=dict(color="white", width=1)), name=f"{name} ({len(d)})",
            showlegend=False, text=d["ward_name"] + f"<br>{name}", hovertemplate="%{text}<extra></extra>"))
    finish_map(fig, "Where they overlap (top third of wards)", 330, picked)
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


def link(outcome, measure, controls):
    return links[(links["outcome"] == outcome) & (links["measure"] == measure) & (links["controls"] == controls)].iloc[0]


st.title("Toronto water infrastructure risk: separating complaints from actual risk")
st.warning("**Historical data, 2010 to 2016. Not current conditions.** It counts complaints, not measured floods, across Toronto's old 44 wards.")
simple, details = st.tabs(["The short version", "Details"])

with simple:
    poor, rich, ground = "pct_low_income_lim_at", "high_earner", "elevation_m"
    street, basement, houses, calls = "flood_per_1k", "basement_per_1k", "basement_per_1k_houses", "all_311_per_1k"
    checks, rates, rain, tests, months, odd = (T[f"check_{n}"] for n in ["links", "rates", "rain", "forecast", "intervals", "wards"])
    score = checks.set_index(["outcome", "measure", "held_equal"])
    thirds = rates.set_index("income_third")
    few, many = thirds.loc["Fewest low incomes"], thirds.loc["Most low incomes"]
    less = lambda col: 1 - many[col] / few[col]

    rainy = rain.iloc[4]
    st.markdown("### Flooding complaints alone cannot show where Toronto really floods.")
    a, b, c = st.columns(3)
    a.metric("Street flooding reports per resident", f"{less('street_per_1k_people'):.0%} lower", help="Reports made to 311, the city's phone and online service for problems.")
    a.caption("Poorest third of wards, against the wealthiest third.")
    b.metric("Per non-water 311 request", f"{less('street_per_1k_non_water'):.0%} lower")
    b.caption("Same reports, against other 311 use.")
    c.metric("After 25 to 50 mm of rain", f"{rainy['per_day'] / rain.iloc[0]['per_day']:.0f} times the reports")
    c.caption("Whole city, against dry days.")
    st.markdown(f"""
- **Poorer areas may report less, not flood less.** They contact the city less about everything, so the flooding gap nearly closes. This is not proven.
- **Heavy rain drives reports.** Light rain barely changes them.
- **Height of the land shows no reliable link** to flooding reports, using ward averages.
- **Water main breaks are hard to predict ahead.** Without knowing the weather, our model is no better than past averages.
- **What to do:** never rank areas by complaints alone. Check some streets for real flooding.
""")
    st.caption("\"Poorest\" means the largest share of people on low incomes. \"Wealthiest\" means the smallest share. The four numbered sections below give the evidence.")

    st.header("What we set out to do")
    st.markdown("""
The goal was to find which parts of Toronto are most at risk of flooding, and whether income and other social factors help predict it.

We could not find accurate flooding data. The best open data was 311 requests and the City's water main pipe and break records, so we used those as **stand-ins**.
That changed what we could answer: 311 shows who reported a flood, not every place that flooded.

**What we found along the way:**
- **Income and flooding:** no clear evidence that income affects where it floods. This data cannot rule it in or out.
- **Reporting:** how much an area uses 311 may shape what the city sees.
- **Water main breaks:** the City confirms these, so they do not depend on 311 reports alone. They rise in cold months and show no clear link to ward income.
""")

    # ---------------------------------------------------------------- 1
    st.header("1. What do residents report?")
    st.markdown(f"""
| | What it is | What we have, 2010 to 2016 |
|---|---|---|
| **Complaint** | Someone told the city about a problem | {wards['flood_requests'].sum():,.0f} street flooding reports |
| **Confirmed failure** | The city recorded a broken water main | {wards['breaks'].sum():,.0f} breaks |
| **Actual flood** | Water was really there, reported or not | **Nothing. We have no record of this.** |
""")
    st.write("")
    areas = wards.merge(T["ward_census"].groupby("ward_num", as_index=False)["pct_income_150k_plus"].mean().rename(columns={"pct_income_150k_plus": rich}), on="ward_num")
    for col, (key, title, colors, words, tick) in zip([*st.columns(2), *st.columns(2)], [
            (poor, "People on low incomes", ORANGES, "{:.0%} of people on low incomes", ".0%"),
            (rich, "High earners: households making $150,000 or more", ORANGES, "{:.0%} of households make $150,000 or more", ".0%"),
            (ground, "Height of the land, metres", BLUES, "{:.0f} metres above sea level", ".0f"),
            (street, "Street flooding reports per 1,000 residents a year", BLUES, "{:.1f} reports per 1,000 residents a year", ".1f")]):
        with col:
            draw(ward_map(areas, areas[key], areas["ward_name"] + "<br>" + areas[key].map(words.format), colors,
                          title=title, tickformat=tick), f"simple_{key}")
    st.caption("Darker means more, or higher. Point at an area to see its numbers.")

    # ---------------------------------------------------------------- 2
    st.header("2. Can we trust complaints to show risk?")
    st.markdown("**Not on their own.** The same reports tell two different stories, depending on what you divide them by.")
    fig = make_subplots(rows=1, cols=2, horizontal_spacing=0.08, subplot_titles=["Per 1,000 residents a year", "Per 1,000 non-water 311 requests"])
    names = ["Wealthiest third", "Middle third", "Poorest third"]
    for i, (col, words) in enumerate([("street_per_1k_people", "{:.1f}"), ("street_per_1k_non_water", "{:.1f}")], 1):
        fig.add_trace(go.Bar(x=names, y=rates[col], marker=dict(color=BLUE, cornerradius=4), width=0.55, showlegend=False,
                             text=rates[col].map(words.format), textposition="outside", cliponaxis=False,
                             hovertemplate="%{x}: %{text} street flooding reports<extra></extra>"), row=1, col=i)
        fig.update_yaxes(range=[0, rates[col].max() * 1.2], showticklabels=False, showgrid=False, row=1, col=i)
    style(fig, 290)
    fig.update_xaxes(showgrid=False)
    fig.update_annotations(font_size=14)
    draw(fig, "simple_rates")
    st.caption("Street flooding reports. Left: poorer wards look safer. Right: they look about the same.")

    left, right = st.columns([3, 2])
    with left:
        st.markdown("**How strongly low income goes with fewer street flooding reports**")
        s = checks[(checks["outcome"] == street) & (checks["measure"] == poor)].iloc[::-1]
        plain = {"Nothing": "Simple comparison", "Pipes and density": "Allowing for: pipes, crowding",
                 "Pipes, density, all 311 requests": "Pipes, crowding, all 311 use", "Pipes, density, non-water 311 requests": "Pipes, crowding, non-water 311 use",
                 "Pipes, density, garbage requests only": "Pipes, crowding, garbage requests"}
        fig = go.Figure(go.Scatter(
            x=s["r"], y=s["held_equal"].map(plain), mode="markers+text", text=s["r"].map("{:+.2f}".format), textposition="top center",
            marker=dict(size=11, color=BLUE), customdata=s[["r_low", "r_high"]],
            error_x=dict(type="data", symmetric=False, array=s["r_high"] - s["r"], arrayminus=s["r"] - s["r_low"], color=INK_SOFT, thickness=1.5),
            hovertemplate="%{y}<br>%{x:+.2f}, likely between %{customdata[0]:+.2f} and %{customdata[1]:+.2f}<extra></extra>"))
        style(fig, 340)
        fig.add_vline(x=0, line=dict(color=INK_SOFT, width=1))
        fig.update_xaxes(title="0 = no link, -1 = strongest", range=[-1, 0.6])
        draw(fig, "simple_controls")
        st.caption("Lines show the likely range. When a line crosses 0, there may be no link at all.")
    with right:
        st.markdown(f"""
**What supports "poorer areas report less"**
- The link shrinks a lot once we allow for how much people use 311.
- It still shrinks when we leave every water request out of that count.

**What does not**
- The ranges are wide. A real link could remain.
- People may contact 311 more because their area has more problems.
- For broken water mains, we can compare reports with confirmed breaks. Poorer wards make about as many reports per break as others
  (score {score.loc[('reports_per_break', poor, 'Nothing'), 'r']:+.2f}).
""")
    st.info("**Fewer reports does not mean fewer floods.** Poorer areas may flood just as often and report it less. This data fits that idea, but cannot prove it.")

    # ---------------------------------------------------------------- 3
    st.header("3. What in the environment matters?")
    st.markdown("**Heavy rain, clearly.** Light rain changes little. With 5 to 10 mm over two days, reports are about double a dry day. We did not test for an exact tipping point.")
    left, right = st.columns(2)
    with left:
        view = st.radio("Which days", ["All days", "May to October", "November to April", "Without 2013"], horizontal=True,
                        help="2013 had an extreme storm in July. Leaving the year out shows whether it drives the result.")
        s = rain[(rain["days_used"] == view) & (rain["request_group"] == "Street flooding")]
        fig = go.Figure(go.Bar(
            x=s["rain_two_days"], y=s["per_day"], marker=dict(color=BLUE, cornerradius=4), width=0.6, customdata=s[["low", "high", "days"]],
            error_y=dict(type="data", symmetric=False, array=s["high"] - s["per_day"], arrayminus=s["per_day"] - s["low"], color=INK_SOFT, thickness=1.5),
            hovertemplate="%{x}: %{y:.0f} reports a day<br>Likely between %{customdata[0]:.0f} and %{customdata[1]:.0f}<br>%{customdata[2]:.0f} days<extra></extra>"))
        style(fig, 340)
        fig.update_xaxes(title="Rain or melted snow, that day and the day before", showgrid=False)
        fig.update_yaxes(title="Street flooding reports a day", rangemode="tozero")
        draw(fig, "simple_rain")
        st.caption("Days in each group: " + ", ".join(f"{b} {n:.0f}" for b, n in zip(s["rain_two_days"], s["days"])) + ". Lines show the likely range.")
    with right:
        st.markdown("**Is it the rain, or do people just contact the city more?**")
        fig = go.Figure()
        for name, color in [("Street flooding", BLUE), ("Blocked sewer line", ORANGE), ("Garbage and recycling", INK_SOFT)]:
            s = rain[(rain["days_used"] == "All days") & (rain["request_group"] == name)].iloc[:5]
            fig.add_trace(go.Scatter(x=s["rain_two_days"], y=s["per_day"] / s["per_day"].iloc[0], name=name, mode="lines+markers",
                                     line=dict(color=color, width=2), marker=dict(size=8), hovertemplate="%{y:.1f} times a dry day"))
        style(fig, 380, hovermode="x unified")
        fig.update_xaxes(showgrid=False)
        fig.update_yaxes(title="Times the requests of a dry day", rangemode="tozero")
        draw(fig, "simple_rain_types")
        st.caption("Garbage requests stay flat, so rain is not making people contact the city about everything. Over 50 mm is left out here: only 9 days.")

    st.markdown("**Height of the land: less clear.** Ward-average elevation was not a statistically reliable predictor of reported flooding in this dataset. "
                "That does not mean height is unimportant. A ward average hides the dips where water collects.")
    e, k = score.loc[(houses, ground, "Nothing")], score.loc[(houses, ground, "Pipes and density")]
    st.markdown(f"**One lead worth following:** lower wards report more **basement** flooding for each house (score {e['r']:+.2f}). "
                f"Older parts of the city also sit lower. Allowing for pipes and crowding weakens it to {k['r']:+.2f}, and it does not pass the strict test.")

    st.markdown("**How income, height and flooding line up**")
    pairs = [("Low incomes and street flooding", street, poor), ("High earners and street flooding", street, rich),
             ("Low incomes and basement flooding, per resident", basement, poor), ("Low incomes and basement flooding, per house", houses, poor),
             ("Height and street flooding", street, ground), ("Height and basement flooding, per resident", basement, ground),
             ("Height and basement flooding, per house", houses, ground), ("Low incomes and height", ground, poor), ("High earners and height", ground, rich),
             ("Low incomes and confirmed water main breaks", "breaks_per_km", poor)]
    rows = []
    for name, outcome, measure_name in pairs:
        r = score.loc[(outcome, measure_name, "Nothing")]
        rows.append((name, f"{r['r']:+.2f}", f"{r['r_low']:+.2f} to {r['r_high']:+.2f}",
                     "Rise together" if r["r"] > 0 else "One up, other down", "Yes" if r["p_adjusted"] < 0.05 else "No"))
    st.dataframe(pd.DataFrame(rows, columns=["Pair", "Score", "Likely range", "Direction", "Passes strict test"]), hide_index=True, height=388)
    st.caption("Scores run from -1 to +1, and 0 means no link. The strict test allows for neighbouring wards being alike and for testing many pairs. "
               "Basement flooding per house matters because apartment residents rarely have a basement to report: "
               "the low income link mostly disappears there.")

    # ---------------------------------------------------------------- 4
    st.header("4. Can we predict water main breaks?")
    f = tests.set_index("method")
    known, usual = f.loc["Full model, real weather"], f.loc["Full model, average weather"]
    st.markdown(f"**Only if we know the weather.** A simple rule, using each ward's past average, misses by {f.loc['Simple past-average rule', 'mean_error']:.2f} breaks "
                f"per ward each month. Our model misses by {known['mean_error']:.2f} when given the real weather. "
                f"Given only average weather, as in a real forecast, it misses by {usual['mean_error']:.2f}, which is no better.")
    left, right = st.columns([2, 3])
    with left:
        st.markdown("**Better or worse than the simple rule**")
        s = tests[tests["method"] != "Simple past-average rule"].iloc[::-1]
        fig = go.Figure(go.Scatter(
            x=s["gain"], y=s["method"].str.replace("Full model, ", "Model, ").str.replace("Without today's pipe records", "No pipe records").str.replace("Without weather", "No weather")
            .str.replace("Past breaks and month only", "Past breaks only"), mode="markers", marker=dict(size=11, color=BLUE), customdata=s[["mean_error", "gain_low", "gain_high"]],
            error_x=dict(type="data", symmetric=False, array=s["gain_high"] - s["gain"], arrayminus=s["gain"] - s["gain_low"], color=INK_SOFT, thickness=1.5),
            hovertemplate="%{y}<br>%{x:+.2f} breaks (%{customdata[1]:+.2f} to %{customdata[2]:+.2f})<br>Average miss %{customdata[0]:.2f}<extra></extra>"))
        style(fig, 340)
        fig.add_vline(x=0, line=dict(color=INK_SOFT, width=1))
        fig.update_xaxes(title="Worse  ←  breaks  →  Better")
        draw(fig, "simple_forecast")
        st.caption("Right of the line beats the simple rule. Lines show the likely range. Pipe records are today's, so replaced pipes could leak later knowledge "
                   "into the past. Leaving them out changes little.")
    with right:
        st.markdown("**Whole city, predicted with average weather only**")
        dates = pd.to_datetime(months[["year", "month"]].assign(day=1))
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=dates, y=months["high"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=dates, y=months["low"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(244,114,48,0.2)",
                                 name="Expected range", hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=dates, y=months["predicted"], name="Predicted", mode="lines", line=dict(color=ORANGE, width=2), hovertemplate="%{y:.0f}"))
        fig.add_trace(go.Scatter(x=dates, y=months["actual"], name="Actual", mode="lines", line=dict(color=BLUE, width=2), hovertemplate="%{y:.0f}"))
        style(fig, 340, hovermode="x unified")
        fig.update_xaxes(hoverformat="%b %Y")
        fig.update_yaxes(title="Breaks a month", rangemode="tozero")
        draw(fig, "simple_range")
        inside = months["actual"].between(months["low"], months["high"]).mean()
        st.caption(f"The range aims to hold 8 months in 10. It held {inside:.0%}. Very cold and very mild winters break out of it. Each year's range comes from the other three years.")

    # ----------------------------------------------------------------
    st.header("What this could mean for the city")
    st.markdown("""
| Decision | What this data supports | What it does not |
|---|---|---|
| **Where to send drainage crews** | Look at complaints next to how much each area uses 311 | Ranking areas by complaints alone. Poorer areas could be missed |
| **When to add 311 and drainage staff** | Plan for more calls when over 10 mm of rain is forecast | An exact trigger. This used measured rain, not forecasts |
| **Which water mains to fix first** | A ward's past breaks are as good a guide as our model | Choosing single pipes. The records do not say which pipe broke |
| **How many repair crews for winter** | Cold winters bring far more breaks, so keep spare capacity | A firm number months ahead |
| **What to measure next** | Check a sample of streets for flooding, reported or not | Settling the question with more complaint data |
""")

    # ----------------------------------------------------------------
    st.header("What this data cannot tell you")
    st.markdown("""
| Data | Years covered | Watch out for |
|---|---|---|
| **311 reports** | 2010 to 2016 | Shows who contacted the city, not every flood |
| **Water main breaks** | 2010 to 2016, and earlier years for past averages | The City file stops in 2016. Nothing newer was found |
| **Break prediction test** | 2013 to 2016 | Four years only, so results could differ in other years |
| **Income and residents** | Average of 2011 and 2016 | Areas may have changed since |
| **Height of the land** | 2023 survey | A ward average hides low streets inside high wards |
| **Pipes** | As they are today | Replaced pipes show their new age, not the old one |
""")
    st.markdown("""
- **Not for today's decisions on their own.** Pipes, drains, residents and weather may all have changed since 2016.
- **Not for streets or homes.** Each number covers a whole ward of about 60,000 people.
- **Not proof of cause.** Two things can move together for other reasons.
- **Small sample.** With 44 wards, weak links can be missed.
""")

    # ----------------------------------------------------------------
    st.header("Surprising findings")
    st.markdown("Three wards that do not fit what you might expect. We picked these by hand as examples. Ranks are out of 44 wards, and 1st is the highest.")

    def place(num, measure):
        n = int(areas.set_index("ward_num")[measure].rank(ascending=False, method="min")[num])
        return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"

    surprises = [       # ward number, what is odd, a possible reason
        (16, "High and wealthy, but the most street flooding reports",
         "Possible reasons: residents here contact the city a lot, and some streets sit in dips even though the ward is high."),
        (11, "Poorer, but many flooding reports",
         "Poorer wards usually report less. This one does not, so it may be worth a closer look."),
        (28, "The lowest ground, but few flooding reports",
         "Possible reasons: residents here contact the city less, and most live in apartments, so few have a basement to report.")]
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
- People on low incomes: {place(num, poor)} ({me[poor]:.0%})
- Street flooding reports: {place(num, street)} ({me[street]:.1f} per 1,000 a year)
- Basement flooding reports: {place(num, basement)} ({me[basement]:.1f} per 1,000 a year)
- All requests to the city: {place(num, calls)}""")
            st.caption(reason)
    st.caption("The reasons are guesses that fit the numbers. We have not tested them.")
    st.markdown("**Picked by a rule instead.** These wards are furthest from the street flooding reports we would expect from their pipes, crowding and residents.")
    left, right = st.columns(2)
    for col, title, s in [(left, "More reports than expected", odd.head(3)), (right, "Fewer reports than expected", odd.tail(3).iloc[::-1])]:
        col.markdown(f"{title}\n" + "".join(f"\n- {w.ward_name}: {w.flood_per_1k:.1f} per 1,000 a year, expected {w.flood_per_1k_expected:.1f}" for w in s.itertuples()))

details.caption("44 wards, 2010 to 2016. Terrain is from a 2023 survey. Demographics average the 2011 and 2016 census. Patterns between wards, not causes and not households.")

low = {c: link("flood_per_1k", "pct_low_income_lim_at", c)["r"] for c in CONTROL_NAMES}
height = {c: link("flood_per_1k", "elevation_m", c) for c in CONTROL_NAMES}
break_links = links[(links["outcome"] == "breaks_per_km") & (links["controls"] == "none") & (links["group"] == "Demographic")]
strongest, any_break_link = break_links["r"].abs().max(), (break_links["p_adjusted"] < 0.05).any()
a, b, d, c = details.columns(4)
d.metric("Street flooding vs elevation", f"{height['none']['r']:+.2f}")
d.caption(f"{'Clear link' if height['none']['p_adjusted'] < 0.05 else 'Not a clear link'}. "
          f"With density, pipes and 311 use held equal: {height['pipes_density_311use']['r']:+.2f}.")
a.metric("Street flooding vs low income", f"{low['none']:+.2f}", help="Rank correlation: -1 to +1, 0 means no link.")
a.caption("Lower-income wards file fewer flooding complaints per resident.")
b.metric("Same, with overall 311 use held equal", f"{low['pipes_density_311use']:+.2f}")
b.caption("Link mostly goes away. It may reflect who calls 311, not where it floods.")
c.metric("Strongest break link to any demographic", f"{strongest:.2f}")
c.caption("Some links pass the test." if any_break_link else "No demographic measure has a clear link to breaks on its own.")

row = details.columns([2, 2, 2])
risk = row[0].selectbox("Water measure", list(RISKS), format_func=lambda k: RISKS[k][0])
measure = row[1].selectbox("Demographic or terrain", list(LABELS), index=list(LABELS).index("pct_low_income_lim_at"), format_func=LABELS.get)
ward_names = wards.sort_values("ward_name")
picked = row[2].selectbox("Outline a ward", [None, *ward_names["ward_num"]],
                          format_func=lambda n: "None" if n is None else wards.set_index("ward_num").loc[n, "ward_name"])

tab_patterns, tab_forecast, tab_time, tab_ward, tab_limits = details.tabs(
    ["Demographics and terrain", "Break forecast", "Weather and years", "One ward", "Limits"])

with tab_patterns:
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
            st.caption("For this measure the lowest third is used.")
    st.caption("Both: " + (", ".join(both["ward_name"].sort_values()) or "no wards") + ". By chance alone, about 5 of 44 would overlap. "
               "The top third is a simple cutoff, so wards just either side of it are alike.")

    left, right = st.columns(2)
    with left:
        st.subheader("Each ward")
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
        fig.update_yaxes(title=RISKS[risk][0], rangemode="tozero")
        draw(fig, "scatter")
        for name, words in CONTROL_NAMES.items():
            r = link(risk, measure, name)
            st.markdown(f"- {words}: **{r['r']:+.2f}**, {'clear link' if r['p_adjusted'] < 0.05 else 'not clear'} (p {r['p_adjusted']:.3f})")
    with right:
        st.subheader("All measures, before and after")
        g = links[links["outcome"] == risk].pivot(index="label", columns="controls", values="r")[list(CONTROL_NAMES)]
        p = links[links["outcome"] == risk].pivot(index="label", columns="controls", values="p_adjusted")[list(CONTROL_NAMES)]
        kind = links.drop_duplicates("label").set_index("label")["group"]
        order = pd.DataFrame({"kind": kind.reindex(g.index) == "Demographic", "r": g["none"]}).sort_values(["kind", "r"]).index   # terrain last
        g, p = g.loc[order], p.loc[order]
        cells = g.map("{:+.2f}".format) + np.where(p < 0.05, " ●", "")
        fig = go.Figure(go.Heatmap(
            z=g, x=["Nothing<br>held equal", "Same pipes,<br>density", "Same pipes, density,<br>311 use"], y=g.index, text=cells, texttemplate="%{text}",
            textfont=dict(color=INK), colorscale=DIVERGING, zmin=-1, zmax=1, xgap=2, ygap=2, showscale=False,
            hovertemplate="%{y}<br>%{x}<br>%{z:+.2f}<extra></extra>"))
        style(fig, 600)
        fig.update_xaxes(side="top")
        fig.update_layout(margin=dict(t=60))
        draw(fig, "links")
        st.caption("● clear link: under 5% after allowing for neighbouring wards being alike and for testing many measures. "
                   "Red: rises together. Blue: moves opposite. Bottom three rows are terrain.")

    left, right = st.columns(2)
    with left:
        st.subheader("Can it predict wards it never saw?")
        s = T["area_test"][T["area_test"]["outcome"] == risk].iloc[::-1]
        fig = go.Figure(go.Bar(
            x=s["r2"], y=s["features"], orientation="h", marker=dict(color=BLUE, cornerradius=4), width=0.5,
            error_x=dict(type="data", symmetric=False, array=s["r2_high"] - s["r2"], arrayminus=s["r2"] - s["r2_low"], color=INK_SOFT, thickness=1.5),
            customdata=s[["r2_low", "r2_high"]], hovertemplate="%{y}<br>%{x:.2f} (%{customdata[0]:.2f} to %{customdata[1]:.2f})<extra></extra>"))
        style(fig, 330)
        fig.add_vline(x=0, line=dict(color=INK_SOFT, width=1))
        fig.update_xaxes(title="Share of ward differences explained (R²)")
        draw(fig, "area_test")
        st.caption("City cut into 6 areas; each predicted from the other 5. Repeated with 20 cuts; whiskers show the range. "
                   "Below 0 is worse than guessing the average. 'Same' means pipes, density and demographics.")
    with right:
        gap = wards[risk] - wards[f"{risk}_expected"]
        text = (wards["ward_name"] + "<br>Actual " + wards[risk].map(lambda v: fmt(risk, v))
                + "<br>Expected " + wards[f"{risk}_expected"].map(lambda v: fmt(risk, v)))
        st.subheader("Higher or lower than expected")
        draw(ward_map(wards, gap, text, DIVERGING, title="Actual minus predicted from pipes, density, demographics",
                      picked=picked, mid=0, tickformat="+.3~g"), "map_gap")

    st.subheader("Do poorer wards sit lower, and do lower wards flood more?")
    third = pd.qcut(wards["elevation_m"], 3, labels=["Lowest", "Middle", "Highest"])
    panels = [("pct_low_income_lim_at", "Low income", ORANGE), ("flood_per_1k", "Street flooding per 1,000 a year", BLUE),
              ("basement_per_1k", "Basement flooding per 1,000 a year", BLUE), ("storm_per_1k", "Storm basement flooding, 2013-16", BLUE)]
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
    st.caption(f"Middle ward in each third by average elevation. Low income vs elevation: {inc['r']:+.2f}, "
               f"{'a clear link' if inc['p_adjusted'] < 0.05 else 'not a clear link'}. "
               f"Street flooding vs elevation: {height['none']['r']:+.2f}, and {height['pipes_density_311use']['r']:+.2f} "
               "with pipes, density and 311 use held equal.")

with tab_forecast:
    st.markdown("Monthly breaks per ward, from past breaks, pipe age, material and weather. Demographics are left out: they do not help predict breaks.")
    choice = st.radio("2017 winter", ["Mild", "Typical", "Severe"], index=1, horizontal=True)
    s = T["break_scenarios"]
    year_used = int(s.loc[s["scenario"] == choice, "weather_from"].iloc[0])
    f = s[s["scenario"] == choice].groupby(["ward_num", "ward_name", "pipe_km"], as_index=False)["predicted"].sum()
    f["per_km"] = f["predicted"] / f["pipe_km"]
    score = T["break_scores"].set_index(["method", "year"])
    err, rule = score.loc[("predicted", "all")], score.loc[("simple_rule", "all")]
    a, b, c = st.columns(3)
    a.metric(f"Predicted 2017 breaks, {choice.lower()} winter", f"{f['predicted'].sum():,.0f}")
    a.caption(f"Uses {year_used} weather. No 2017 break records exist to check it.")
    b.metric("Average miss, per ward and month", f"{err['mean_error']:.2f} breaks")
    b.caption(f"A simple past-average rule misses by {rule['mean_error']:.2f}.")
    c.metric("Ward ranking match", f"{err['ward_rank_match']:.2f}")
    c.caption(f"Simple rule: {rule['ward_rank_match']:.2f}. Past breaks alone rank wards as well.")
    left, right = st.columns([3, 2])
    with left:
        draw(ward_map(f, f["per_km"], f["ward_name"] + "<br>" + f["predicted"].map("{:.0f} breaks".format) + "<br>" + f["per_km"].map("{:.2f} per km".format),
                      BLUES, height=430, title="Predicted breaks per km, 2017", picked=picked), "map_forecast")
    with right:
        top = f.sort_values("per_km", ascending=False)[["ward_name", "predicted", "per_km"]]
        st.dataframe(top, hide_index=True, height=430, column_config={
            "ward_name": "Ward", "predicted": st.column_config.NumberColumn("Breaks", format="%.0f"),
            "per_km": st.column_config.NumberColumn("Per km", format="%.2f")})
    st.subheader("Checked on past years")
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
    year = st.slider("Year", 2010, 2016, 2014)
    left, right = st.columns([2, 3])
    y = monthly[monthly["year"] == year]
    w = y.groupby(["ward_num", "ward_name", "pipe_km"], as_index=False)["breaks"].sum()
    w["per_km"] = w["breaks"] / w["pipe_km"]
    with left:
        fig = ward_map(w, w["per_km"], w["ward_name"] + "<br>" + w["breaks"].map("{:.0f} breaks".format) + "<br>" + w["per_km"].map("{:.2f} per km".format),
                       BLUES, height=430, title=f"Breaks per km, {year}", picked=picked)
        per_year = monthly[monthly["year"] <= 2016].groupby(["year", "ward_num"]).agg(b=("breaks", "sum"), k=("pipe_km", "first"))
        fig.data[0].update(zmin=0, zmax=float((per_year["b"] / per_year["k"]).max()))      # same scale every year
        draw(fig, "map_year")
    with right:
        c = y.groupby("month").agg(breaks=("breaks", "sum"), cold=("very_cold_days", "first"), thaw=("freeze_thaw_days", "first"),
                                  flood=("flood_requests", "sum"), rain=("precip_mm", "first"), read=("precip_days_read", "first")).reset_index()
        fig = make_subplots(rows=5, cols=1, shared_xaxes=True, vertical_spacing=0.06,
                            subplot_titles=["Breaks, whole city", "Days below -10 °C", "Days crossing 0 °C",
                                            "Flooding complaints, whole city", "Precipitation, mm"])
        for i, (col, color) in enumerate([("breaks", BLUE), ("cold", AQUA), ("thaw", AQUA), ("flood", BLUE), ("rain", AQUA)], 1):
            fig.add_trace(go.Bar(x=MONTHS, y=c[col], marker=dict(color=color, cornerradius=4), width=0.6, showlegend=False,
                                 hovertemplate="%{x}: %{y:.0f}<extra></extra>"), row=i, col=1)
        style(fig, 720)
        fig.update_annotations(font_size=13, x=0, xanchor="left")
        draw(fig, "months")
    st.caption("Weather is one station, Toronto City (downtown), so it is the same for every ward. Precipitation is rain plus melted snow.")
    gaps = c[c["read"] < pd.to_datetime(dict(year=year, month=c["month"], day=1)).dt.days_in_month]
    if len(gaps):
        st.caption("Precipitation has missing days, so these months may read low: "
                   + ", ".join(f"{MONTHS[int(m) - 1]} ({int(n)} days read)" for m, n in zip(gaps["month"], gaps["read"])) + ".")

    st.subheader("Rain and flooding complaints")
    fr = T["flood_by_rain"]
    fig = go.Figure(go.Bar(
        x=fr["rain_two_days"], y=fr["complaints_per_day"], marker=dict(color=BLUE, cornerradius=4), width=0.6,
        text=fr["complaints_per_day"].map("{:.0f}".format), textposition="outside", cliponaxis=False, customdata=fr["days"],
        hovertemplate="%{x}: %{y:.1f} complaints a day<br>%{customdata} days<extra></extra>"))
    style(fig, 340)
    fig.update_xaxes(title="Precipitation that day and the day before")
    fig.update_yaxes(title="Complaints a day, whole city")
    draw(fig, "rain")
    st.caption(f"All years, 2010 to 2016. Only {int(fr['days'].iloc[-1])} days fall in the top group, so its average is rough.")

with tab_ward:
    num = picked if picked is not None else int(wards.sort_values(risk).iloc[-1]["ward_num"])
    me = wards[wards["ward_num"] == num].iloc[0]
    st.subheader(me["ward_name"])
    if picked is None:
        st.caption("Highest ward on the chosen water measure. Pick another above.")
    rank = lambda col: f"Rank {int(wards[col].rank(ascending=False, method='min')[me.name])} of 44"
    cols = st.columns(5)
    for col, (k, title, text) in zip(cols, [
            ("breaks_per_km", "Breaks per km a year", fmt("breaks_per_km", me["breaks_per_km"])),
            ("flood_per_1k", "Street flooding per 1,000", fmt("flood_per_1k", me["flood_per_1k"])),
            ("basement_per_1k", "Basement flooding per 1,000", fmt("basement_per_1k", me["basement_per_1k"])),
            ("all_311_per_1k", "All 311 requests per 1,000", f"{me['all_311_per_1k']:.0f}"),
            ("pct_pipe_pre_1960", "Pipe laid before 1960", f"{me['pct_pipe_pre_1960']:.0%}")]):
        col.metric(title, text)
        col.caption(rank(k))
    left, right = st.columns(2)
    with left:
        h = monthly[(monthly["ward_num"] == num) & (monthly["year"] <= 2016)].groupby("year", as_index=False)["breaks"].sum()
        fig = go.Figure(go.Bar(x=h["year"], y=h["breaks"], marker=dict(color=BLUE, cornerradius=4), width=0.6, hovertemplate="%{x}: %{y:.0f} breaks<extra></extra>"))
        draw(style(fig, 380, title=dict(text="Breaks a year", font=dict(size=14), x=0)), "ward_years")
    with right:
        rows = [(LABELS[m], fmt(m, me[m]), fmt(m, wards[m].median()), int(wards[m].rank(ascending=False, method="min")[me.name])) for m in LABELS]
        st.dataframe(pd.DataFrame(rows, columns=["Measure", "This ward", "Middle ward", "Rank of 44"]), hide_index=True, height=640)

with tab_limits:
    st.markdown("""
- **Flooding means reports.** They show who called, not every flood. Street flooding counts blocked catch basins, road ponding and sidewalk ponding.
- **Basement flooding includes blocked drains.** Many requests are not about rain. Homes without basements cannot report one, so apartment wards read low.
- **Storm flooding is mostly one storm.** About 90% of reports are from 2013. Where the rain fell hardest that July matters, and we have no rain map.
- **Terrain is a ward average.** A few low streets can flood in a high ward, and this cannot show it. Low-lying means over 2 m below the land within 500 m.
- **Overall 311 use is an imperfect check.** Wards may call more because they have more problems, so it can also hide real differences.
- **44 wards is a small sample.** Weak patterns can be missed. Patterns inside a ward are invisible.
- **Pipes are today's pipes.** Replaced pipes show their new age, so older risk may look lower.
- **No break records after 2016.** 2017 predictions cannot be checked.
- **Weather is assumed known.** With average weather instead, the break model does no better than a simple past-average rule.
- **311 use is hard to separate from flooding.** The main check counts all requests, water ones included. Leaving water requests out gives nearly the same result.
- **Height is a ward average.** Drainage areas and small dips were not tested, so height may still matter.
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
    st.subheader("Ward table")
    st.dataframe(wards, hide_index=True)
