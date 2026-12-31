"""
Draw the README charts as SVG files. No plotting library needed.

Input : data/transformed_data/dashboard/ (run the other pipeline scripts first)
Output: reports/figures/*.svg
"""
import json
import math
import pandas as pd
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/transformed_data/dashboard"
OUT = ROOT / "reports/figures"

# same colors as dashboard/app.py
BLUE, ORANGE = "#257de0", "#f47230"
INK, SOFT, GRID = "#191919", "#666666", "#ececec"
BLUES = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
ORANGES = ["#fde3d3", "#fac3a3", "#f79c6b", "#f47230", "#cf5716", "#a3410d", "#752c06"]
WIDTH = 900


def text(x, y, words, size=14, color=INK, anchor="start", bold=False, turn=None):
    extra = ' font-weight="600"' if bold else ""
    extra += f' transform="rotate({turn} {x:.1f} {y:.1f})"' if turn else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}"{extra}>{escape(str(words))}</text>'


def line(x1, y1, x2, y2, color=GRID, width=1):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}"/>'


def bar(x, top, width, bottom, color=BLUE):
    """Rounded at the top, flat on the baseline."""
    r = min(4, (bottom - top) / 2)
    return (f'<path d="M{x:.1f},{bottom:.1f} V{top + r:.1f} Q{x:.1f},{top:.1f} {x + r:.1f},{top:.1f} H{x + width - r:.1f} '
            f'Q{x + width:.1f},{top:.1f} {x + width:.1f},{top + r:.1f} V{bottom:.1f} Z" fill="{color}"/>')


def save(name, title, note, height, parts):
    """White background, so it also reads in GitHub dark mode."""
    body = [f'<rect width="{WIDTH}" height="{height}" fill="white"/>', text(24, 34, title, 19, bold=True), text(24, height - 16, note, 12.5, SOFT), *parts]
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" width="{WIDTH}" height="{height}" role="img" '
           f'font-family="Segoe UI, Helvetica, Arial, sans-serif"><title>{escape(title)}</title>\n' + "\n".join(body) + "\n</svg>\n")
    (OUT / f"{name}.svg").write_text(svg, encoding="utf-8", newline="\n")


def shade(share, colors):
    """Blend between the listed colors, like the dashboard maps."""
    at = min(max(share, 0), 1) * (len(colors) - 1)
    i = min(int(at), len(colors) - 2)
    a, b = ([int(c[k:k + 2], 16) for k in (1, 3, 5)] for c in (colors[i], colors[i + 1]))
    return "#" + "".join(f"{round(p + (q - p) * (at - i)):02x}" for p, q in zip(a, b))


def maps(wards):
    shapes = json.loads((DATA / "wards_44.geojson").read_text(encoding="utf-8"))["features"]
    rings = {}
    for f in shapes:
        g = f["geometry"]
        rings[f["properties"]["ward_num"]] = [r for poly in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]) for r in poly]
    points = [p for rs in rings.values() for r in rs for p in r]
    west, east = min(p[0] for p in points), max(p[0] for p in points)
    south, north = min(p[1] for p in points), max(p[1] for p in points)
    squash = math.cos(math.radians((south + north) / 2))        # degrees east are shorter than degrees north
    scale = 370 / ((east - west) * squash)
    tall = (north - south) * scale
    parts = []
    panels = [("pct_low_income_lim_at", "People on low incomes", ORANGES, "{:.0%}"),
              ("high_earner", "Households making $150,000 or more", ORANGES, "{:.0%}"),
              ("elevation_m", "Height of the land", BLUES, "{:.0f} m"),
              ("flood_per_1k", "Street flooding reports per 1,000 residents a year", BLUES, "{:.1f}")]
    for i, (col, title, colors, words) in enumerate(panels):
        left, top = 40 + (i % 2) * 440, 66 + (i // 2) * (tall + 92)
        low, high = wards[col].min(), wards[col].max()
        parts.append(text(left, top, title, 14, bold=True))
        for num, value in wards.set_index("ward_num")[col].items():
            path = " ".join("M" + " L".join(f"{left + (x - west) * squash * scale:.1f},{top + 14 + (north - y) * scale:.1f}" for x, y in r) + " Z" for r in rings[num])
            parts.append(f'<path d="{path}" fill="{shade((value - low) / (high - low), colors)}" stroke="white" stroke-width="0.8" fill-rule="evenodd"/>')
        y = top + tall + 28
        parts += [f'<rect x="{left + 70 + k * 5}" y="{y:.1f}" width="5.5" height="9" fill="{shade(k / 39, colors)}"/>' for k in range(40)]
        parts += [text(left + 62, y + 9, words.format(low), 12, SOFT, "end"), text(left + 280, y + 9, words.format(high), 12, SOFT)]
    save("maps", "Income, height of the land and street flooding reports", "44 Toronto wards, 2010 to 2016. Darker means more, or higher.",
         round(66 + 2 * (tall + 92) + 14), parts)


def two_ways(rates):
    parts = []
    names = ["Wealthiest third", "Middle third", "Poorest third"]
    for i, (col, title) in enumerate([("street_per_1k_people", "Per 1,000 residents a year"), ("street_per_1k_non_water", "Per 1,000 non-water 311 requests")]):
        left, base = 40 + i * 440, 310
        parts += [text(left + 190, 74, title, 14, anchor="middle", bold=True), line(left, base, left + 380, base, SOFT)]
        for k, (name, value) in enumerate(zip(names, rates[col])):
            x, top = left + 25 + k * 125, base - 190 * value / rates[col].max()
            parts += [bar(x, top, 80, base), text(x + 40, top - 8, f"{value:.1f}", 14, anchor="middle"), text(x + 40, base + 20, name, 13, anchor="middle")]
    save("reports_two_ways", "Poorer wards look safer per resident, but about the same per 311 request",
         "Street flooding reports, 44 Toronto wards, 2010 to 2016. Wards grouped by share of people on low incomes.", 370, parts)


def income_link(links):
    s = links[(links["outcome"] == "flood_per_1k") & (links["measure"] == "pct_low_income_lim_at")]
    names = {"Nothing": "Simple comparison", "Pipes and density": "Allowing for: pipes, crowding", "Pipes, density, all 311 requests": "Pipes, crowding, all 311 use",
             "Pipes, density, non-water 311 requests": "Pipes, crowding, non-water 311 use", "Pipes, density, garbage requests only": "Pipes, crowding, garbage requests"}
    at = lambda v: 290 + (v + 1) / 1.6 * 570
    parts = []
    for v in (-1, -0.5, 0, 0.5):
        parts += [line(at(v), 60, at(v), 322, SOFT if v == 0 else GRID), text(at(v), 340, f"{v:g}", 12.5, SOFT, "middle")]
    parts.append(text(at(-0.2), 362, "0 = no link, -1 = strongest", 13, anchor="middle"))
    for k, r in enumerate(s.itertuples()):
        y = 90 + k * 52
        parts += [text(275, y + 5, names[r.held_equal], 14, anchor="end"), line(at(r.r_low), y, at(r.r_high), y, SOFT, 1.5),
                  line(at(r.r_low), y - 5, at(r.r_low), y + 5, SOFT, 1.5), line(at(r.r_high), y - 5, at(r.r_high), y + 5, SOFT, 1.5),
                  f'<circle cx="{at(r.r):.1f}" cy="{y}" r="6" fill="{BLUE}"/>', text(at(r.r), y - 12, f"{r.r:+.2f}", 13, anchor="middle")]
    save("income_link", "The link between low incomes and fewer flooding reports fades once 311 use is counted",
         "Rank correlation, 44 Toronto wards, 2010 to 2016. Lines show the likely range. A line that crosses 0 may mean no link.", 402, parts)


def rain_bars(rain):
    s = rain[(rain["days_used"] == "All days") & (rain["request_group"] == "Street flooding")]
    base, at = 320, lambda v: 320 - v / 120 * 250
    parts = [text(28, 195, "Street flooding reports a day", 13, anchor="middle", turn=-90)]
    for v in range(0, 121, 20):
        parts += [line(80, at(v), 870, at(v), SOFT if v == 0 else GRID), text(70, at(v) + 4, v, 12.5, SOFT, "end")]
    for k, r in enumerate(s.itertuples()):
        x = 105 + k * 130
        parts += [bar(x, at(r.per_day), 80, base), line(x + 40, at(r.low), x + 40, at(r.high), INK, 1.5), line(x + 34, at(r.low), x + 46, at(r.low), INK, 1.5),
                  line(x + 34, at(r.high), x + 46, at(r.high), INK, 1.5), text(x + 48, at(r.per_day) - 7, f"{r.per_day:.0f}", 14, bold=True),
                  text(x + 40, base + 20, r.rain_two_days, 13, anchor="middle"), text(x + 40, base + 38, f"{r.days:,} days", 12, SOFT, "middle")]
    save("rain", "Heavy rain drives street flooding reports. Light rain barely changes them",
         "Whole city, 2010 to 2016. Rain or melted snow that day and the day before. Lines show the likely range.", 402, parts)


def break_forecast(months):
    highest = math.ceil(max(months["high"].max(), months["actual"].max()) / 100) * 100
    x = lambda k: 80 + k * 790 / (len(months) - 1)
    y = lambda v: 330 - v / highest * 235
    parts = [text(28, 212, "Breaks a month", 13, anchor="middle", turn=-90)]
    for v in range(0, highest + 1, 100):
        parts += [line(80, y(v), 870, y(v), SOFT if v == 0 else GRID), text(70, y(v) + 4, v, 12.5, SOFT, "end")]
    parts += [text(x(k), 350, year, 12.5, SOFT, "start") for k, (year, month) in enumerate(zip(months["year"], months["month"])) if month == 1]
    path = lambda col: " ".join(f"{x(k):.1f},{y(v):.1f}" for k, v in enumerate(months[col]))
    around = path("high") + " " + " ".join(reversed(path("low").split()))
    parts.append(f'<polygon points="{around}" fill="{ORANGE}" fill-opacity="0.2"/>')
    parts += [f'<polyline points="{path(c)}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>' for c, color in (("predicted", ORANGE), ("actual", BLUE))]
    parts += [line(80, 64, 104, 64, BLUE, 3), text(110, 69, "Actual", 13), line(180, 64, 204, 64, ORANGE, 3), text(210, 69, "Predicted", 13),
              f'<rect x="300" y="57" width="24" height="14" fill="{ORANGE}" fill-opacity="0.2"/>', text(330, 69, "Expected range", 13)]
    save("break_forecast", "Without knowing the weather, winter water main breaks are hard to predict",
         "Whole city, 2013 to 2016. Predicted from earlier years and average weather. The range aims to hold 8 months in 10.", 392, parts)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    read = lambda name: pd.read_csv(DATA / f"{name}.csv")
    earners = read("ward_census").groupby("ward_num", as_index=False)["pct_income_150k_plus"].mean().rename(columns={"pct_income_150k_plus": "high_earner"})
    maps(read("ward_risk").merge(earners, on="ward_num", validate="one_to_one"))
    two_ways(read("check_rates"))
    income_link(read("check_links"))
    rain_bars(read("check_rain"))
    break_forecast(read("check_intervals"))
    for f in sorted(OUT.glob("*.svg")):
        print(f"{f.relative_to(ROOT)}  {f.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
