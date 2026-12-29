"""Create reproducible dashboard CSVs by executing the documented SQL queries."""
import re
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "ttc.db"
CODES = ROOT / "data" / "raw" / "ttc-subway-delay-codes.xlsx"
OUT = ROOT / "dashboard" / "powerbi-data"
SQL = ROOT / "sql" / "02_analysis_queries.sql"


def load_code_labels() -> pd.DataFrame:
    # Subway lookup codes and descriptions are in columns C/D after two rows.
    raw = pd.read_excel(CODES, header=None, dtype=str)
    pairs = raw.iloc[2:, [2, 3]].dropna().copy()
    pairs.columns = ["code", "description"]
    pairs["code"] = pairs["code"].str.strip().str.upper()
    pairs["description"] = pairs["description"].str.strip()
    if pairs["code"].duplicated().any():
        raise ValueError("Duplicate lookup codes would inflate a join; inspect the source.")
    return pairs


def named_queries():
    parts = re.split(r"(?m)^-- name: (\w+)\s*$", SQL.read_text())
    return dict(zip(parts[1::2], parts[2::2]))


def main():
    if not DB.exists():
        raise FileNotFoundError("Run python src/clean_load.py first.")
    OUT.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB) as con:
        labels = load_code_labels()
        con.execute("DELETE FROM delay_codes")
        labels.to_sql("delay_codes", con, if_exists="append", index=False)
        tables = {name: pd.read_sql_query(query, con)
                  for name, query in named_queries().items()}
        unmatched = con.execute(
            "SELECT COUNT(DISTINCT e.code) FROM ttc_delays e "
            "LEFT JOIN delay_codes c ON e.code=c.code WHERE c.code IS NULL"
        ).fetchone()[0]

    # Preserve the established long-format KPI CSV for Power BI.
    row = tables["kpis"].iloc[0]
    tables["kpis"] = pd.DataFrame([
        ("Total delay events", str(int(row.events))),
        ("Total delay minutes", str(int(row.delay_minutes))),
        ("Avg minutes per incident (all)", f"{row.avg_all:.2f}"),
        ("Avg minutes per non-zero incident", f"{row.avg_positive:.2f}"),
        ("Zero-minute log entries", str(int(row.zero_events))),
        ("Zero-minute share %", f"{row.zero_share:.1f}"),
    ], columns=["metric", "value"])
    tables["top10_stations"]["station"] = tables["top10_stations"]["station"].str.title()
    tables["by_day"]["day"] = tables["by_day"]["day"].str.title()
    tables["top10_causes"] = tables["all_causes"].head(10).copy()
    tables["top10_severity"] = (
        tables["all_causes"].sort_values(["severity_rank", "code"]).head(10).copy()
    )

    for name, frame in tables.items():
        frame.to_csv(OUT / f"{name}.csv", index=False)
    print(f"Exported {len(tables)} SQL-based summary tables to {OUT}")
    print(f"Lookup codes without description: {unmatched}; original code retained.")
    print(f"Totals: {int(row.events):,} events, {int(row.delay_minutes):,} minutes")


if __name__ == "__main__":
    main()
