"""
Generate analytical charts and a static summary from the aggregate tables.

Run from the repo root after src/build_summary_tables.py:
    python src/make_charts.py

Outputs:
    dashboard/charts/by_line.png, top_stations.png, by_hour.png,
    by_day.png, top_causes.png
    dashboard/preview.png   (static summary)

All images are generated with Matplotlib.
"""
from pathlib import Path
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "dashboard" / "powerbi-data"
CHARTS = ROOT / "dashboard" / "charts"
RED, YELLOW, GREEN, BLUE = "#e31837", "#f8c51c", "#009b77", "#4da3ff"


def barh(ax, labels, values, color, xlabel="Delay minutes (2024)"):
    labels = ["\n".join(textwrap.wrap(str(label), width=34)) for label in labels]
    ax.barh(labels[::-1], values[::-1], color=color)
    ax.set_xlabel(xlabel)
    for i, v in enumerate(values[::-1]):
        ax.text(v, i, f" {v:,}", va="center", fontsize=8)
    ax.set_xlim(0, max(values) * 1.18)
    ax.spines[["top", "right"]].set_visible(False)


def main() -> None:
    CHARTS.mkdir(parents=True, exist_ok=True)
    by_line = pd.read_csv(DATA / "by_line.csv")
    stations = pd.read_csv(DATA / "top10_stations.csv")
    by_hour = pd.read_csv(DATA / "by_hour.csv")
    by_day = pd.read_csv(DATA / "by_day.csv")
    causes = pd.read_csv(DATA / "top10_causes.csv")

    fig, ax = plt.subplots(figsize=(8, 4))
    barh(ax, by_line["line"].tolist(), by_line["delay_minutes"].tolist(), YELLOW)
    ax.set_title("Delay minutes by line — 2024")
    fig.tight_layout(); fig.savefig(CHARTS / "by_line.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    barh(ax, (stations["station"] + " (" + stations["line_code"] + ")").tolist(), stations["delay_minutes"].tolist(), RED)
    ax.set_title("Top 10 stations by delay minutes — 2024")
    fig.tight_layout(); fig.savefig(CHARTS / "top_stations.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(by_hour["hour"], by_hour["delay_minutes"], color=BLUE)
    ax.set_xlabel("Hour of day"); ax.set_ylabel("Delay minutes")
    ax.set_title("Delay minutes by hour — 2024 (peak 16:00)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(CHARTS / "by_hour.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(by_day["day"], by_day["delay_minutes"], color=GREEN)
    ax.set_ylabel("Delay minutes")
    ax.set_title("Delay minutes by day of week — 2024")
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(CHARTS / "by_day.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(11, 7))
    barh(ax, causes["cause"].tolist(), causes["delay_minutes"].tolist(), GREEN)
    ax.set_title("Top 10 causes by delay minutes — 2024")
    fig.tight_layout(); fig.savefig(CHARTS / "top_causes.png", dpi=200); plt.close(fig)

    # Static summary: four complementary views of the annual results.
    fig, axes = plt.subplots(2, 2, figsize=(15, 9))
    kpis = pd.read_csv(DATA / "kpis.csv").set_index("metric")["value"]
    fig.suptitle(
        f"TTC Subway Delays — 2024 | {int(kpis.iloc[0]):,} events · {int(kpis.iloc[1]):,} delay minutes · "
        f"{kpis.iloc[2]:.2f} min/incident ({kpis.iloc[3]:.2f} non-zero)",
        fontsize=13, fontweight="bold",
    )
    barh(axes[0, 0], by_line["line"].tolist(), by_line["delay_minutes"].tolist(), YELLOW)
    axes[0, 0].set_title("By line")
    barh(axes[0, 1], (stations["station"] + " (" + stations["line_code"] + ")").tolist(), stations["delay_minutes"].tolist(), RED)
    axes[0, 1].set_title("Top 10 stations")
    axes[1, 0].bar(by_hour["hour"], by_hour["delay_minutes"], color=BLUE)
    axes[1, 0].set_title("By hour"); axes[1, 0].set_xlabel("Hour")
    barh(axes[1, 1], causes["cause"].head(5).tolist(),
         causes["delay_minutes"].head(5).tolist(), GREEN)
    axes[1, 1].set_title("Top 5 causes")
    fig.text(
        0.01, 0.01,
        "2024 reporting scope only. "
        f"{kpis.iloc[5]:.1f}% of records are 0-minute log entries. Source: City of Toronto Open Data.",
        fontsize=8,
    )
    fig.tight_layout(rect=[0, 0.04, 1, 0.94])
    fig.savefig(ROOT / "dashboard" / "preview.png", dpi=200)
    plt.close(fig)
    print(f"Wrote charts to {CHARTS} and dashboard/preview.png")


if __name__ == "__main__":
    main()
