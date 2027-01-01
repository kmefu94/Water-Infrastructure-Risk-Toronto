# Toronto water infrastructure risk: separating complaints from actual risk

**Flooding complaints alone cannot show where Toronto really floods.**

> **Historical data, 2010 to 2016. Not current conditions.** It counts complaints, not measured floods, across Toronto's old 44 wards.

## Goal

I set out to determine flood risk across Toronto, and whether socioeconomic factors, based on where people live, help predict which areas flood the most.

I could not find accurate flooding data. The best open data I found was 311 requests and the City's water main pipe and break records, so I used those as stand-ins. That changed what the project could answer: 311 shows who reported a flood, not every place that flooded.

**What came out of the analysis and testing:**

- **Socioeconomic factors:** no clear evidence that they affect where it floods. Lower-income wards report less street flooding, but most of that link fades once overall 311 use is counted. This data cannot rule an effect in or out.
- **Reporting:** how much an area uses 311 may shape what the city sees. Complaint data can make some areas look safer than they are.
- **Water main breaks:** these are confirmed by the City, not just reported. They rise in cold months and show no clear link to ward income.

## Summary

- **Poorer areas may report less, not flood less.** The poorest third of wards make 37% fewer street flooding reports per resident than the wealthiest third. Per non-water 311 request, the gap is only 5%. This is not proven.
- **Heavy rain drives reports.** After 25 to 50 mm of rain, the city gets 6 times the reports of a dry day. Light rain barely changes them.
- **Elevation shows no reliable link** to flooding reports, using ward averages.
- **Water main breaks are hard to predict ahead.** Without knowing the weather, the model is no better than past averages.
- **What to do:** never rank areas by complaints alone. Check some streets for real flooding.

This page is a text version of the dashboard (`dashboard/app.py`), so it can be read and reviewed without running the app. Numbers come from `data/transformed_data/dashboard/`.

## 1. What do residents report?

|  | What it is | What this project has |
| --- | --- | --- |
| Complaint | Someone told the city about a problem | 22,648 street flooding reports |
| Confirmed failure | The city recorded a broken water main | 7,473 breaks |
| Actual flood | Water was really there, reported or not | No record |

![Four maps of Toronto's 44 wards. Low incomes are most common in the northwest, east and downtown core. High earners cluster in the centre-north and west. Land is highest in the north and lowest by the lake. Street flooding reports are highest in Eglinton-Lawrence (16) and the southwest.](reports/figures/maps.svg)

### Where the counts come from

Cancelled requests are left out of all 311 counts.

| Count | Step | Records |
| --- | --- | --- |
| Street flooding reports | In the 311 files | 23,015 |
| Street flooding reports | Cancelled, removed | -365 |
| Street flooding reports | Repeats at the same second, removed | -2 |
| Street flooding reports | Used on this page | 22,648 |
| Street flooding reports in the rain charts | Used on this page | 22,648 |
| Street flooding reports in the rain charts | On 145 days with a missing rain reading, removed | -810 |
| Street flooding reports in the rain charts | Used, over 2,412 of 2,557 days | 21,838 |
| All 311 requests | In the 311 files | 2,533,392 |
| All 311 requests | Cancelled, removed | -156,658 |
| All 311 requests | No ward given, removed | -1 |
| All 311 requests | Used on this page | 2,376,733 |
| Water main breaks | In the City file, 1990 to 2016 | 35,448 |
| Water main breaks | Before 2010, removed | -27,975 |
| Water main breaks | Used on this page | 7,473 |

One break has a `break_year` that differs from its `break_date`, so counting by `break_year` gives 7,474. This project uses `break_date`.

## 2. Can complaints be trusted to show risk?

Not on their own. Poorest and wealthiest mean the largest and smallest share of people on low incomes. Counts are added up within each third of wards.

| Wards | Street flooding per 1,000 residents a year | Street flooding per 1,000 non-water 311 requests | Basement flooding per 1,000 residents a year | Basement flooding per 1,000 houses a year |
| --- | --- | --- | --- | --- |
| Wealthiest third | 1.53 | 11.9 | 4.51 | 22.1 |
| Middle third | 1.16 | 10.9 | 3.92 | 22.9 |
| Poorest third | 0.96 | 11.3 | 2.49 | 18.1 |

![Two bar charts of street flooding reports. Per 1,000 residents a year: wealthiest third 1.5, middle 1.2, poorest 1.0. Per 1,000 non-water 311 requests: 11.9, 10.9 and 11.3.](reports/figures/reports_two_ways.svg)

"Houses" means homes outside apartment buildings. It is not known which ones have basements.

Scores below are Spearman rank correlations with street flooding reports, from -1 to +1.

| Held equal | Low incomes | Likely range | Adjusted p | High earners | Elevation |
| --- | --- | --- | --- | --- | --- |
| Nothing | -0.66 | -0.82 to -0.41 | 0.006 | +0.53 | -0.35 |
| Pipes and density | -0.56 | -0.78 to -0.23 | 0.024 | +0.52 | -0.28 |
| Pipes, density, all 311 requests | -0.04 | -0.48 to +0.29 | 0.860 | +0.10 | -0.02 |
| Pipes, density, non-water 311 requests | -0.10 | -0.51 to +0.26 | 0.664 | +0.10 | +0.02 |
| Pipes, density, garbage requests only | -0.23 | -0.61 to +0.17 | 0.619 | +0.29 | -0.23 |

![Dot chart of the link between low incomes and street flooding reports. It weakens from -0.66 to -0.56 allowing for pipes and crowding, then to between -0.04 and -0.23 once 311 use is also counted, with ranges that cross zero.](reports/figures/income_link.svg)

**Supports "poorer areas report less":** the income link shrinks once 311 use is held equal, even when every water request is left out of that count.

**Does not support it:**

- The ranges are wide, so a real link could remain.
- People may contact 311 more because their area has more problems.
- Poorer wards make about as many 311 reports per confirmed water main break as others (-0.07).

The data fits reporting bias but does not prove it.

## 3. What in the environment matters?

### Rain

Street flooding reports a day, whole city, by rain or melted snow that day and the day before.

**One extreme storm does not explain the pattern.** 2013 is included in the results. It had an extreme storm in July, so the "Without 2013" rows check the pattern with that year left out. With 25 to 50 mm, reports are about 6 times a dry day either way. The over 50 mm rows rest on very few days: 9 with 2013, 5 without. Storm basement flooding is different: about 90% of those requests are from 2013.

| Days used | Precipitation | Days | Reports a day | Likely range |
| --- | --- | --- | --- | --- |
| All days | No rain | 888 | 5.3 | 4.1 to 6.9 |
| All days | Up to 5 mm | 918 | 5.3 | 4.4 to 6.3 |
| All days | 5 to 10 mm | 260 | 11.8 | 8.1 to 17.2 |
| All days | 10 to 25 mm | 253 | 23.0 | 16.1 to 32.9 |
| All days | 25 to 50 mm | 84 | 32.5 | 27.0 to 38.2 |
| All days | Over 50 mm | 9 | 76.3 | 39.8 to 108.1 |
| May to October | No rain | 533 | 4.5 | 4.0 to 5.0 |
| May to October | Up to 5 mm | 360 | 6.0 | 5.1 to 6.9 |
| May to October | 5 to 10 mm | 131 | 9.1 | 7.6 to 10.8 |
| May to October | 10 to 25 mm | 146 | 19.8 | 14.7 to 26.8 |
| May to October | 25 to 50 mm | 56 | 28.1 | 23.4 to 33.3 |
| May to October | Over 50 mm | 8 | 75.2 | 32.0 to 111.8 |
| November to April | No rain | 355 | 6.4 | 3.4 to 10.2 |
| November to April | Up to 5 mm | 558 | 4.8 | 3.6 to 6.3 |
| November to April | 5 to 10 mm | 129 | 14.4 | 7.5 to 25.3 |
| November to April | 10 to 25 mm | 107 | 27.4 | 14.0 to 47.4 |
| November to April | 25 to 50 mm | 28 | 41.4 | 28.1 to 52.8 |
| November to April | Over 50 mm | 1 | 85.0 | One day only |
| Without 2013 | No rain | 832 | 5.3 | 4.0 to 7.0 |
| Without 2013 | Up to 5 mm | 727 | 5.4 | 4.4 to 6.6 |
| Without 2013 | 5 to 10 mm | 213 | 11.0 | 7.3 to 16.8 |
| Without 2013 | 10 to 25 mm | 215 | 24.1 | 16.0 to 35.2 |
| Without 2013 | 25 to 50 mm | 64 | 31.4 | 25.7 to 37.4 |
| Without 2013 | Over 50 mm | 5 | 83.0 | 17.8 to 137.0 |

![Bar chart of street flooding reports a day by rain over two days: no rain 5, up to 5 mm 5, 5 to 10 mm 12, 10 to 25 mm 23, 25 to 50 mm 33, over 50 mm 76, based on 9 days.](reports/figures/rain.svg)

Requests compared with a dry day, all days:

| Precipitation | Street flooding | Blocked sewer line | Garbage and recycling | All other non-water requests |
| --- | --- | --- | --- | --- |
| No rain | 1.0x | 1.0x | 1.0x | 1.0x |
| Up to 5 mm | 1.0x | 1.2x | 0.9x | 1.0x |
| 5 to 10 mm | 2.2x | 1.2x | 1.0x | 1.0x |
| 10 to 25 mm | 4.4x | 1.6x | 1.0x | 1.2x |
| 25 to 50 mm | 6.2x | 2.5x | 1.0x | 1.2x |
| Over 50 mm | 14.4x | 15.0x | 0.9x | 1.2x |

Only 9 days are over 50 mm, so that group is rough. No exact tipping point was tested.

### Income, elevation and flooding

| Pair | Score | Likely range | Adjusted p | Passes strict test |
| --- | --- | --- | --- | --- |
| Low incomes and street flooding | -0.66 | -0.82 to -0.41 | 0.006 | Yes |
| High earners and street flooding | +0.53 | +0.26 to +0.74 | 0.027 | Yes |
| Low incomes and basement flooding, per resident | -0.44 | -0.63 to -0.19 | 0.173 | No |
| Low incomes and basement flooding, per house | -0.17 | -0.44 to +0.11 | 0.619 | No |
| Elevation and street flooding | -0.35 | -0.58 to -0.05 | 0.246 | No |
| Elevation and basement flooding, per resident | -0.33 | -0.60 to +0.00 | 0.664 | No |
| Elevation and basement flooding, per house | -0.56 | -0.77 to -0.31 | 0.173 | No |
| Low incomes and elevation | +0.18 | -0.12 to +0.46 | 0.215 | No |
| High earners and elevation | -0.34 | -0.57 to -0.05 | 0.173 | No |
| Low incomes and confirmed water main breaks | +0.10 | -0.21 to +0.39 | 0.664 | No |
| Low incomes and 311 break reports per confirmed break | -0.07 | -0.38 to +0.25 | 0.793 | No |

- **Elevation:** ward-average elevation was not a statistically reliable predictor of reported flooding in this dataset. That does not mean elevation is unimportant. A ward average hides local dips.
- **A lead, not a finding:** lower wards report more basement flooding per house. With pipes and density held equal the score weakens to -0.33.
- **Low incomes:** share of people under Statistics Canada's after-tax low-income measure (LIM-AT).
- **High earners:** share of households making $150,000 or more.

Leaving out 2013, the year of the extreme July storm:

| Pair | All years | Without 2013 |
| --- | --- | --- |
| Low incomes and street flooding | -0.66 | -0.65 |
| High earners and street flooding | +0.53 | +0.55 |
| Low incomes and basement flooding, per resident | -0.44 | -0.39 |
| Elevation and basement flooding, per house | -0.56 | -0.60 |

## 4. Can water main breaks be predicted?

Only when the weather is known. Monthly breaks per ward, tested on 2013 to 2016, each year predicted from earlier years.

| Method | Average miss, breaks | Better than simple rule by | Likely range | Ward ranking match |
| --- | --- | --- | --- | --- |
| Simple past-average rule | 1.55 | Baseline | Baseline | 0.86 |
| Full model, real weather | 1.43 | +0.12 | +0.00 to +0.24 | 0.84 |
| Full model, average weather | 1.59 | -0.04 | -0.14 to +0.06 | 0.84 |
| Without today's pipe records | 1.45 | +0.10 | -0.02 to +0.22 | 0.85 |
| Without weather | 1.55 | -0.00 | -0.06 to +0.05 | 0.83 |
| Past breaks and month only | 1.57 | -0.03 | -0.08 to +0.03 | 0.84 |

![Line chart of water main breaks a month, 2013 to 2016, actual against predicted from average weather. Predictions are too low in the winter of 2014 and too high in 2016.](reports/figures/break_forecast.svg)

- With average weather, which is all a real forecast would have, the model does no better than the simple rule.
- Pipe records are today's, so replaced pipes could leak later knowledge into the past. Leaving them out changes little.
- A range meant to hold 80% of city months held 75%. Each year's range comes from the other three test years.
- Forecasts for 2017 cannot be checked, because break records end in 2016.

## What this could mean for the city

| Decision | What this data supports | What it does not |
| --- | --- | --- |
| Where to send drainage crews | Look at complaints next to how much each area uses 311 | Ranking areas by complaints alone |
| When to add 311 and drainage staff | Plan for more calls when over 10 mm of rain is forecast | An exact trigger. This used measured rain, not forecasts |
| Which water mains to fix first | A ward's past breaks are as good a guide as the model | Choosing single pipes. Records do not say which pipe broke |
| How many repair crews for winter | Keep spare capacity, since cold winters bring more breaks | A firm number months ahead |
| What to measure next | Check a sample of streets for flooding, reported or not | Settling the question with more complaint data |

## Surprising wards

Picked by hand as examples. Ranks are out of 44, and 1 is the highest.

| Ward | What is odd | Elevation | Low-income share | Street flooding | Basement flooding | All 311 |
| --- | --- | --- | --- | --- | --- | --- |
| Eglinton-Lawrence (16) | High and wealthy, but the most street flooding reports | 8 | 44 | 1 | 12 | 3 |
| York South-Weston (11) | Poorer, but many flooding reports | 31 | 12 | 9 | 4 | 17 |
| Toronto Centre-Rosedale (28) | The lowest ground, but few flooding reports | 44 | 2 | 32 | 41 | 38 |

Possible reasons, not tested:

- **Eglinton-Lawrence (16):** residents use 311 heavily, and some streets sit in dips.
- **York South-Weston (11):** none known.
- **Toronto Centre-Rosedale (28):** residents use 311 less, and 91% live in apartments.

Picked by a rule: furthest from the street flooding reports expected from pipes, density and demographics. Per 1,000 residents a year.

| Group | Ward | Actual | Expected |
| --- | --- | --- | --- |
| More than expected | Scarborough Centre (37) | 1.52 | 1.02 |
| More than expected | York South-Weston (11) | 1.60 | 1.10 |
| More than expected | Scarborough Southwest (36) | 1.71 | 1.24 |
| Fewer than expected | Scarborough-Rouge River (42) | 0.61 | 1.14 |
| Fewer than expected | Don Valley East (34) | 0.60 | 1.05 |
| Fewer than expected | York Centre (9) | 0.94 | 1.35 |

## All measures tested

Scores with nothing held equal. `*` marks an adjusted p under 0.05.

| Measure | Street flooding | Basement flooding | Storm basement flooding, 2013 to 2016 | Water main breaks per km |
| --- | --- | --- | --- | --- |
| Median household income | +0.50* | +0.15 | +0.08 | -0.05 |
| Low income | -0.66* | -0.44 | -0.38 | +0.10 |
| Unemployment | -0.51* | -0.37 | -0.38 | +0.05 |
| University degree | +0.22 | -0.05 | -0.04 | -0.00 |
| Lives in apartment | -0.32 | -0.15 | +0.03 | +0.06 |
| Single-parent families | -0.17 | +0.14 | +0.17 | +0.02 |
| Age 65 and over | +0.12 | -0.08 | +0.12 | +0.38 |
| Not a visible minority | +0.65* | +0.62 | +0.47 | -0.02 |
| Black | -0.22 | -0.02 | +0.02 | +0.01 |
| East Asian | -0.32 | -0.50 | -0.59 | -0.21 |
| South Asian | -0.43* | -0.51 | -0.52 | -0.06 |
| Southeast Asian | -0.30 | -0.09 | -0.08 | +0.05 |
| Latin American | +0.05 | +0.26 | +0.62 | +0.21 |
| Middle Eastern | -0.51* | -0.66* | -0.34 | +0.39 |
| Average elevation | -0.35 | -0.33 | -0.04 | +0.24 |
| Nearly flat streets | -0.07 | +0.15 | +0.10 | -0.08 |
| Low-lying streets | +0.20 | +0.23 | -0.02 | -0.08 |

Results with controls are in `demographic_links.csv`.

## Predicting street flooding reports in unseen areas

The city is cut into 6 areas, and each is predicted from the other 5. This is repeated with 20 cuts. R² below 0 is worse than guessing the average.

| Features | R² | Range over cuts |
| --- | --- | --- |
| Pipes and density | 0.09 | 0.01 to 0.18 |
| Demographics | 0.44 | 0.21 to 0.55 |
| Terrain | 0.05 | 0.01 to 0.11 |
| Pipes, density, demographics | 0.56 | 0.31 to 0.65 |
| Same + terrain | 0.52 | 0.31 to 0.62 |
| Same + terrain + overall 311 use | 0.48 | 0.24 to 0.66 |

"Same" means pipes, density and demographics.

## Method

- **Unit:** ward, 44-ward model. Demographics average the 2011 and 2016 census.
- **Street flooding:** 311 requests for blocked catch basins, road ponding and sidewalk ponding.
- **Elevation:** ward average over 50 m squares crossed by a water main street, from a 2023 survey.
- **Controls:** share of pipe laid before 1960, share of cast iron pipe, population density, and overall 311 requests per resident.
- **Non-water 311 requests:** everything outside Toronto Water, minus catch basin, ponding, culvert, ditch, road sinking and standing water requests.
- **Likely ranges:** 95% bootstrap, 2,000 redraws. Wards are redrawn for scores, and whole months for rain and forecasts. Ward redraws ignore that neighbours are alike, so those ranges may be too narrow.
- **p-values:** compared with 9,999 random maps as clustered as the real one (Moran spectral randomisation), then adjusted for testing many measures (Benjamini-Hochberg). Sections 2 and 3 adjust across 40 checks, the table of all measures adjusts within each outcome, so the same score can show a different adjusted p.
- **Code:** `pipeline/build_dashboard_data.py`, then `pipeline/analyze_demographics.py`, then `pipeline/train_break_model.py`, then `pipeline/robustness_checks.py`. `pipeline/make_figures.py` draws the charts on this page.

## Scope and limits

| Data | Years covered | Watch out for |
| --- | --- | --- |
| 311 reports | 2010 to 2016 | Shows who contacted the city, not every flood |
| Water main breaks | 2010 to 2016, and earlier years for past averages | The City file stops in 2016. Nothing newer was found |
| Break prediction test | 2013 to 2016 | Four years only |
| Income and residents | Average of 2011 and 2016 | Areas may have changed since |
| Elevation | 2023 survey | A ward average hides low streets inside high wards |
| Pipes | As they are today | Replaced pipes show their new age |

- Not for today's decisions on its own. Pipes, drains, residents and weather may all have changed since 2016.
- Not for streets or homes. Each number covers a whole ward of about 60,000 people.
- Not proof of cause. Two things can move together for other reasons.

- Basement requests include blocked drains. Homes without basements cannot report one.
- About 90% of storm basement requests are from 2013, mostly one storm.
- 44 wards is a small sample, so weak patterns can be missed.
- The 2011 income data comes from a voluntary survey.
- Overall 311 use is hard to separate from flooding, because areas may call more when they have more problems.
- Weather is one station, Toronto City, for all wards.
- Not checked against independent flood records or historical pipe records.

More in [reports/Data_Limitations.md](reports/Data_Limitations.md) and [reports/WardTrans_change_log.txt](reports/WardTrans_change_log.txt).

## Ward data

Flooding and 311 are per 1,000 residents a year. Breaks are per km of pipe a year. Two wards can share a name, so use the number.

| No. | Ward | Elevation, m | Low-income share | High-earner share | Median household income | Street flooding | Basement flooding | All 311 | Breaks per km |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Etobicoke North | 160 | 22.5% | 6.1% | $57,690 | 0.80 | 1.98 | 88 | 0.203 |
| 2 | Etobicoke North | 154 | 19.6% | 9.7% | $61,130 | 1.17 | 4.25 | 137 | 0.243 |
| 3 | Etobicoke Centre | 143 | 12.8% | 18.6% | $77,007 | 1.53 | 3.87 | 141 | 0.295 |
| 4 | Etobicoke Centre | 145 | 13.0% | 19.8% | $74,059 | 1.90 | 3.98 | 144 | 0.285 |
| 5 | Etobicoke-Lakeshore | 116 | 12.3% | 21.6% | $77,556 | 2.14 | 5.41 | 176 | 0.239 |
| 6 | Etobicoke-Lakeshore | 93 | 16.3% | 13.2% | $63,132 | 1.26 | 5.90 | 166 | 0.256 |
| 7 | York West | 149 | 20.8% | 6.5% | $55,222 | 1.22 | 4.35 | 117 | 0.185 |
| 8 | York West | 189 | 29.1% | 3.8% | $45,647 | 0.68 | 1.73 | 72 | 0.133 |
| 9 | York Centre | 172 | 19.4% | 6.4% | $52,638 | 0.94 | 4.65 | 96 | 0.248 |
| 10 | York Centre | 188 | 20.4% | 12.6% | $58,043 | 1.13 | 4.18 | 108 | 0.265 |
| 11 | York South-Weston | 123 | 22.8% | 6.0% | $51,376 | 1.60 | 6.73 | 142 | 0.152 |
| 12 | York South-Weston | 140 | 22.8% | 6.7% | $49,968 | 0.96 | 5.03 | 115 | 0.189 |
| 13 | Parkdale-High Park | 107 | 12.8% | 21.8% | $76,718 | 1.94 | 6.60 | 159 | 0.102 |
| 14 | Parkdale-High Park | 99 | 22.8% | 11.4% | $48,531 | 1.10 | 3.24 | 141 | 0.097 |
| 15 | Eglinton-Lawrence | 176 | 19.5% | 9.8% | $54,192 | 1.35 | 5.47 | 140 | 0.236 |
| 16 | Eglinton-Lawrence | 174 | 9.6% | 37.8% | $103,594 | 2.38 | 5.39 | 182 | 0.218 |
| 17 | Davenport | 139 | 16.2% | 10.7% | $62,869 | 1.46 | 5.90 | 165 | 0.107 |
| 18 | Davenport | 109 | 18.4% | 9.4% | $57,598 | 1.05 | 3.91 | 150 | 0.110 |
| 19 | Trinity-Spadina | 99 | 14.1% | 15.7% | $70,274 | 1.25 | 3.52 | 152 | 0.125 |
| 20 | Trinity-Spadina | 101 | 21.2% | 14.7% | $63,316 | 1.08 | 1.95 | 126 | 0.163 |
| 21 | St. Paul's | 159 | 14.8% | 20.7% | $65,604 | 1.48 | 4.63 | 154 | 0.127 |
| 22 | St. Paul's | 154 | 13.8% | 21.9% | $71,863 | 1.02 | 2.89 | 128 | 0.097 |
| 23 | Willowdale | 182 | 25.4% | 14.1% | $62,491 | 0.76 | 2.21 | 94 | 0.285 |
| 24 | Willowdale | 172 | 21.6% | 16.6% | $66,661 | 1.01 | 1.96 | 114 | 0.273 |
| 25 | Don Valley West | 155 | 12.4% | 34.7% | $94,169 | 1.86 | 3.05 | 169 | 0.178 |
| 26 | Don Valley West | 134 | 27.5% | 13.9% | $57,384 | 0.72 | 1.98 | 75 | 0.194 |
| 27 | Toronto Centre-Rosedale | 113 | 25.0% | 15.9% | $56,342 | 1.04 | 1.76 | 107 | 0.146 |
| 28 | Toronto Centre-Rosedale | 84 | 28.4% | 13.0% | $53,278 | 0.99 | 1.15 | 90 | 0.171 |
| 29 | Toronto-Danforth | 121 | 16.5% | 16.9% | $62,561 | 1.29 | 7.76 | 166 | 0.144 |
| 30 | Toronto-Danforth | 91 | 17.7% | 19.7% | $71,022 | 1.60 | 6.98 | 194 | 0.144 |
| 31 | Beaches-East York | 126 | 21.5% | 11.5% | $58,872 | 1.13 | 6.04 | 158 | 0.159 |
| 32 | Beaches-East York | 102 | 14.6% | 23.6% | $78,506 | 1.44 | 8.30 | 197 | 0.094 |
| 33 | Don Valley East | 169 | 22.1% | 10.7% | $61,251 | 0.83 | 1.23 | 85 | 0.266 |
| 34 | Don Valley East | 148 | 20.9% | 10.7% | $57,714 | 0.60 | 2.19 | 92 | 0.240 |
| 35 | Scarborough Southwest | 152 | 26.7% | 6.1% | $50,728 | 0.99 | 3.96 | 119 | 0.127 |
| 36 | Scarborough Southwest | 155 | 21.1% | 13.8% | $61,416 | 1.71 | 5.71 | 165 | 0.182 |
| 37 | Scarborough Centre | 165 | 20.7% | 7.1% | $56,878 | 1.52 | 4.29 | 132 | 0.141 |
| 38 | Scarborough Centre | 160 | 23.6% | 6.7% | $55,518 | 1.06 | 2.71 | 99 | 0.172 |
| 39 | Scarborough-Agincourt | 184 | 21.8% | 9.2% | $60,086 | 0.70 | 0.75 | 83 | 0.078 |
| 40 | Scarborough-Agincourt | 176 | 23.4% | 8.0% | $54,271 | 0.93 | 1.29 | 83 | 0.165 |
| 41 | Scarborough-Rouge River | 182 | 20.0% | 10.4% | $63,756 | 0.84 | 1.04 | 92 | 0.071 |
| 42 | Scarborough-Rouge River | 158 | 17.4% | 9.7% | $66,864 | 0.61 | 0.81 | 94 | 0.040 |
| 43 | Scarborough East | 139 | 25.1% | 8.9% | $53,960 | 1.28 | 2.22 | 111 | 0.181 |
| 44 | Scarborough East | 110 | 10.9% | 20.8% | $88,541 | 1.69 | 2.04 | 150 | 0.053 |

## How this was built

I am a data analyst with 4+ years of experience, including time series data from water leak detection, and training in machine learning.

**My work**

- I asked an AI tool for project ideas, and it interviewed me about my background before suggesting this topic. I decided how to approach it: which data to use, how to prepare it, and which questions to ask of the results.
- Directed the analysis, and decided what to keep, change and publish.
- Sourced the data from Toronto Open Data and Environment Canada: `pipeline/FetchRawData.ipynb`.
- Profiled and compared the datasets: `reports/Data_Inventory.ipynb`.
- Wrote the early transformation notebooks in pandas, including `pipeline/WardTrans.ipynb`, which turns the ward census sheets into features.
- Cleaned the data in notebooks first, then used Claude to review that work and speed it up. The census data was the messiest.
- Questioned the results. Asking about high incomes as well as low showed that the basement flooding link was fragile. Asking for the counts to be reconciled uncovered cancelled requests being counted inconsistently.

**AI assistance**

I used Claude as a coding tool. I knew the results needed statistical testing. Claude suggested the specific tests and the model. Under my direction it wrote most of the code for the dashboard, statistical tests, break model and charts, and drafted most of this page. It also made later fixes and additions to `WardTrans.ipynb`.

Toronto went from 44 wards to 25 in 2018, so the data needed two sets of ward boundaries. I had Claude help build `WardTransform.ipynb` and the ward matching to save time.

## Run the dashboard

```
pip install -r dashboard/requirements.txt
streamlit run dashboard/app.py
```

Raw and cleaned data are not in this repository. The dashboard tables are.
