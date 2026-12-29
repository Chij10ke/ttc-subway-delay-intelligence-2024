"""Run the complete project from raw data to validated offline dashboard."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    ["-m", "unittest", "discover", "-s", "tests", "-v"],
    ["src/clean_load.py"],
    ["src/build_summary_tables.py"],
    ["src/validate_outputs.py"],
    ["src/make_charts.py"],
    ["src/make_dashboard.py"],
]


if __name__ == "__main__":
    for args in STEPS:
        print("\n>>>", sys.executable, *args, flush=True)
        subprocess.run([sys.executable, *args], cwd=ROOT, check=True)
    print("\nSuccess! Open dashboard/ttc-subway-delays-2024.html in your browser.")
