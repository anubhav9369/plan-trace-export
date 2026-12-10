#!/usr/bin/env python3
"""plan-trace-export: turn an approval trace into a spreadsheet, and back.

A signed-off run leaves a ``trace.jsonl`` (the format from
``plan-trace``: one JSON event per line with ``step_id``, ``ts``,
``modality``, ``kind``, ``ref``, ``note``). JSONL is easy for machines
and awkward for a human reviewer, who usually wants to sort, filter
and comment in a spreadsheet. This tool converts the trace to CSV —
one row per event, one column per field — and can convert it back to
JSONL, so nothing is lost in the round trip.

Usage:
    python3 plan_trace_export.py to-csv <trace.jsonl> [--out FILE]
        [--fields step_id,ts,kind,modality,ref,note] [--json]
    python3 plan_trace_export.py to-jsonl <trace.csv> [--out FILE] [--json]

Exit codes: 0 = converted, 3 = INVALID input (missing file, bad JSON,
event missing ``step_id`` / ``ts``, empty trace, unknown field, CSV
missing its ``step_id`` / ``ts`` columns).

CSV rules: ``ref`` is empty when the event has no evidence file, and
an empty ``ref`` cell becomes ``null`` again on the way back; every
other empty cell becomes ``""``. Values with commas, quotes or
newlines are quoted by the csv module, so they survive the round trip.
Extra keys in a JSON event are dropped unless named in ``--fields``.
"""
import argparse
import csv
import io
import json
import sys

FIELDS = ["step_id", "ts", "kind", "modality", "ref", "note"]
REQUIRED = ["step_id", "ts"]


class InvalidInput(Exception):
    """Raised when the input cannot be converted."""


def read_trace(path):
    """Read trace.jsonl into a list of events, validating each one."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError as e:
        raise InvalidInput("cannot read %s: %s" % (path, e))
    events = []
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as e:
            raise InvalidInput("line %d: bad JSON: %s" % (n, e))
        if not isinstance(event, dict):
            raise InvalidInput("line %d: event is not an object" % n)
        for key in REQUIRED:
            if key not in event or event[key] in (None, ""):
                raise InvalidInput("line %d: event missing %r" % (n, key))
        events.append(event)
    if not events:
        raise InvalidInput("empty trace: %s has no events" % path)
    return events


def to_csv(events, fields):
    """Render events as CSV text with one row per event."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(fields)
    for event in events:
        row = []
        for field in fields:
            value = event.get(field)
            row.append("" if value is None else str(value))
        writer.writerow(row)
    return buf.getvalue()


def from_csv(path):
    """Read a trace CSV back into a list of events."""
    try:
        with open(path, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
    except OSError as e:
        raise InvalidInput("cannot read %s: %s" % (path, e))
    if not rows:
        raise InvalidInput("empty CSV: %s has no header" % path)
    header = rows[0]
    for key in REQUIRED:
        if key not in header:
            raise InvalidInput("CSV header missing required column %r" % key)
    events = []
    for n, row in enumerate(rows[1:], 2):
        if not row or all(cell == "" for cell in row):
            continue
        if len(row) != len(header):
            raise InvalidInput("row %d: %d cells, header has %d"
                               % (n, len(row), len(header)))
        event = {}
        for key, cell in zip(header, row):
            if key == "ref":
                event[key] = cell if cell != "" else None
            else:
                event[key] = cell
        for key in REQUIRED:
            if event[key] == "":
                raise InvalidInput("row %d: event missing %r" % (n, key))
        events.append(event)
    if not events:
        raise InvalidInput("empty CSV: %s has no event rows" % path)
    return events


def to_jsonl(events):
    """Render events as JSONL text, one event per line."""
    return "".join(json.dumps(event, ensure_ascii=False) + "\n"
                   for event in events)


def parse_fields(spec):
    """Parse a --fields list, rejecting names outside FIELDS."""
    fields = [f.strip() for f in spec.split(",") if f.strip()]
    if not fields:
        raise InvalidInput("--fields names no columns")
    unknown = [f for f in fields if f not in FIELDS]
    if unknown:
        raise InvalidInput("unknown field(s): %s (allowed: %s)"
                           % (", ".join(unknown), ", ".join(FIELDS)))
    if len(set(fields)) != len(fields):
        raise InvalidInput("--fields repeats a column: %s" % spec)
    return fields


def report(args, command, path, events, fields=None):
    """Build the conversion report, printed as text or JSON."""
    data = {
        "command": command,
        "input": path,
        "events": len(events),
        "columns": fields if fields is not None else list(events[0].keys()),
    }
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        print("%s: %s — %d events, %d columns"
              % (command.upper(), path, len(events), len(data["columns"])))


def cmd_to_csv(args):
    try:
        fields = parse_fields(args.fields)
        events = read_trace(args.trace)
        text = to_csv(events, fields)
    except InvalidInput as e:
        print("INVALID: %s" % e, file=sys.stderr)
        return 3
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        report(args, "to-csv", args.out, events, fields)
    else:
        sys.stdout.write(text)
    return 0


def cmd_to_jsonl(args):
    try:
        events = from_csv(args.csv)
        text = to_jsonl(events)
    except InvalidInput as e:
        print("INVALID: %s" % e, file=sys.stderr)
        return 3
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        report(args, "to-jsonl", args.out, events)
    else:
        sys.stdout.write(text)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="plan_trace_export.py",
        description="Convert an approval trace between JSONL and CSV.")
    sub = parser.add_subparsers(dest="command", required=True)
    p_csv = sub.add_parser("to-csv", help="trace.jsonl -> trace.csv")
    p_csv.add_argument("trace")
    p_csv.add_argument("--out", default=None)
    p_csv.add_argument("--fields", default=",".join(FIELDS))
    p_csv.add_argument("--json", action="store_true")
    p_csv.set_defaults(func=cmd_to_csv)
    p_jsonl = sub.add_parser("to-jsonl", help="trace.csv -> trace.jsonl")
    p_jsonl.add_argument("csv")
    p_jsonl.add_argument("--out", default=None)
    p_jsonl.add_argument("--json", action="store_true")
    p_jsonl.set_defaults(func=cmd_to_jsonl)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
