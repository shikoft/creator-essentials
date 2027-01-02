#!/usr/bin/env python3
"""Subtitle Timing QA: local, non-destructive SRT and optional ASS timing checks."""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

MAX_MS = 3_599_999_999
MAX_BYTES = 10_000_000
MAX_SRT_CUES = 100_000
MAX_SRT_ISSUES = 10_000
STAMP = re.compile(r"(\d{2,}):([0-5]\d):([0-5]\d)[,.](\d{3})", re.ASCII)
TIMING = re.compile(r"^\s*(\S+)\s+-->\s+(\S+)([ \t]+.*)?\s*$")
EMBEDDED = re.compile(r"^\s*[\d:,.]+\s+-->\s+[\d:,.]+")
MARKUP_PREFIX = re.compile(r"</?(?:b|i|u|font)(?=>|\s)", re.I)

def strip_markup(payload):
    """Strip the same known tags as before, with a monotonic linear scan.

    A tag prefix must be followed by > or whitespace. Because the old
    pattern stopped at the first >, find that delimiter once; if absent,
    preserve the entire unterminated remainder literally.
    """
    output = []
    pos = 0
    while True:
        match = MARKUP_PREFIX.search(payload, pos)
        if match is None:
            break
        end = payload.find(">", match.end())
        if end < 0:
            break
        if match.start() > pos:
            output.append(payload[pos:match.start()])
        pos = end + 1
    if pos < len(payload):
        output.append(payload[pos:])
    return "".join(output)

def parse_time(value):
    m = STAMP.fullmatch(value)
    if not m or len(m[1]) > 3:
        return None
    h, minute, sec, ms = map(int, m.groups())
    total = ((h * 60 + minute) * 60 + sec) * 1000 + ms
    return total if total <= MAX_MS else None

def fmt(ms):
    return f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}"

def iter_blocks(text):
    """Group cues using blank ASCII space/tab lines, skipping runs in one scan."""
    # No split of the entire file (millions of blank lines can inflate RAM).
    # Find the first blank physical line, then consume the remaining
    # run without allocating regex stack frames per blank line.
    pos = 0
    for match in re.finditer(r"\n[ \t]*\n", text):
        if match.start() < pos:
            continue
        block = text[pos:match.start()]
        if block.strip(" \t\n"):
            yield block.strip("\n")
        pos = match.end()
        # Consume each remaining adjacent blank line without consuming
        # indentation or any text on the next nonblank physical line.
        while pos < len(text):
            nxt = pos
            while nxt < len(text) and text[nxt] in " \t":
                nxt += 1
            if nxt < len(text) and text[nxt] == "\n":
                pos = nxt + 1
            else:
                break
    tail = text[pos:]
    if tail.strip(" \t\n"):
        # Trim only blank physical lines at the end, not payload whitespace.
        lines = tail.strip("\n").split("\n")
        while lines and not lines[-1].strip(" \t"):
            lines.pop()
        if lines:
            yield "\n".join(lines)


def inspect(text, shift=0, cps=17, gap_ms=3000, build_output=True):
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    # Skip initial blank physical lines, preserving intentional indentation.
    text = re.sub(r"\A[ \t\n]*\n", "", text)
    issues, rows, seen, warning_positions = [], [], set(), []
    errors = warnings = cues = 0
    partial = False
    def issue(level, code, cue, message):
        nonlocal errors, warnings
        if level == "error":
            errors += 1
        else:
            warnings += 1
        item = dict(level=level, code=code, cue=cue, message=message)
        if len(issues) < MAX_SRT_ISSUES:
            if level == "warning":
                warning_positions.append(len(issues))
            issues.append(item)
        elif code == "limit":
            issues.append(item)
        elif level == "error" and warning_positions:
            # Prefer structural errors to warnings once detail slots fill.
            issues[warning_positions.pop()] = item
    prev = None
    for n, block in enumerate(iter_blocks(text), 1):
        if n > MAX_SRT_CUES:
            partial = True
            issue("error", "limit", 0, "SRT cue limit (100000) exceeded; remaining input not audited.")
            break
        cues = n
        parts = block.split("\n")
        ident = parts[0].strip()
        if not re.fullmatch(r"[0-9]{1,12}", ident) or int(ident) < 1:
            issue("error", "index", n, "Invalid positive numeric cue index.")
        else:
            num = int(ident)
            if num in seen:
                issue("warning", "duplicate", n, "Duplicate index; not automatically changed.")
            elif num != n:
                issue("warning", "sequence", n, "Index differs from cue position; not changed.")
            seen.add(num)
        payload = "\n".join(parts[2:])
        if "\x00" in block:
            issue("error", "nul", n, "NUL byte is not supported in SubRip text.")
        if not payload.strip():
            issue("error", "text", n, "Cue text is empty.")
        if any(EMBEDDED.match(line) for line in parts[2:]):
            issue("error", "separator", n, "Embedded timing line; check missing blank separator.")
        m = TIMING.fullmatch(parts[1]) if len(parts) > 1 else None
        a, b = (parse_time(m[1]), parse_time(m[2])) if m else (None, None)
        if a is None or b is None:
            issue("error", "timestamp", n, "Malformed timestamp (HH:MM:SS,mmm; hours 0–999).")
            continue
        a += shift
        b += shift
        if not 0 <= a <= MAX_MS or not 0 <= b <= MAX_MS:
            issue("error", "range", n, "Shift puts timestamp outside supported range.")
            continue
        if b <= a:
            issue("error", "duration", n, "End must be after start.")
            continue
        if prev is not None and a < prev:
            issue("warning", "order", n, "Cue starts before previous cue in file order.")
        prev = a
        plain = unicodedata.normalize("NFC", " ".join(strip_markup(payload).split()))
        speed = len(plain) * 1000 / (b - a)
        if speed > cps:
            issue("warning", "speed", n, f"Approx. {speed:.1f} characters/second.")
        rows.append((a, b, n, ident, m[3] or "", payload) if build_output else (a, b, n))
    max_end = None
    for a,b,n,*_ in sorted(rows):
        if max_end is not None and a < max_end:
            issue("warning", "overlap", n, "Overlaps another cue in chronological order.")
        elif max_end is not None and a-max_end > gap_ms:
            issue("warning", "gap", n, f"Gap of {(a-max_end)/1000:.3f} seconds.")
        max_end = b if max_end is None else max(b,max_end)
    if not cues:
        issue("error", "empty", 0, "No cues found.")
    report = dict(cues=cues,errors=errors,warnings=warnings,issues=issues)
    if partial:
        report["partial"] = True
    if errors + warnings > len(issues):
        report["issues_omitted"] = errors + warnings - len(issues)
    output = None if errors or not build_output else "\n\n".join(
        f"{ident}\n{fmt(a)} --> {fmt(b)}{suffix}\n{payload}"
        for a,b,_,ident,suffix,payload in rows
    ) + "\n"
    return report,output

def finite_positive(value):
    import math
    n=float(value)
    if not math.isfinite(n) or n <= 0:
        raise argparse.ArgumentTypeError("must be positive and finite")
    return n

def nonnegative_int(value):
    n=int(value)
    if n < 0:
        raise argparse.ArgumentTypeError("must be nonnegative")
    return n

def print_report(report):
    print(report["file"])
    if "io_error" in report:
        print("  I/O ERROR:",report["io_error"]);return
    print(f"  {report['cues']} cues / {report['errors']} errors / {report['warnings']} warnings")
    for i in report["issues"]:
        where = f" (line {i['line']})" if "line" in i else ""
        print(f"  {i['level'].upper()} cue {i['cue']}{where} [{i['code']}]: {i['message']}")
    if report.get("issues_omitted"):
        print(f"  {report['issues_omitted']} additional issues omitted from details; counts include them.")
    if report.get("format") == "ass":
        for lane in report["lanes"]:
            print(f"  Layer {lane['layer']}, Style {lane['style']!r}: {lane['cues']} valid cues; "
                  f"{lane['same_lane_overlap_cues']} same-lane, "
                  f"{lane['same_layer_other_style_overlap_cues']} same-layer other-style, "
                  f"{lane['other_layer_overlap_cues']} other-layer concurrent starts.")
        print(" ", report["scope"])
    if "output" in report:
        print("  New file:",report["output"])

def main(argv=None):
    # Stable UTF-8 output even under a legacy redirected Windows code page.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version="Subtitle Timing QA 1.1.1")
    p.add_argument("files", nargs="+", type=Path, help="Explicit local SRT or ASS file paths")
    p.add_argument("--format",choices=("auto","srt","ass"),default="auto",
                   help="Auto selects ASS for .ass suffix (case-insensitive); otherwise SRT")
    p.add_argument("--cps",type=finite_positive,default=17,help="Approximate SRT characters/sec threshold (not applied to ASS)")
    p.add_argument("--gap-ms",type=nonnegative_int,default=3000)
    p.add_argument("--shift-ms",type=int,help="Positive delays / negative advances; requires --output")
    p.add_argument("--output",type=Path,help="New SRT path for single input; existing file refused")
    p.add_argument("--json",action="store_true",help="Structured output; no subtitle text included")
    args=p.parse_args(argv)
    if (args.shift_ms is None) != (args.output is None) or (args.output and len(args.files)!=1):
        p.error("--shift-ms and --output must be supplied together for one input")
    if args.shift_ms is not None and abs(args.shift_ms)>MAX_MS:
        p.error("shift outside supported range")
    formats = [args.format if args.format != "auto" else
               ("ass" if path.suffix.casefold() == ".ass" else "srt")
               for path in args.files]
    if args.shift_ms is not None and "ass" in formats:
        p.error("ASS is audit-only; --shift-ms and --output are SRT-only")
    first_report=True
    if args.json:
        print("[")
    status=0
    for path, input_format in zip(args.files, formats):
        try:
            if not path.is_file():
                raise OSError("Not an existing regular file.")
            with path.open("rb") as f:
                raw=f.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES:
                raise OSError("Input exceeds 10 MB.")
            text=raw.decode("utf-8-sig",errors="strict")
            if input_format == "ass":
                from ass_qa import inspect_ass
                report,output=inspect_ass(text,args.gap_ms),None
            else:
                report,output=inspect(text,args.shift_ms or 0,args.cps,args.gap_ms,build_output=bool(args.output))
            report["file"]=str(path)
            if report["errors"]:
                status=max(status,1)
            elif args.output:
                # Exclusive creation even if a race creates a file after inspection.
                with args.output.open("x",encoding="utf-8",newline="\n") as f:
                    f.write(output)
                report["output"]=str(args.output)
        except (OSError,UnicodeError) as exc:
            status=2
            report=dict(file=str(path),io_error=str(exc))
        if args.json:
            if not first_report:
                print(",")
            json.dump(report,sys.stdout,ensure_ascii=True,indent=2)
            first_report=False
        else:
            print_report(report)
    if args.json:
        print("\n]")
    return status

if __name__ == "__main__":
    sys.exit(main())
