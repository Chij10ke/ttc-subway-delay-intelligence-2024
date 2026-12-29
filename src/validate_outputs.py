"""
Validate the summary tables against the verified 2024 results.

Run from the repo root:
    python src/validate_outputs.py

Exits non-zero and prints every mismatch if a number has drifted.
The expected values are fixed reference benchmarks for the 2024 dataset.
"""
import sys
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "dashboard" / "powerbi-data"

failures = []


def check(label, actual, expected):
    ok = actual == expected
    print(f"{'PASS' if ok else 'FAIL'}  {label}: {actual!r} (expected {expected!r})")
    if not ok:
        failures.append(label)


def main() -> int:
    failures.clear()
    kpis = pd.read_csv(DATA / "kpis.csv").set_index("metric")["value"]
    check("total events", int(kpis["Total delay events"]), 26467)
    check("total delay minutes", int(kpis["Total delay minutes"]), 74274)
    check("avg per incident", float(kpis["Avg minutes per incident (all)"]), 2.81)
    check("avg per non-zero incident",
          float(kpis["Avg minutes per non-zero incident"]), 7.91)
    check("zero-minute entries", int(kpis["Zero-minute log entries"]), 17073)

    by_line = pd.read_csv(DATA / "by_line.csv").set_index("line_code")
    check("Line 1 minutes", int(by_line.loc["YU", "delay_minutes"]), 42360)
    check("Line 1 share %", float(by_line.loc["YU", "share_of_minutes_pct"]), 57.0)
    check("Line 2 minutes", int(by_line.loc["BD", "delay_minutes"]), 29168)
    check("by_line minutes sum to total",
          int(by_line["delay_minutes"].sum()), 74274)

    stations = pd.read_csv(DATA / "top10_stations.csv")
    check("top station", stations.iloc[0]["station"], "Kipling Station")
    check("top station minutes", int(stations.iloc[0]["delay_minutes"]), 2222)

    by_hour = pd.read_csv(DATA / "by_hour.csv")
    peak = by_hour.loc[by_hour["delay_minutes"].idxmax()]
    check("peak hour", int(peak["hour"]), 16)
    check("peak hour minutes", int(peak["delay_minutes"]), 4580)
    check("by_hour minutes sum to total",
          int(by_hour["delay_minutes"].sum()), 74274)

    by_day = pd.read_csv(DATA / "by_day.csv")
    worst = by_day.loc[by_day["delay_minutes"].idxmax()]
    check("worst day", worst["day"], "Tuesday")
    check("worst day minutes", int(worst["delay_minutes"]), 12090)
    check("by_day minutes sum to total",
          int(by_day["delay_minutes"].sum()), 74274)

    causes = pd.read_csv(DATA / "top10_causes.csv")
    check("top cause code", causes.iloc[0]["code"], "SUDP")
    check("top cause minutes", int(causes.iloc[0]["delay_minutes"]), 8576)
    check("top cause share %", float(causes.iloc[0]["share_of_minutes_pct"]), 11.5)

    # Verify the scope distinction across the entire cause universe.
    all_causes = pd.read_csv(DATA / "all_causes.csv")
    severity = pd.read_csv(DATA / "top10_severity.csv")
    worst_overall = severity.iloc[0]
    top10_highest = causes.sort_values("severity_rank").iloc[0]
    check("overall highest average cause", worst_overall["code"], "PUTSM")
    check("overall highest average minutes", float(worst_overall["avg_minutes_per_event"]), 129.50)
    check("overall highest average event count", int(worst_overall["events"]), 4)
    check("overall highest average total minutes", int(worst_overall["delay_minutes"]), 518)
    check("highest average among top ten total causes", top10_highest["code"], "MUPR1")
    check("top ten highest average minutes", float(top10_highest["avg_minutes_per_event"]), 76.22)
    check("top ten highest average event count", int(top10_highest["events"]), 32)

    months = pd.read_csv(DATA / "by_month.csv")
    check("twelve months", len(months), 12)
    for name, frame in [("monthly", months), ("cause", all_causes),
                        ("line", by_line), ("hour", by_hour), ("weekday", by_day)]:
        check(f"{name} events reconcile", int(frame["events"].sum()), 26467)
        check(f"{name} minutes reconcile", int(frame["delay_minutes"].sum()), 74274)
    check("Line 2 share", float(by_line.loc["BD", "share_of_minutes_pct"]), 39.3)
    check("Line 1 events", int(by_line.loc["YU", "events"]), 14142)
    check("lowest delay day", by_day.loc[by_day["delay_minutes"].idxmin(), "day"], "Sunday")
    check("lowest delay day minutes", int(by_day["delay_minutes"].min()), 8235)
    check("station top five", stations["delay_minutes"].head(5).tolist(),
          [2222, 2209, 2144, 2093, 2069])
    check("afternoon window share (16–18 inclusive)",
          round(100 * by_hour.loc[by_hour.hour.between(16, 18), "delay_minutes"].sum() / 74274, 1), 16.9)
    check("morning window share (7–9 inclusive)",
          round(100 * by_hour.loc[by_hour.hour.between(7, 9), "delay_minutes"].sum() / 74274, 1), 14.9)
    with sqlite3.connect(ROOT / "data" / "processed" / "ttc.db") as con:
        count, minutes, earliest, latest = con.execute(
            "SELECT COUNT(*), SUM(min_delay), MIN(date), MAX(date) FROM ttc_delays"
        ).fetchone()
    check("database row count", count, 26467)
    check("database total minutes", minutes, 74274)
    check("database start", earliest, "2024-01-01")
    check("database end", latest, "2024-12-31")

    if failures:
        print(f"\n{len(failures)} check(s) failed: {failures}")
        return 1
    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
