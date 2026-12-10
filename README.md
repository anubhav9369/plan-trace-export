# plan-trace-export

Turn an approval trace into a spreadsheet — and back again — so a
human reviewer can sort, filter and comment on a signed-off run
without learning JSONL.

A signed-off run leaves a `trace.jsonl` (the format from
[`plan-trace`](https://github.com/anubhav9369/plan-trace): one JSON
event per line with `step_id`, `ts`, `modality`, `kind`, `ref`,
`note`). JSONL is easy for machines and awkward for a reviewer, who
usually wants a spreadsheet. This tool converts the trace to CSV —
one row per event, one column per field — and can convert it back to
JSONL, so nothing is lost in the round trip.

## What it does

| Command | Result |
|---|---|
| `to-csv` | `trace.csv`: one row per event, header `step_id,ts,kind,modality,ref,note` |
| `to-csv --fields ...` | Same, with only the named columns, in the order given |
| `to-jsonl` | `trace.jsonl` rebuilt from a CSV, event for event |

A `ref` that points nowhere is an empty CSV cell, and an empty `ref`
cell becomes `null` again on the way back. Notes with commas, quotes
or newlines are quoted by the CSV writer, so they survive the round
trip — the example trace proves it: the voice-approval note
(`"yes, send it"`) comes back character-for-character.

## Usage

```bash
python3 plan_trace_export.py to-csv <trace.jsonl> [--out FILE]
    [--fields step_id,ts,kind,modality,ref,note] [--json]
python3 plan_trace_export.py to-jsonl <trace.csv> [--out FILE] [--json]
```

Exit codes: `0` = converted, `3` = INVALID input (missing file, bad
JSON, event missing `step_id` / `ts`, empty trace, unknown `--fields`
name, CSV missing its `step_id` / `ts` columns, ragged CSV row).

## Example

`examples/trace.jsonl` holds one run of 8 events across 3 steps and
2 days; one note contains both a comma and a quote:

```bash
python3 plan_trace_export.py to-csv examples/trace.jsonl \
    --out examples/trace.csv --json
# TO-CSV: examples/trace.csv — 8 events, 6 columns

python3 plan_trace_export.py to-jsonl examples/trace.csv \
    --out examples/roundtrip.jsonl
# TO-JSONL: examples/roundtrip.jsonl — 8 events, 6 columns
```

`examples/roundtrip.jsonl` is identical to `examples/trace.jsonl`,
event for event. `examples/trace-fields.csv` shows the same trace
with only `step_id,ts,kind,note`, and `examples/export-report.json`
holds the `--json` report.

## Tests

Stdlib only, no dependencies:

```bash
python3 -m unittest discover -s tests -v
# 12 tests, all passing
```

Part of the Week 4 (multimodal tracing) toolset for
[BRJP26100123](https://github.com/anubhav9369/trustworthy-agentic-ai)
— building trustworthy AI systems through explainability and
human-in-the-loop control.
