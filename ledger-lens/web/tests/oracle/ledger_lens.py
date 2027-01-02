#!/usr/bin/env python3
"""Ledger Lens: exact, conservative reconciliation of two keyed CSV exports."""
import argparse
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

VERSION = "1.0.1"
MAX_SIZE = 64 * 1024 * 1024
MAX_ROWS = 100_000
NUM = re.compile(r"[+-]?[0-9]{1,18}(?:\.[0-9]{1,6})?")
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
EXIT = {"clean": 0, "review": 1, "invalid": 2}

class Invalid(ValueError):
    pass

def integer_units(text, scale):
    value = text.strip()
    if not NUM.fullmatch(value):
        raise Invalid("invalid_amount")
    sign = -1 if value.startswith("-") else 1
    whole, _, frac = value.lstrip("+-").partition(".")
    if len(frac) > scale:
        raise Invalid("excess_decimal_places")
    return sign * (int(whole) * (10 ** scale) + int(frac.ljust(scale, "0") or "0"))

def iso_date(text):
    value = text.strip()
    if not ISO_DATE.fullmatch(value):
        raise Invalid("invalid_date")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise Invalid("invalid_date") from None

def strict_csv_lines(lines, sep):
    """Reject a quote starting inside an unquoted field.
    Python csv.reader(strict=True) otherwise silently accepts this malformed CSV.
    Track quoted fields over physical lines and preserve valid escaped quotes.
    """
    quoted = False
    for line in lines:
        pos = line.find('"')
        while pos != -1:
            if quoted:
                if line[pos + 1:pos + 2] == '"':
                    pos = line.find('"', pos + 2)
                    continue
                quoted = False
            elif pos == 0 or line[pos - 1] == sep:
                quoted = True
            else:
                raise csv.Error("quote in unquoted field")
            pos = line.find('"', pos + 1)
        yield line


def read_csv(path, cols, sep, scale):
    if not path.is_file():
        raise Invalid("not_a_regular_file")
    if path.stat().st_size > MAX_SIZE:
        raise Invalid("input_exceeds_64_mib")
    rows, errors = [], []
    csv.field_size_limit(1_000_000)
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(strict_csv_lines(f, sep), delimiter=sep, strict=True)
        header = next(reader, None)
        if not header or any(not x.strip() or x != x.strip() or "\x00" in x for x in header):
            raise Invalid("invalid_header")
        if len(set(header)) != len(header):
            raise Invalid("duplicate_header")
        if not set(cols) <= set(header):
            raise Invalid("missing_required_column")
        ix = [header.index(c) for c in cols]
        for record, row in enumerate(reader, 2):
            if record - 1 > MAX_ROWS:
                raise Invalid("input_exceeds_100000_records")
            if len(row) != len(header):
                errors.append({"record": record, "code": "column_count_mismatch"})
                continue
            raw_key, amount, day = (row[i] for i in ix)
            key = raw_key.strip()
            if not key or any(ord(c) < 32 or ord(c) == 127 for c in raw_key):
                errors.append({"record": record, "code": "invalid_key"})
                continue
            try:
                rows.append((key, record, integer_units(amount, scale), iso_date(day)))
            except Invalid as exc:
                errors.append({"record": record, "code": str(exc)})
    if not rows and not errors:
        raise Invalid("input_has_no_records")
    return rows, errors

def load_side(path, cols, sep, scale, side):
    try:
        data, errs = read_csv(path, cols, sep, scale)
        return data, [{"side": side, **e} for e in errs]
    except UnicodeError:
        return [], [{"side": side, "code": "invalid_utf8"}]
    except csv.Error:
        return [], [{"side": side, "code": "malformed_csv"}]
    except OSError:
        return [], [{"side": side, "code": "cannot_read_input"}]
    except Invalid as exc:
        return [], [{"side": side, "code": str(exc)}]

def reconcile(left, right, date_window, include_keys):
    l, r = defaultdict(list), defaultdict(list)
    for key, record, amount, day in left:
        l[key].append((record, amount, day))
    for key, record, amount, day in right:
        r[key].append((record, amount, day))
    groups, counts, contributions = [], Counter(), Counter()
    for key in sorted(set(l) | set(r)):
        a, b = l[key], r[key]
        la, rb = sum(x[1] for x in a), sum(x[1] for x in b)
        delta = la - rb
        if len(a) > 1 or len(b) > 1:
            status = "ambiguous_duplicate"
        elif not b:
            status = "left_only"
        elif not a:
            status = "right_only"
        else:
            amount_diff = delta != 0
            date_diff = abs((a[0][2] - b[0][2]).days) > date_window
            status = ("amount_and_date_mismatch" if amount_diff and date_diff else
                      "amount_mismatch" if amount_diff else "date_mismatch" if date_diff else "matched")
        counts[status] += 1
        contributions[status] += delta
        result = {
            "left_records": [x[0] for x in a],
            "right_records": [x[0] for x in b],
            "left_minor_units": str(la),
            "right_minor_units": str(rb),
            "delta_minor_units": str(delta),
            "status": status,
        }
        if len(a) == 1 and len(b) == 1:
            result["date_delta_days"] = (a[0][2] - b[0][2]).days
        if include_keys:
            result["key"] = key
        groups.append(result)
    left_total, right_total = sum(x[2] for x in left), sum(x[2] for x in right)
    gap = left_total - right_total
    assert sum(contributions.values()) == gap
    return {
        "status": "clean" if counts["matched"] == len(groups) else "review",
        "records": {"left": len(left), "right": len(right)},
        "groups": groups,
        "summary": {
            "group_counts": dict(sorted(counts.items())),
            "left_total_minor_units": str(left_total),
            "right_total_minor_units": str(right_total),
            "gap_minor_units": str(gap),
            "gap_contributions_minor_units": {k: str(v) for k, v in sorted(contributions.items())},
            "conservation_verified": True,
        },
    }

def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version=VERSION)
    p.add_argument("left", type=Path)
    p.add_argument("right", type=Path)
    for side in ("left", "right"):
        p.add_argument(f"--{side}-key", default="reference")
        p.add_argument(f"--{side}-amount", default="amount")
        p.add_argument(f"--{side}-date", default="date")
        p.add_argument(f"--{side}-delimiter", choices=["comma", "semicolon", "tab"], default="comma")
    p.add_argument("--scale", type=int, choices=range(7), default=2, help="fixed fractional digits; VND often uses 0")
    p.add_argument("--date-window", type=int, default=0, help="maximum absolute date difference in days")
    p.add_argument("--include-keys", action="store_true", help="include raw reference values in private JSON")
    p.add_argument("--output", type=Path, help="new JSON path only; defaults to stdout")
    return p

def main(argv=None):
    p = parser()
    a = p.parse_args(argv)
    if not 0 <= a.date_window <= 366:
        p.error("--date-window must be 0..366")
    if a.left.resolve() == a.right.resolve() or (a.left.exists() and a.right.exists() and os.path.samefile(a.left, a.right)):
        p.error("left and right must be different files")
    seps = {"comma": ",", "semicolon": ";", "tab": "\t"}
    sides = []
    for side in ("left", "right"):
        values = [getattr(a, f"{side}_{name}") for name in ("key", "amount", "date")]
        if len(set(values)) != 3:
            p.error(f"{side} mapping columns must be distinct")
        sides.append(load_side(getattr(a,side), values, seps[getattr(a,f"{side}_delimiter")], a.scale, side))
    errors = sides[0][1] + sides[1][1]
    report = {"tool": "Ledger Lens", "version": VERSION, "scale": a.scale, "date_window_days": a.date_window,
              "raw_keys_in_report": a.include_keys}
    if errors:
        report.update({"status": "invalid", "errors": errors})
    else:
        report.update(reconcile(sides[0][0], sides[1][0], a.date_window, a.include_keys))
    payload = json.dumps(report, ensure_ascii=True, indent=2) + "\n"
    try:
        if a.output:
            with a.output.open("x", encoding="utf-8", newline="\n") as f:
                f.write(payload)
        else:
            sys.stdout.write(payload)
    except OSError:
        print("Ledger Lens: unable to write a new output file.", file=sys.stderr)
        return 2
    return EXIT[report["status"]]

if __name__ == "__main__":
    sys.exit(main())
