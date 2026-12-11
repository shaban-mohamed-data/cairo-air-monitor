# Cairo Air & Heat Monitor

One command turns two public APIs into a finished one-page report on the air Cairo breathed
in 2025: 8,760 hourly readings of PM2.5, PM10 and temperature, validated, summarised, charted
and written to a single offline HTML file.

This is the automation I wanted: instead of opening two websites every month and copying
numbers into a spreadsheet, `python scripts/pipeline.py && python scripts/report.py` rebuilds
the whole report with the current data, and the numbers cannot drift from the source.

![Report](outputs/preview.png)

Open `outputs/report.html` in any browser. It is one file, charts embedded, no CDN, no server.

## Headline numbers (Cairo, 2025)

| Metric | Value |
|---|---|
| Hours of data | 8,760 (365 days, zero gaps) |
| Annual mean PM2.5 | 23.6 µg/m³ (WHO annual guideline: 5) |
| Days above the WHO 24-hour guideline (15 µg/m³) | 346 of 365 (94.8%) |
| Worst day | 15 Jan 2025, 68.1 µg/m³ |
| Cleanest day | 15 Nov 2025, 11.0 µg/m³ |
| Highest hourly PM2.5 | 97.7 µg/m³ |
| Mean PM10 | 40.1 µg/m³ |
| Days at 35 °C or hotter | 125 |
| Days hot **and** above the pollution guideline | 123 |
| Mean temperature / hottest hour | 24.2 °C / 44.4 °C on 14 Aug |
| Rain in the year | 14.2 mm |
| Correlation, daily wind speed vs PM2.5 | -0.42 |

## What the data says

**Cairo spends almost the whole year above the WHO guideline.** 346 of 365 days had a 24-hour
mean PM2.5 above 15 µg/m³, and the annual mean of 23.6 µg/m³ is 4.7x the 2021 annual guideline
of 5. Only 19 days came in under the short-term guideline, and they cluster in the windy,
late-autumn weeks.

**Winter is the pollution season, summer is the heat season.** January averages 36.4 µg/m³;
October, the cleanest month, averages 19.4. Temperature runs the other way: the mean goes from
15.0 °C in February to 32.3 °C in July. The two problems overlap in the 123 days that were both
35 °C+ and above the guideline, which is where the health risk compounds.

**The daily cycle peaks before people wake up.** PM2.5 averages 27.8 µg/m³ at 06:00 and 17.5 at
16:00, a 59% swing inside one day. Morning traffic plus a shallow boundary layer, cleared by
afternoon mixing. For anyone planning outdoor work or a run, the data says late afternoon, not
early morning.

**Wind is the main lever.** The correlation between daily mean wind speed and PM2.5 is -0.42:
still days are dirty days. That is also why the spring dust events look different in the
particle sizes: in April the PM10/PM2.5 ratio averages 2.32 against 1.35 in January, coarse
desert dust rather than combustion aerosol.

**Rain barely matters here.** 14.2 mm across the year. Anyone assuming rain washes the air
should look at the numbers first.

## How the pipeline works

```
scripts/pipeline.py      fetch -> validate -> analyse -> write
scripts/report.py        charts + one-page HTML from the written outputs
```

- **fetch** caches both API responses in `data/raw/` (`air_quality.json`, `weather.json`), so a
  rerun is offline and reproducible; `--refresh` re-downloads.
- **validate** counts twelve data-quality problems before anything is fixed: missing hours,
  duplicates, nulls, negative concentrations, PM10 below PM2.5, flat runs longer than 24 hours
  (the signature of a filled or frozen series), impossible temperatures.
- **analyse** builds a daily frame (daily means, exceedance flag, heat flag, dust ratio) and a
  monthly frame, and writes `outputs/clean_hourly.csv`, `outputs/daily_summary.csv`,
  `outputs/data_quality.csv` and `outputs/summary.json`.
- **report** reads only those outputs. Every number and caption on the page is generated from
  `summary.json`, so changing the period or the city rebuilds the report honestly.

Switching city or year is two constants at the top of `scripts/pipeline.py` (`LAT`, `LON`,
`START`, `END`).

## Data quality and limits

The 2025 run came back clean: 8,760 hours expected, 8,760 returned, no duplicates, no missing
hours, no negative concentrations, no PM10 below PM2.5, no flat runs over a day, no impossible
temperatures. The checks are printed to `outputs/data_quality.csv` on every run, so the same
report can prove a bad feed instead of hiding it.

Two limits worth stating plainly:

1. **This is modelled data, not a monitoring station.** Open-Meteo serves CAMS aerosol fields
   and ERA5 weather on a grid (about 11 km for CAMS), interpolated to the point. Patterns,
   comparisons and the hour-of-day cycle are reliable; a single hour is not a measurement, and a
   local station would shift absolute values by a few µg/m³.
2. **The guideline comparison is a comparison, not a health assessment.** "Days above the
   guideline" uses calendar-day means against the WHO 2021 24-hour PM2.5 guideline of 15 µg/m³.
   It does not model exposure, and it says nothing about who was outside.

## Before and after

| | Before | After |
|---|---|---|
| Getting the data | Open two sites, pick the date range, export, paste | `python scripts/pipeline.py` |
| Volume | two CSVs a human has to align by timestamp | 8,760 hours joined, 6 variables, 0 gaps |
| Checks | eyeballing for blanks | 12 automated checks, counted every run |
| Charts | rebuilt by hand in Excel each time | 6 charts from the same JSON |
| Writing it up | retyping numbers into a doc | generated captions, numbers read from the output |
| Time | an afternoon, and stale the moment the month rolls over | 2.4 s cold, 0.4 s from cache |

## Run it

```bash
pip install -r requirements.txt      # pandas, requests, matplotlib
python scripts/pipeline.py --refresh # fetch both APIs, validate, analyse, write outputs (~2s)
python scripts/report.py             # rebuild charts/ and outputs/report.html (~1s)
```

Tested on Python 3.10 with pandas 2.3 and matplotlib 3.10. No API key, no account, no cost:
both endpoints are free for non-commercial use.

## Sources and licence

- Air quality: Open-Meteo Air Quality API (CAMS global atmospheric composition), CC BY 4.0.
  <https://open-meteo.com/en/docs/air-quality-api>
- Weather: Open-Meteo Historical Weather API (ERA5 reanalysis, ECMWF/Copernicus), CC BY 4.0.
  <https://open-meteo.com/en/docs/historical-weather-api>
- Guideline: WHO global air quality guidelines, 2021, PM2.5 24-hour 15 µg/m³ and annual
  5 µg/m³. <https://www.ncbi.nlm.nih.gov/books/NBK574591/table/ch3.tab26/>
- Code in this repository: MIT (see `LICENSE`). The data stays under CC BY 4.0.

## What I would add next

- A forecast check: does tomorrow's wind speed predict tomorrow's PM2.5 well enough to warn the
  day before? The -0.42 correlation says it is worth testing properly.
- A second city (Alexandria) to separate city effects from country-wide dust events.
- A cron job that reruns monthly and diffs the report against the previous one, so the change is
  the story rather than the level.
