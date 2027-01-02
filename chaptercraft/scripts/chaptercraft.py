#!/usr/bin/env python3
"""Validate video marker CSV and prepare description-ready chapter timestamps."""
import argparse
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

MAX_BYTES = 8 * 1024 * 1024
MAX_CHAPTERS = 10_000
MAX_SECONDS = 359_999  # up to 99:59:59 (not a claim about platform limits)

class Invalid(ValueError):
    pass

def timestamp_ms(value):
    value = value.strip()
    if len(value) > 20:
        raise Invalid("timestamp is too long")
    # decimal seconds, M:SS[.mmm], or H:MM:SS[.mmm]
    # MM:SS may use >59 minutes; HH:MM:SS requires minutes <60.
    parts = value.split(":")
    if len(parts) > 3:
        raise Invalid("use seconds, M:SS or H:MM:SS; frame codes unsupported")
    match = re.fullmatch(r"([0-9]+)(?:\.([0-9]{1,3}))?", parts[-1])
    if not match or any(not re.fullmatch(r"[0-9]+", p) for p in parts[:-1]):
        raise Invalid("invalid timestamp; use seconds, M:SS or H:MM:SS")
    whole = int(match[1])
    millis = int((match[2] or "").ljust(3, "0"))
    if len(parts) > 1:
        if whole >= 60 or len(match[1]) != 2:
            raise Invalid("clock seconds must be two digits, 00 to 59")
        minutes = int(parts[-2])
        if len(parts) == 3:
            if minutes >= 60 or len(parts[-2]) != 2:
                raise Invalid("clock minutes must be two digits, 00 to 59")
            whole += 3600 * int(parts[0])
        whole += 60 * minutes
    result = 1000 * whole + millis
    if result > 1000 * MAX_SECONDS + 999:
        raise Invalid("timestamp exceeds supported 99:59:59.999")
    return result

def stamp(seconds):
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

def title_valid(value):
    if not isinstance(value, str):
        raise Invalid("title required")
    # Reject embedded line breaks or invisible controls rather than silently clean.
    if any(ch in "\r\n\u2028\u2029" or unicodedata.category(ch) in ("Cc", "Cs") for ch in value):
        raise Invalid("title contains control or line-separator characters")
    title = value.strip()
    # A title composed only of formatting/zero-width characters is not
    # meaningful. Preserve joiners and variation selectors in normal text.
    if not title or not any(not ch.isspace() and unicodedata.category(ch) not in ("Cf", "Mn", "Me") for ch in title):
        raise Invalid("empty title or no visible title characters")
    if len(title) > 500:
        raise Invalid("title longer than supported 500 characters")
    return title

def strict_csv_lines(lines):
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
            elif pos == 0 or line[pos - 1] == ",":
                quoted = True
            else:
                raise csv.Error("quote in unquoted field")
            pos = line.find('"', pos + 1)
        yield line


def read_csv(path):
    if not path.is_file() or path.is_symlink():
        raise Invalid("markers must be an existing non-symlink regular file")
    with path.open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise Invalid("CSV larger than 8 MiB")
    text = raw.decode("utf-8-sig")
    # StringIO preserves quoting and line endings, including multiline titles
    # that are subsequently rejected by title_valid.
    import io
    reader = csv.reader(strict_csv_lines(io.StringIO(text, newline="")), strict=True)
    header = next(reader, None)
    if header is None or set(header) != {"start", "title"} or len(header) != 2:
        raise Invalid("CSV header must contain exactly start,title (either order)")
    starts, titles = header.index("start"), header.index("title")
    rows, errors = [], []
    for row in reader:
        line = reader.line_num
        if len(rows) + len(errors) >= MAX_CHAPTERS:
            raise Invalid("more than 10,000 chapter rows")
        if len(row) != 2:
            errors.append(f"CSV line {line}: expected exactly two fields")
            continue
        try:
            rows.append({"line": line, "original_start": row[starts], "raw_ms": timestamp_ms(row[starts]),
                         "title": title_valid(row[titles])})
        except Invalid as exc:
            errors.append(f"CSV line {line}: {exc}")
    return rows, errors

def evaluate(rows, duration_ms, fractional, errors):
    warnings = []
    if duration_ms <= 0:
        errors.append("duration must be positive")
    if len(rows) < 3:
        errors.append("at least three valid chapters are required")
    if rows and rows[0]["raw_ms"] != 0:
        errors.append("first marker must be exactly 00:00")
    previous = None
    seen_titles = {}
    for r in rows:
        raw = r["raw_ms"]
        if raw % 1000 and fractional == "reject":
            errors.append(f"CSV line {r['line']}: fractional marker; use --fractional floor explicitly to round down")
        r["start_seconds"] = raw // 1000
        r["rounded_down_ms"] = raw - 1000 * r["start_seconds"]
        if r["rounded_down_ms"] and fractional == "floor":
            warnings.append(f"CSV line {r['line']}: rounded down {r['rounded_down_ms']}ms")
        if raw >= duration_ms:
            errors.append(f"CSV line {r['line']}: starts at or past video end")
        if previous is not None:
            if raw <= previous["raw_ms"]:
                errors.append(f"CSV line {r['line']}: markers must be strictly ascending")
            if r["start_seconds"] - previous["start_seconds"] < 10:
                errors.append(f"CSV line {r['line']}: preceding formatted chapter is shorter than 10 seconds")
            if raw - previous["raw_ms"] < 10_000 and fractional == "floor":
                warnings.append(f"CSV line {r['line']}: original edit marker gap shorter than 10 seconds")
        key = unicodedata.normalize("NFC", r["title"]).casefold()
        if key in seen_titles:
            warnings.append(f"CSV line {r['line']}: title repeats line {seen_titles[key]}")
        seen_titles.setdefault(key, r["line"])
        previous = r
    if rows and duration_ms - rows[-1]["start_seconds"] * 1000 < 10_000:
        errors.append("last formatted chapter must last at least 10 seconds through video end")
    if rows and fractional == "floor" and duration_ms - rows[-1]["raw_ms"] < 10_000:
        warnings.append("original last edit marker is less than 10 seconds before video end")
    for i, r in enumerate(rows):
        r["start"] = stamp(r["start_seconds"])
        r["duration_ms"] = ((rows[i+1]["start_seconds"] * 1000 if i+1 < len(rows) else duration_ms)
                            - r["start_seconds"] * 1000)
    result = {"ok": not errors, "errors": errors, "warnings": warnings, "duration_ms": duration_ms,
              "fractional": fractional, "chapters": rows, "chapters_text": None}
    if result["ok"]:
        result["chapters_text"] = "\n".join(f"{r['start']} {r['title']}" for r in rows) + "\n"
    return result

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="Chaptercraft 1.0.1")
    parser.add_argument("markers", type=Path, help="UTF-8 CSV with start,title column names")
    parser.add_argument("--duration", required=True, help="verified video duration, seconds or clock form")
    parser.add_argument("--fractional", choices=("reject", "floor"), default="reject")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    try:
        duration_ms = timestamp_ms(args.duration)
        rows, errors = read_csv(args.markers)
        report = evaluate(rows, duration_ms, args.fractional, errors)
    except (OSError, UnicodeError, csv.Error, Invalid) as exc:
        report = {"ok": False, "errors": [str(exc)], "warnings": [], "chapters": [], "chapters_text": None}
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=True, indent=2, allow_nan=False))
    else:
        for warning in report["warnings"]:
            print("Warning: " + warning, file=sys.stderr)
        if report["ok"]:
            # UTF-8 even on older Windows shells; ASCII errors still parse normally.
            sys.stdout.buffer.write(report["chapters_text"].encode("utf-8"))
        else:
            for error in report["errors"]:
                print("Error: " + error, file=sys.stderr)
    return 0 if report["ok"] else 1

if __name__ == "__main__":
    sys.exit(main())
