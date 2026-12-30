# Toronto Subway Delay Intelligence | 2024

An end-to-end analysis of the Toronto Transit Commission's subway delay records, using Python, Pandas, SQL and SQLite to identify where, when and why recorded delay minutes accumulate.

**[Explore the interactive dashboard](https://chij10ke.github.io/ttc-subway-delay-intelligence-2024/)** · [Data source](https://open.toronto.ca/dataset/ttc-subway-delay-data/) · [SQL queries](sql/02_analysis_queries.sql) · [Validation results](TEST-RESULTS.md)

![2024 subway delay summary: line, station, hour and cause rankings](dashboard/preview.png)

*Static summary generated with Matplotlib. The interactive HTML dashboard includes additional analytical views.*

## Executive summary

The analysis covers all 366 days of 2024. It distinguishes recorded events from events with positive delay minutes and measures both cumulative impact and average severity.

| Metric | Result |
| --- | ---: |
| Recorded events | 26,467 |
| Total recorded delay minutes | 74,274 |
| Events with positive delay minutes | 9,394 |
| Events with zero delay minutes | 17,073 |
| Zero-minute share | 64.5% |
| Mean delay, all recorded events | 2.81 min |
| Mean delay, positive-delay events | 7.91 min |

### Key findings

- **Lines:** Line 1 (Yonge–University) accounted for 42,360 minutes (57.0%) and Line 2 (Bloor–Danforth) for 29,168 minutes (39.3%). Together they represented 96.3% of the year's recorded delay minutes.
- **Stations:** Kipling (Line 2) had the highest station–line total, at 2,222 minutes, followed by Bloor (Line 1), at 2,209 minutes, and Eglinton (Line 1), at 2,144 minutes.
- **Time:** The 16:00 hour had the highest total (4,580 minutes). The 16:00–18:59 window accounted for 16.9% of all minutes, compared with 14.9% during 07:00–09:59. Tuesday had the highest weekday total (12,090 minutes); Sunday had the lowest (8,235).
- **Monthly pattern:** May had the largest monthly total, with 7,126 recorded delay minutes.
- **Causes:** Disorderly Patron (SUDP) led by cumulative delay minutes (8,576 minutes, 11.5%, across 3,419 events). Track Switch Failure (PUTSM) had the highest mean across all observed cause codes (129.50 minutes across four events). Priority One (MUPR1) had the highest mean among the ten causes ranked by total minutes (76.22 minutes across 32 events). These are distinct measures of impact and severity.

### Operational considerations

1. Investigate incident prevention and response on Lines 1 and 2, where most recorded delay minutes accumulate.
2. Examine afternoon coverage and the station–line combinations with the largest recorded totals before prioritizing further analysis.
3. Track frequent, high-total causes separately from infrequent, high-severity causes; low event counts make the latter averages sensitive to individual incidents.

These are priorities for investigation, not estimates of intervention effectiveness. Exposure-adjusted comparisons require additional ridership or service-volume data.

## Data and methodology

The source is the City of Toronto Open Data [TTC Subway Delay Data](https://open.toronto.ca/dataset/ttc-subway-delay-data/) collection, including its 2024 event workbook and delay-code lookup.

1. **Extract and validate:** Read source records, normalize column names and text, parse dates and times, derive event hour, validate nonnegative integer durations, and enforce the 2024 reporting scope.
2. **Transform and load:** Retain all 26,467 records in SQLite. Preserve zero-minute records, missing direction or line labels, and duplicate-looking records. Group missing or ambiguous line labels as Other in a separate normalized view.
3. **Analyze with SQL:** Join cause descriptions without discarding unmatched codes. Use grouped queries, common table expressions and window functions to calculate KPIs, line totals, station–line rankings, temporal patterns and cause severity.
4. **Validate:** Reconcile event counts and delay minutes across aggregate tables; compare results with the verified baseline.
5. **Visualize:** Generate chart PNGs, aggregate CSVs suitable for BI exploration, and a standalone HTML/CSS dashboard with 35 independently aggregated reporting scopes.

## Interactive dashboard

The dashboard includes KPI cards, line and station rankings, monthly trends, hourly patterns, a weekday/hour heatmap, cause analysis and scope-specific findings. The layout adapts to narrower screens, with horizontal scrolling inside wide charts, heatmaps and tables.

Choose a line, month, weekday or one of the leading causes to explore the corresponding report. These are independent filters, not combined cross-filtering. The dashboard uses HTML and CSS anchor-based reporting scopes, with a small optional JavaScript enhancement for menu closure and selected-filter emphasis. Filtering and all analytical results also work with JavaScript disabled; no running database or external library is required. Only aggregate results are included in the HTML.

View the hosted dashboard using the link above, or open `dashboard/ttc-subway-delays-2024.html` in a browser after cloning the repository.

## Reproduce the analysis

Requirements: Python 3.10+ and the dependencies in `requirements.txt`.

Download the official 2024 event workbook (the filename must contain `2024`) and the delay-code workbook from the data source. Place them in `data/raw/` and name the lookup `ttc-subway-delay-codes.xlsx`. The event reader supports CSV or XLSX. Use the 2024-compatible code lookup.

From the repository root on macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run_project.py
```

On Windows PowerShell, use `py -m venv .venv` and `.\.venv\Scripts\Activate.ps1` to create and activate the environment, then use the same installation and execution commands.

The pipeline runs unit tests, creates the cleaned CSV and SQLite database, builds and validates the aggregate tables, renders the charts, and generates both the offline dashboard and the GitHub Pages copy. Raw workbooks and generated event-level data are excluded from the repository.

For individual SQL exploration, open `data/processed/ttc.db` and execute the named queries in [sql/02_analysis_queries.sql](sql/02_analysis_queries.sql).

To run only the synthetic tests:

```bash
python -m unittest discover -s tests -v
```

## Repository structure

| Path | Purpose |
| --- | --- |
| `src/clean_load.py` | Data cleaning, validation and SQLite loading |
| `src/build_summary_tables.py` | Cause lookup and SQL summary exports |
| `src/validate_outputs.py` | Reconciliation and analytical baseline checks |
| `src/make_charts.py` | Matplotlib charts and static summary |
| `src/make_dashboard.py` | Independently aggregated HTML reporting scopes |
| `sql/` | Relational schema and analytical queries |
| `tests/` | Synthetic unit tests |
| `dashboard/charts/` | Individual analytical charts |
| `dashboard/powerbi-data/` | BI-compatible, aggregate CSV tables |
| `dashboard/ttc-subway-delays-2024.html` | Standalone interactive dashboard |
| `docs/index.html` | GitHub Pages entry point |
| `data/raw/`, `data/processed/` | Local input and intermediate output directories |
| `run_project.py` | Reproducible pipeline runner |

## Limitations

- The analysis describes the 2024 source records, not all possible service disruptions or current operating conditions.
- Total event delay minutes are not passenger-level wait times or ridership-adjusted reliability rates. Event exposure and service frequency are not available in these data.
- Station names preserve source abbreviations; rankings use station–line pairs. Missing and ambiguous lines are reported as Other.
- Zero-minute entries are retained. Duplicate-looking records are also retained because the source does not provide a unique incident ID.
- Mean delay for a low-frequency cause can be dominated by a single event. Both event counts and total minutes accompany severity comparisons.
- Cause codes are interpreted using the 2024-compatible lookup; no cross-year cause comparison is made.

## Author

Emmanuel Chijioke
