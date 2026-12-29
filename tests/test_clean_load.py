"""Small synthetic examples; the real 2024 baseline is checked separately."""
import sys
import contextlib
import io
import unittest
from pathlib import Path
import tempfile

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clean_load import clean_events, find_input, check_2024_baseline


def event():
    return pd.DataFrame({
        "Date": ["2024-01-01"], "Time": ["16:30"], "Day": [" Monday "],
        "Station": [" Kipling Station "], "Code": [" sudp "],
        "Min Delay": ["0"], "Min Gap": ["4"], "Bound": [None], "Line": [None],
        "Vehicle": ["0001"],
    })


class CleanEventsTests(unittest.TestCase):
    def test_normalization_and_zero_retention(self):
        df = clean_events(event())
        self.assertEqual(len(df), 1)
        self.assertEqual(df.loc[0, "hour"], 16)
        self.assertEqual(df.loc[0, "station"], "KIPLING STATION")
        self.assertEqual(df.loc[0, "code"], "SUDP")
        self.assertEqual(df.loc[0, "min_delay"], 0)
        self.assertTrue(pd.isna(df.loc[0, "line"]))
        self.assertEqual(df.loc[0, "vehicle"], "0001")

    def test_duplicate_records_retained(self):
        self.assertEqual(len(clean_events(pd.concat([event(), event()]))), 2)

    def test_seconds_in_time(self):
        df = event()
        df["Time"] = "06:30:45"
        self.assertEqual(clean_events(df).iloc[0]["hour"], 6)

    def test_wrong_year_rejected(self):
        df = event()
        df["Date"] = "2025-01-01"
        with self.assertRaisesRegex(ValueError, "non-2024"):
            clean_events(df)

    def test_bad_times_rejected(self):
        df = event()
        df["Time"] = "25:99"
        with self.assertRaisesRegex(ValueError, "invalid times"):
            clean_events(df)

    def test_negative_or_missing_delay_rejected(self):
        for value in ["-1", None, "1.5", "n/a"]:
            with self.subTest(value=value):
                df = event()
                df["Min Delay"] = value
                with self.assertRaisesRegex(ValueError, "invalid min_delay"):
                    clean_events(df)

    def test_missing_column_rejected(self):
        with self.assertRaisesRegex(ValueError, "Missing required"):
            clean_events(event().drop(columns=["Code"]))

    def test_day_mismatch_rejected(self):
        df = event()
        df["Day"] = "Tuesday"
        with self.assertRaisesRegex(ValueError, "weekday/date"):
            clean_events(df)

    def test_baseline_difference_rejected(self):
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, "baseline mismatch"):
                check_2024_baseline(clean_events(event()))

    def test_find_input_does_not_select_wrong_year(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "ttc-2025.xlsx").touch()
            (p / "ttc-subway-delay-codes.xlsx").touch()
            with self.assertRaisesRegex(ValueError, "found 0"):
                find_input(p)
            (p / "ttc-2024.xlsx").touch()
            self.assertEqual(find_input(p).name, "ttc-2024.xlsx")
            (p / "ttc-2024.csv").touch()
            with self.assertRaisesRegex(ValueError, "found 2"):
                find_input(p)


if __name__ == "__main__":
    unittest.main()
