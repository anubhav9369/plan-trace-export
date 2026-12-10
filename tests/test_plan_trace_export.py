#!/usr/bin/env python3
"""Tests for plan_trace_export.py (stdlib only, run: python3 -m unittest discover -s tests -v)."""
import csv
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import plan_trace_export as pte

MODULE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "plan_trace_export.py")

TRACE = [
    {"step_id": "s1", "ts": "2026-12-08T03:30:00Z", "modality": "text",
     "kind": "propose", "ref": None, "note": "Propose: deploy"},
    {"step_id": "s1", "ts": "2026-12-08T03:31:00Z", "modality": "text",
     "kind": "evidence", "ref": "log.txt",
     "note": 'Log says "ok", 42 lines, no errors'},
]


def run_cli(*args):
    return subprocess.run([sys.executable, MODULE] + list(args),
                          capture_output=True, text=True)


def write_trace(tmp, events):
    path = os.path.join(tmp, "trace.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for event in events:
            f.write(json.dumps(event) + "\n")
    return path


class TestToCsv(unittest.TestCase):
    def test_header_and_rows(self):
        text = pte.to_csv(TRACE, pte.FIELDS)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(rows[0], pte.FIELDS)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1][0], "s1")
        self.assertEqual(rows[1][4], "")  # null ref -> empty cell
        self.assertEqual(rows[2][4], "log.txt")

    def test_fields_subset_reorders_columns(self):
        text = pte.to_csv(TRACE, ["note", "step_id"])
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(rows[0], ["note", "step_id"])
        self.assertEqual(rows[1], ["Propose: deploy", "s1"])

    def test_unknown_field_rejected(self):
        with self.assertRaises(pte.InvalidInput):
            pte.parse_fields("step_id,comment")

    def test_repeated_field_rejected(self):
        with self.assertRaises(pte.InvalidInput):
            pte.parse_fields("step_id,step_id")

    def test_extra_event_keys_dropped_unless_requested(self):
        events = [dict(TRACE[0], reviewer="akhila")]
        text = pte.to_csv(events, pte.FIELDS)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows[0]), 6)
        self.assertNotIn("akhila", text)

    def test_quoted_note_survives_round_trip(self):
        text = pte.to_csv(TRACE, pte.FIELDS)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "trace.csv")
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            back = pte.from_csv(path)
        self.assertEqual(back[1]["note"], 'Log says "ok", 42 lines, no errors')
        self.assertIsNone(back[0]["ref"])
        self.assertEqual(back[0]["note"], "Propose: deploy")


class TestFromCsv(unittest.TestCase):
    def test_missing_step_id_column_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.csv")
            with open(path, "w", encoding="utf-8") as f:
                f.write("ts,kind\n2026-12-08T03:30:00Z,propose\n")
            with self.assertRaises(pte.InvalidInput):
                pte.from_csv(path)

    def test_ragged_row_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.csv")
            with open(path, "w", encoding="utf-8") as f:
                f.write("step_id,ts\ns1\n")
            with self.assertRaises(pte.InvalidInput):
                pte.from_csv(path)


class TestCli(unittest.TestCase):
    def test_to_csv_cli_exit_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            trace = write_trace(tmp, TRACE)
            out = os.path.join(tmp, "out.csv")
            result = run_cli("to-csv", trace, "--out", out, "--json")
            self.assertEqual(result.returncode, 0)
            report = json.loads(result.stdout)
            self.assertEqual(report["events"], 2)
            self.assertEqual(report["columns"], pte.FIELDS)
            self.assertTrue(os.path.exists(out))

    def test_missing_step_id_exits_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            trace = write_trace(tmp, [{"ts": "2026-12-08T03:30:00Z"}])
            result = run_cli("to-csv", trace)
            self.assertEqual(result.returncode, 3)
            self.assertIn("INVALID", result.stderr)

    def test_bad_json_exits_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.jsonl")
            with open(path, "w", encoding="utf-8") as f:
                f.write("{not json}\n")
            result = run_cli("to-csv", path)
            self.assertEqual(result.returncode, 3)

    def test_missing_file_exits_3(self):
        result = run_cli("to-csv", "/no/such/trace.jsonl")
        self.assertEqual(result.returncode, 3)


if __name__ == "__main__":
    unittest.main()
