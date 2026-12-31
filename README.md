# Water infrastructure risk in Toronto

**Are income, elevation and flooding connected?**

Wealthier areas report more street flooding. Elevation has no clear connection to flooding reports or to income.

This page is a text version of the dashboard (`dashboard/app.py`), so it can be read and reviewed without running the app. Numbers come from `data/transformed_data/dashboard/`.

**Scope:** 44 Toronto wards, 2010 to 2016. Flooding means **reports residents made to the city**, not measured floods. Results are patterns between wards, not causes, and not about individual households.

## Main results

Scores are Spearman rank correlations, from -1 to +1. 0 means no connection. "Connected" means beyond 0.4 either way, a cutoff for strength chosen by the project owner. It is not a test of certainty. The last column is the stricter test, where under 0.05 is a clear link.

| Pair | Low-income share | High-earner share | Verdict | Adjusted p, low-income share |
| --- | --- | --- | --- | --- |
| Income and street flooding reports | -0.66 | +0.53 | Connected | 0.001 |
| Income and basement flooding reports | -0.44 | +0.21 | Mixed: depends on income measure | 0.105 |
| Income and elevation | +0.18 | -0.34 | No clear connection | 0.226 |

| Pair | Score | Verdict | Adjusted p |
| --- | --- | --- | --- |
| Elevation and street flooding reports | -0.35 | No clear connection | 0.294 |
| Elevation and basement flooding reports | -0.33 | No clear connection | 0.504 |

- **Low-income share:** share of people under Statistics Canada's after-tax low-income measure (LIM-AT).
- **High-earner share:** share of households making $150,000 or more. These scores have not had the stricter test.
- **Basement flooding and income** passes 0.4 on one income measure only, and fails the stricter test. Do not rely on it.

## The street flooding link mostly goes away

Street flooding score, with other ward differences held equal:

| Held equal | Low-income share | Median household income | Elevation |
| --- | --- | --- | --- |
| Nothing | -0.66 (p 0.001) | +0.50 (p 0.034) | -0.35 (p 0.294) |
| Pipes and density | -0.56 (p 0.011) | +0.50 (p 0.054) | -0.28 (p 0.156) |
| Pipes, density and overall 311 use | -0.08 (p 0.905) | -0.08 (p 0.905) | -0.03 (p 0.897) |

Poorer wards contact 311 less about everything. Once overall 311 use is held equal, the income link is close to zero. The link may show who reports, not where it floods. Overall 311 use is an imperfect control: wards may call more because they have more problems.

## Ward groups

Average ward in each third. Reports and requests are per 1,000 residents a year.

| Group | Elevation, m | Street flooding | Basement flooding | All 311 requests |
| --- | --- | --- | --- | --- |
| Lowest third by people on low incomes | 132 | 1.55 | 4.67 | 166 |
| Middle third by people on low incomes | 149 | 1.17 | 4.07 | 139 |
| Highest third by people on low incomes | 147 | 0.96 | 2.53 | 107 |
| Lowest third by high earners | 155 | 1.03 | 3.24 | 116 |
| Middle third by high earners | 141 | 1.07 | 3.44 | 129 |
| Highest third by high earners | 131 | 1.57 | 4.54 | 166 |
| Lowest third by elevation | 106 | 1.37 | 4.75 | 162 |
| Middle third by elevation | 148 | 1.22 | 3.58 | 135 |
| Highest third by elevation | 174 | 1.09 | 2.90 | 115 |

## Surprising wards

Picked by hand as examples. Ranks are out of 44, and 1 is the highest.

| Ward | What is odd | Elevation | Low-income share | Street flooding | Basement flooding | All 311 |
| --- | --- | --- | --- | --- | --- | --- |
| Eglinton-Lawrence (16) | High and wealthy, but the most street flooding reports | 8 | 44 | 1 | 12 | 3 |
| York South-Weston (11) | Poorer, but many flooding reports | 31 | 12 | 9 | 4 | 16 |
| Toronto Centre-Rosedale (28) | The lowest ground, but few flooding reports | 44 | 2 | 32 | 41 | 38 |

Possible reasons, not tested:

- **Eglinton-Lawrence (16):** residents use 311 heavily, and some streets sit in dips.
- **York South-Weston (11):** none known.
- **Toronto Centre-Rosedale (28):** residents use 311 less, and 91% live in apartments.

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
| Same + terrain + overall 311 use | 0.49 | 0.25 to 0.66 |

"Same" means pipes, density and demographics.

## Water main break forecast

Monthly breaks per ward, from past breaks, pipe age, material and weather. Tested on 2013 to 2016, each year predicted from earlier years, using that month's real weather.

| Method | Average miss, breaks per ward and month | Ward ranking match |
| --- | --- | --- |
| Model | 1.43 | 0.84 |
| Simple past-average rule | 1.55 | 0.86 |

The model does not rank wards better than the simple rule. Forecasts for 2017 cannot be checked, because break records end in 2016.

## Rain and street flooding complaints

| Precipitation, that day and the day before | Days | Complaints a day, whole city |
| --- | --- | --- |
| No rain | 888 | 5.3 |
| Up to 5 mm | 918 | 5.3 |
| 5 to 10 mm | 260 | 11.8 |
| 10 to 25 mm | 253 | 23.0 |
| 25 to 50 mm | 84 | 32.5 |
| Over 50 mm | 9 | 76.3 |

## Method

- **Unit:** ward, 44-ward model. Demographics average the 2011 and 2016 census.
- **Street flooding:** 311 requests for blocked catch basins, road ponding and sidewalk ponding.
- **Elevation:** ward average over 50 m squares crossed by a water main street, from a 2023 survey.
- **Controls:** share of pipe laid before 1960, share of cast iron pipe, population density, and overall 311 requests per resident.
- **p-values:** compared with 9,999 random maps as clustered as the real one (Moran spectral randomisation), then adjusted for testing many measures.
- **Code:** `pipeline/build_dashboard_data.py`, then `pipeline/analyze_demographics.py`, then `pipeline/train_break_model.py`.

## Limits

- Reports show who contacted the city, not every flood.
- Basement requests include blocked drains. Homes without basements cannot report one.
- About 90% of storm basement requests are from 2013, mostly one storm.
- Ward averages hide low streets inside high wards.
- 44 wards is a small sample, so weak patterns can be missed.
- The 2011 income data comes from a voluntary survey.
- Pipes are as they are today. Replaced pipes show their new age.
- Known mismatch: the dashboard names the weather station as Toronto Pearson, but `reports/Data_Limitations.md` says Toronto City.

More in [reports/Data_Limitations.md](reports/Data_Limitations.md) and [reports/WardTrans_change_log.txt](reports/WardTrans_change_log.txt).

## Ward data

Flooding and 311 are per 1,000 residents a year. Breaks are per km of pipe a year. Two wards can share a name, so use the number.

| No. | Ward | Elevation, m | Low-income share | High-earner share | Median household income | Street flooding | Basement flooding | All 311 | Breaks per km |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Etobicoke North | 160 | 22.5% | 6.1% | $57,690 | 0.80 | 1.98 | 92 | 0.203 |
| 2 | Etobicoke North | 154 | 19.6% | 9.7% | $61,130 | 1.17 | 4.25 | 144 | 0.243 |
| 3 | Etobicoke Centre | 143 | 12.8% | 18.6% | $77,007 | 1.53 | 3.87 | 147 | 0.295 |
| 4 | Etobicoke Centre | 145 | 13.0% | 19.8% | $74,059 | 1.90 | 3.98 | 150 | 0.285 |
| 5 | Etobicoke-Lakeshore | 116 | 12.3% | 21.6% | $77,556 | 2.14 | 5.41 | 184 | 0.239 |
| 6 | Etobicoke-Lakeshore | 93 | 16.3% | 13.2% | $63,132 | 1.26 | 5.90 | 175 | 0.256 |
| 7 | York West | 149 | 20.8% | 6.5% | $55,222 | 1.22 | 4.35 | 124 | 0.185 |
| 8 | York West | 189 | 29.1% | 3.8% | $45,647 | 0.68 | 1.73 | 77 | 0.133 |
| 9 | York Centre | 172 | 19.4% | 6.4% | $52,638 | 0.94 | 4.65 | 103 | 0.248 |
| 10 | York Centre | 188 | 20.4% | 12.6% | $58,043 | 1.13 | 4.18 | 115 | 0.265 |
| 11 | York South-Weston | 123 | 22.8% | 6.0% | $51,376 | 1.60 | 6.73 | 151 | 0.152 |
| 12 | York South-Weston | 140 | 22.8% | 6.7% | $49,968 | 0.96 | 5.03 | 122 | 0.189 |
| 13 | Parkdale-High Park | 107 | 12.8% | 21.8% | $76,718 | 1.94 | 6.60 | 171 | 0.102 |
| 14 | Parkdale-High Park | 99 | 22.8% | 11.4% | $48,531 | 1.10 | 3.24 | 151 | 0.097 |
| 15 | Eglinton-Lawrence | 176 | 19.5% | 9.8% | $54,192 | 1.35 | 5.47 | 150 | 0.236 |
| 16 | Eglinton-Lawrence | 174 | 9.6% | 37.8% | $103,594 | 2.38 | 5.39 | 194 | 0.218 |
| 17 | Davenport | 139 | 16.2% | 10.7% | $62,869 | 1.46 | 5.90 | 175 | 0.107 |
| 18 | Davenport | 109 | 18.4% | 9.4% | $57,598 | 1.05 | 3.91 | 160 | 0.110 |
| 19 | Trinity-Spadina | 99 | 14.1% | 15.7% | $70,274 | 1.25 | 3.52 | 163 | 0.125 |
| 20 | Trinity-Spadina | 101 | 21.2% | 14.7% | $63,316 | 1.08 | 1.95 | 135 | 0.163 |
| 21 | St. Paul's | 159 | 14.8% | 20.7% | $65,604 | 1.48 | 4.63 | 164 | 0.127 |
| 22 | St. Paul's | 154 | 13.8% | 21.9% | $71,863 | 1.02 | 2.89 | 138 | 0.097 |
| 23 | Willowdale | 182 | 25.4% | 14.1% | $62,491 | 0.76 | 2.21 | 100 | 0.285 |
| 24 | Willowdale | 172 | 21.6% | 16.6% | $66,661 | 1.01 | 1.96 | 122 | 0.273 |
| 25 | Don Valley West | 155 | 12.4% | 34.7% | $94,169 | 1.86 | 3.05 | 181 | 0.178 |
| 26 | Don Valley West | 134 | 27.5% | 13.9% | $57,384 | 0.72 | 1.98 | 81 | 0.194 |
| 27 | Toronto Centre-Rosedale | 113 | 25.0% | 15.9% | $56,342 | 1.04 | 1.76 | 115 | 0.146 |
| 28 | Toronto Centre-Rosedale | 84 | 28.4% | 13.0% | $53,278 | 0.99 | 1.15 | 97 | 0.171 |
| 29 | Toronto-Danforth | 121 | 16.5% | 16.9% | $62,561 | 1.29 | 7.76 | 178 | 0.144 |
| 30 | Toronto-Danforth | 91 | 17.7% | 19.7% | $71,022 | 1.60 | 6.98 | 207 | 0.144 |
| 31 | Beaches-East York | 126 | 21.5% | 11.5% | $58,872 | 1.13 | 6.04 | 169 | 0.159 |
| 32 | Beaches-East York | 102 | 14.6% | 23.6% | $78,506 | 1.44 | 8.30 | 211 | 0.094 |
| 33 | Don Valley East | 169 | 22.1% | 10.7% | $61,251 | 0.83 | 1.23 | 90 | 0.266 |
| 34 | Don Valley East | 148 | 20.9% | 10.7% | $57,714 | 0.60 | 2.19 | 98 | 0.240 |
| 35 | Scarborough Southwest | 152 | 26.7% | 6.1% | $50,728 | 0.99 | 3.96 | 127 | 0.127 |
| 36 | Scarborough Southwest | 155 | 21.1% | 13.8% | $61,416 | 1.71 | 5.71 | 178 | 0.182 |
| 37 | Scarborough Centre | 165 | 20.7% | 7.1% | $56,878 | 1.52 | 4.29 | 142 | 0.141 |
| 38 | Scarborough Centre | 160 | 23.6% | 6.7% | $55,518 | 1.06 | 2.71 | 105 | 0.172 |
| 39 | Scarborough-Agincourt | 184 | 21.8% | 9.2% | $60,086 | 0.70 | 0.75 | 89 | 0.078 |
| 40 | Scarborough-Agincourt | 176 | 23.4% | 8.0% | $54,271 | 0.93 | 1.29 | 88 | 0.165 |
| 41 | Scarborough-Rouge River | 182 | 20.0% | 10.4% | $63,756 | 0.84 | 1.04 | 98 | 0.071 |
| 42 | Scarborough-Rouge River | 158 | 17.4% | 9.7% | $66,864 | 0.61 | 0.81 | 101 | 0.040 |
| 43 | Scarborough East | 139 | 25.1% | 8.9% | $53,960 | 1.28 | 2.22 | 119 | 0.181 |
| 44 | Scarborough East | 110 | 10.9% | 20.8% | $88,541 | 1.69 | 2.04 | 161 | 0.053 |

## Run the dashboard

```
pip install -r dashboard/requirements.txt
streamlit run dashboard/app.py
```

Raw and cleaned data are not in this repository. The dashboard tables are.
