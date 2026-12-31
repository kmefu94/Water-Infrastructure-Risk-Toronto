# Data limitations

Gaps and problems in the source data that cannot be fixed on our side. Blanks are left blank, not estimated.

## Coverage in time

| Data | Years | Effect |
|---|---|---|
| Watermain breaks | 1990 to 2016 | No breaks after 2016 |
| 311 requests (cleaned) | 2010 to 2018 | Overlaps with breaks only in 2010 to 2016 |
| Weather | 2010 to 2025 | No weather for breaks before 2010 |
| Ward census | 2011, 2016, 2021 | Three points in time, not yearly |

The main analysis window is **2010 to 2016, on 44 wards**.

311 is cleaned to 2018 by choice, decided December 30, 2026. Breaks end in 2016, so later years add nothing to the main analysis. Raw 311 files run to March 2026 and can be added later. 2021 is missing November and December.

## Ward boundaries

- 311 uses 44 wards to 2017 and 25 wards from 2018. The boundaries moved, not only the names.
- Do not read a change between 2017 and 2018 in one ward as a trend.
- Breaks and pipes have exact locations, so they carry both ward numbers with no estimating.
- 311 requests only have a ward. Converting them from 44 to 25 wards by area is badly off in 8 wards, up to -59% in Toronto Centre. Avoid it.

## Watermain breaks

- The last record is December 31, 2016. The City has not updated the file since July 2019, although it is listed as annual.
- No newer break dataset was found on Toronto Open Data (checked December 30, 2026).
- 311 `Watermain-Possible Break` can stand in for later years, but it is **reported, not confirmed**. In 2010 to 2016 there were 2 to 3 complaints per confirmed break, with a correlation of 0.70 by ward and year. It has a ward only, no exact location.
- `x_coord` and `y_coord` are in an old map system (MTM NAD27). Use `x_2952` / `y_2952` or `longitude` / `latitude`.
- 4 rows had wrong coordinates. Fixed from the City shapefile, see `location_note`.
- 9 rows have a `break_year` that differs from `break_date`. Left as is.
- The file does not say which pipe broke, or its cause.

## Watermains

- 841 pipes have material `UNK` and 14 are blank.
- 815 pipes (1.7%) have no construction year.
- 51 have no diameter and 126 have no measured length. `mapped_length_m` covers every pipe.
- 198 pipes (37 km) are outside Toronto, mostly Thornhill and Milliken stations. They have no ward.
- The file shows pipes as they are today. Pipes replaced after a break carry the new pipe's age and material.

## Weather

- The station is Toronto City (6158355), not Toronto Pearson.
- Rain and snow are not reported separately, wind gusts are not reported. `total_precip_mm` covers rain and snow.
- Precipitation is missing on 144 days. 52 of them are in 2016, mostly January to March, which is break season.
- `snow_on_grnd_cm` is blank on 81% of days. Blank does not always mean no snow.
- One station stands for the whole city, so there is no weather difference between wards.

## 311 requests

- Requests are complaints, not confirmed failures. Some areas may report more than others.
- Flooding complaints follow overall 311 use closely. Demographic links to them may show who reports, not where it floods.
- `Damaged Water Service Box` stops after 2015. Do not read it as a trend.
- `Watercourse Investigation` replaced three narrower types in 2015, so the match is approximate.
- `standard_type` names marked `check` in `311_label_map.csv` are not reviewed yet.

## Ward census

- 2011 income, education, labour, ethnicity and dwelling age come from a voluntary survey, less reliable for small groups.
- The 25-ward 2011 file has only households, dwellings, families, total population and median age. Use the 44-ward rows.
- 2021 occupation codes and multiple-family households do not compare with earlier years.
- 2021 income includes pandemic benefits. Dollars are not adjusted for inflation.
- 2021 Arab and Latin American are swapped in the City file. Corrected here, not confirmed with Statistics Canada.
- 44-ward age counts cover everyone, 25-ward counts cover private households only.

## Neighbourhoods

- The files hold names, codes and boundaries only. There are no income, population or other features.
- That is why demographics come from the ward census. The ward is the level of analysis.
- Breaks and pipes could still be placed in neighbourhoods. 311 and census could not.

## Elevation and basement flooding

- Elevation is from 2023, bare ground. Older flooding may have happened on slightly different land.
- Ward averages hide low streets inside high wards. Smaller areas would test elevation better.
- Basement requests include blocked drains, not only rain. Homes without basements cannot report one.
- Storm requests are about 90% from 2013, mostly one storm. We have no map of where that rain fell.
- Basement data uses 44 wards to 2018. The 311 files switch to 25 wards in 2018.

## Climate scenarios

- City-wide projections. They do not differ by ward.
- Trend rows (up, down, none) are in `climate_trends_clean.csv`, apart from the numbers.
