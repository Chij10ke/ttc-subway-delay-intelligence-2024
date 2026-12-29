"""Prepare the official 2024 TTC subway delay file for analysis.

Run from the project root: python src/clean_load.py
Only the 2024 event file is accepted. The separate lookup is not event data.
"""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
YEAR = 2024
EXPECTED_COLUMNS = [
    "date", "time", "day", "station", "code", "min_delay",
    "min_gap", "bound", "line", "vehicle",
]
OUTPUT_COLUMNS = [
    "date", "time", "hour", "day", "station", "code",
    "min_delay", "min_gap", "bound", "line", "vehicle",
]


def find_input(raw_dir=RAW):
    """Require exactly one supported 2024 event file; never choose arbitrary years."""
    files = sorted(
        p for p in raw_dir.iterdir()
        if p.is_file() and p.suffix.lower() in {".csv", ".xlsx"}
        and "2024" in p.stem and "code" not in p.stem.lower()
    )
    if len(files) != 1:
        raise ValueError(
            f"Expected exactly one 2024 delay CSV/XLSX in {raw_dir}; "
            f"found {len(files)}. Keep the delay-code lookup separate."
        )
    return files[0]


def read_input(path):
    """Read identifiers as text so they cannot be accidentally treated as numbers."""
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, dtype=str)
    return pd.read_excel(path, dtype=str)


def clean_events(raw_df):
    """Standardize the source fields, retain legitimate zero-minute records.

    Unexpected invalid event dates, times or delay values raise an error.
    Records and source station/line labels are preserved.
    """
    df = raw_df.copy()
    df.columns = (
        df.columns.str.strip().str.lower()
        .str.replace(" ", "_").str.replace("-", "_")
    )
    missing = set(EXPECTED_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"Missing required source columns: {sorted(missing)}")
    if df.columns.duplicated().any():
        raise ValueError("Column names are duplicated after normalization.")
    df = df[EXPECTED_COLUMNS].copy()

    # Standardize text while preserving actual missing values.
    for col in ["day", "station", "code", "bound", "line"]:
        df[col] = df[col].astype("string").str.strip().str.upper().replace("", pd.NA)

    # Parse dates and enforce the 2024-only scope from the data itself.
    dates = pd.to_datetime(df["date"], format="mixed", errors="coerce")
    bad_dates = dates.isna() | dates.dt.year.ne(YEAR)
    if bad_dates.any():
        raise ValueError(f"{int(bad_dates.sum())} invalid or non-{YEAR} dates; no outputs written.")
    df["date"] = dates.dt.date

    # Derive an hour for analysis. Format both HH:MM and HH:MM:SS consistently.
    times = df["time"].astype("string").str.strip()
    parsed = pd.to_datetime(times, format="%H:%M", errors="coerce")
    fallback = parsed.isna()
    parsed.loc[fallback] = pd.to_datetime(
        times.loc[fallback], format="%H:%M:%S", errors="coerce"
    )
    if parsed.isna().any():
        raise ValueError(f"{int(parsed.isna().sum())} invalid times; no outputs written.")
    df["time"] = times
    df["hour"] = parsed.dt.hour.astype("int64")

    # Validate numeric durations instead of interpreting a blank value as zero.
    for col in ["min_delay", "min_gap"]:
        numeric = pd.to_numeric(df[col], errors="coerce")
        invalid = numeric.isna() | numeric.lt(0) | numeric.mod(1).ne(0)
        if invalid.any():
            raise ValueError(f"{int(invalid.sum())} invalid {col} values; no outputs written.")
        df[col] = numeric.astype("int64")

    # Dates and reported weekdays must agree. Never guess a correction.
    expected_days = dates.dt.day_name().str.upper()
    invalid_day = df["day"].isna() | df["day"].ne(expected_days)
    if invalid_day.any():
        raise ValueError(f"{int(invalid_day.sum())} weekday/date mismatches; no outputs written.")
    if df[["station", "code"]].isna().any().any():
        raise ValueError("Missing station or cause code; inspect the source before continuing.")

    # No unique event ID exists in the source. Keep duplicate-looking records.
    # Preserve missing line/bound labels as missing; classify lines later.
    return df[OUTPUT_COLUMNS].copy()


def check_2024_baseline(df):
    """Stop on unexpected changes to the known official 2024 dataset."""
    nonzero = df.loc[df["min_delay"] > 0, "min_delay"]
    if df.empty:
        raise ValueError("Dataset is empty; no outputs written.")
    checks = {
        "records": (len(df), 26467),
        "first date": (str(df["date"].min()), "2024-01-01"),
        "last date": (str(df["date"].max()), "2024-12-31"),
        "total delay minutes": (int(df["min_delay"].sum()), 74274),
        "zero-minute records": (int(df["min_delay"].eq(0).sum()), 17073),
        "overall mean": (round(df["min_delay"].mean(), 2), 2.81),
        "nonzero mean": (round(nonzero.mean(), 2), 7.91),
    }
    errors = []
    for label, (actual, expected) in checks.items():
        print(f"{'PASS' if actual == expected else 'FAIL'} {label}: {actual} (expected {expected})")
        if actual != expected:
            errors.append(label)
    if errors:
        raise ValueError(f"2024 baseline mismatch: {', '.join(errors)}. Investigate before writing outputs.")


def main():
    path = find_input()
    print(f"Reading {path.name} ...")
    raw_df = read_input(path)
    df = clean_events(raw_df)
    print(f"Input rows: {len(raw_df):,}; output rows: {len(df):,}; dropped: {len(raw_df)-len(df):,}")
    print(f"Missing line values retained: {df['line'].isna().sum():,}")
    print(f"Missing bound values retained: {df['bound'].isna().sum():,}")
    print(f"Identical-looking source rows retained: {raw_df.duplicated().sum():,}")
    check_2024_baseline(df)

    OUT.mkdir(parents=True, exist_ok=True)
    csv_path = OUT / "ttc_delays_clean.csv"
    db_path = OUT / "ttc.db"
    df.to_csv(csv_path, index=False)
    with sqlite3.connect(db_path) as con:
        con.executescript((ROOT / "sql" / "01_create_tables.sql").read_text())
        df.to_sql("ttc_delays", con, if_exists="append", index=False)
    print(f"Wrote {csv_path}")
    print(f"Wrote {db_path} — table ttc_delays")


if __name__ == "__main__":
    main()
