#!/usr/bin/env python3
"""Compare dotenv keys without revealing literal values."""
import argparse
import json
import re
import sys
from pathlib import Path

MAX_BYTES = 2 * 1024 * 1024
ASSIGN = re.compile(r"^(?:export[ \t]+)?([A-Za-z_][A-Za-z0-9_]*)[ \t]*=(.*)$")
KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

def read_text(path):
    if not path.is_file():
        raise OSError("not_regular_file")
    with open(path, "rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("file_too_large")
    return raw.decode("utf-8-sig")

def value_is_empty(raw):
    # Restrict grammar deliberately: no executable substitutions or multiline strings.
    raw = raw.lstrip(" \t")
    if not raw or raw.startswith("#"):
        return True
    if raw[0] in ('"', "'"):
        quote = raw[0]
        i = 1
        while i < len(raw):
            if quote == '"' and raw[i] == "\\":
                i += 2
                continue
            if raw[i] == quote:
                rest = raw[i + 1:].strip(" \t")
                if rest and not rest.startswith("#"):
                    raise ValueError("trailing_characters")
                return i == 1
            i += 1
        raise ValueError("unclosed_quote")
    # Hashes within unquoted words are literal; whitespace followed by # introduces a comment.
    # Search for a single separator before #; quantified whitespace here was quadratic.
    comment = re.search(r"[ \t]#", raw)
    value = raw[:comment.start() if comment else None].rstrip(" \t")
    # An unquoted value may contain quotes literally; no interpolation is ever performed.
    return not value

def parse(text):
    entries = {}
    first_lines = {}
    invalid = []
    duplicates = []
    # Only CRLF/LF/CR split lines; Unicode whitespace inside a value is not a line break.
    for n, raw in enumerate(re.split(r"\r\n|\r|\n", text), 1):
        line = raw.strip(" \t")
        if not line or line.startswith("#"):
            continue
        match = ASSIGN.fullmatch(line)
        if match is None or "\x00" in line:
            invalid.append({"line": n, "reason": "invalid_assignment"})
            continue
        key, value = match.groups()
        try:
            empty = value_is_empty(value)
        except ValueError as e:
            invalid.append({"line": n, "reason": str(e)})
            continue
        if key in entries:
            duplicates.append({"key": key, "first_line": first_lines[key], "line": n})
        else:
            entries[key], first_lines[key] = empty, n
    return entries, invalid, duplicates

def emit(report, code):
    print(json.dumps(report, sort_keys=True, ensure_ascii=True, indent=2))
    return code

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("contract", type=Path, help="dotenv example file; only assignment keys define the contract")
    p.add_argument("target", type=Path, help="dotenv file to inspect locally")
    p.add_argument("--optional", action="append", default=[], metavar="KEY")
    p.add_argument("--allow-empty", action="append", default=[], metavar="KEY")
    p.add_argument("--allow-extra", action="store_true")
    p.add_argument("--version", action="version", version="Config Contract Guard 1.0.2")
    a = p.parse_args(argv)
    # Reject accidental self-comparison, including path/symlink/hardlink aliases.
    try:
        if a.contract.samefile(a.target):
            return emit({"status":"error","reason":"contract_and_target_same_file"}, 2)
    except OSError:
        pass  # Existing read checks report which input could not be read.
    parsed = {}
    for label, path in (("contract", a.contract), ("target", a.target)):
        try:
            parsed[label] = parse(read_text(path))
        except UnicodeDecodeError:
            return emit({"status":"error","input":label,"reason":"invalid_utf8"}, 2)
        except ValueError:
            return emit({"status":"error","input":label,"reason":"file_too_large"}, 2)
        except OSError:
            return emit({"status":"error","input":label,"reason":"unreadable_file"}, 2)
    contract, ce, cd = parsed["contract"]
    target, te, td = parsed["target"]
    if ce or cd or te or td:
        return emit({"status":"error","reason":"invalid_dotenv","contract":{"invalid":ce,"duplicates":cd},"target":{"invalid":te,"duplicates":td}}, 2)
    optional, allow_empty = set(a.optional), set(a.allow_empty)
    if not contract:
        return emit({"status":"error","reason":"empty_contract"}, 2)
    if not all(KEY.fullmatch(k) and k in contract for k in optional | allow_empty):
        return emit({"status":"error","reason":"unknown_or_invalid_policy_key"}, 2)
    missing = sorted(set(contract) - set(target) - optional)
    extra = sorted(set(target) - set(contract))
    empty = sorted(k for k in set(contract) & set(target) if target[k] and k not in allow_empty)
    failed = bool(missing or empty or (extra and not a.allow_extra))
    report = {"status":"fail" if failed else "pass", "contract_keys":len(contract), "target_keys":len(target),
              "missing_required":missing, "empty_disallowed":empty, "extra_keys":extra, "extra_allowed":a.allow_extra}
    return emit(report, 1 if failed else 0)

if __name__ == "__main__":
    sys.exit(main())
