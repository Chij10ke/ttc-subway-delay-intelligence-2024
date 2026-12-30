# Validation results

Validation date: December 28, 2026

The full analytical pipeline was rerun using the 2024 TTC event workbook and delay-code lookup. The checks below passed.

## Data validation

| Check group | Passed |
| --- | ---: |
| Synthetic cleaning unit tests | 10/10 |
| Fixed-year dataset baseline assertions | 7/7 |
| Analytical and database reconciliation checks | 49/49 |

The cleaning process retained 26,467 records, from January 1 through December 31, 2024, with no rows dropped. Total recorded delay minutes were 74,274; 17,073 records had zero delay minutes. The mean was 2.81 minutes across all events and 7.91 minutes across positive-delay events.

Event counts and total delay minutes reconcile across the line, hour, weekday, month and cause summary tables. Nine aggregate CSV files were regenerated and matched the previously committed analytical outputs byte for byte.

## Dashboard validation

The SQL-backed dashboard generator reconciled each of its 35 independently aggregated reporting scopes. Static HTML inspection confirmed:

| Component | Count |
| --- | ---: |
| Reporting scopes | 35 |
| KPI cards | 140 |
| Heatmap cells | 5,880 |
| Hourly bars | 840 |

All scope navigation links resolve to unique HTML section IDs. The generated standalone dashboard and GitHub Pages entry point are identical. The dashboard contains no event-level records; reports are selected using ordinary HTML anchor links and CSS.

## Presentation update

The dashboard was regenerated from the validated SQLite database after improvements to the navigation, narrow-screen layout, and source attribution. All 35 reporting scopes were compared with the initial release. KPI markup, line and station rankings, monthly trend charts, individual heatmap cells, hourly bars, cause tables and analytical insights were unchanged.

The small optional navigation script passed syntax checks and mock-DOM tests for menu closure, exclusive menus, active-filter indicators, keyboard dismissal, outside-click dismissal, and annual reset. Aggregation and report selection do not depend on JavaScript.

The initial live version was reviewed in a desktop browser, including its annual view, Line 1 selection, May selection and annual reset. The updated responsive layout and menu transitions still require confirmation in a real browser after deployment.

## Reproducibility

```bash
python -m unittest discover -s tests -v
python run_project.py
```

The full pipeline requires the official source files described in the [README](README.md). Raw workbooks and event-level intermediate outputs are not included in the repository.
