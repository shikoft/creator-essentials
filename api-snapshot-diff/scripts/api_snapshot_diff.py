#!/usr/bin/env python3
"""Offline JSON snapshot comparison without printing response values."""
import argparse
import json
import sys
from decimal import Decimal, DecimalException
from pathlib import Path

MAX_BYTES = 8 * 1024 * 1024
MAX_DEPTH = 100

class InputError(Exception):
    pass

def pairs(items):
    obj = {}
    for key, value in items:
        if key in obj:
            raise InputError("duplicate_object_key")
        obj[key] = value
    return obj

def invalid_constant(value):
    raise InputError("non_finite_number")

def validate_depth(value):
    stack = [(value, 0)]
    while stack:
        item, depth = stack.pop()
        if depth > MAX_DEPTH:
            raise InputError("maximum_depth_exceeded")
        if isinstance(item, dict):
            stack.extend((v, depth + 1) for v in item.values())
        elif isinstance(item, list):
            stack.extend((v, depth + 1) for v in item)

def read_json(path):
    try:
        if not path.is_file():
            raise InputError("unreadable_file")
        with open(path, "rb") as f:
            raw = f.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise InputError("file_too_large")
        value = json.loads(raw.decode("utf-8-sig"), parse_float=Decimal, parse_int=Decimal,
                           parse_constant=invalid_constant, object_pairs_hook=pairs)
        validate_depth(value)
        return value
    except OSError:
        raise InputError("unreadable_file") from None
    except UnicodeDecodeError:
        raise InputError("invalid_utf8") from None
    except json.JSONDecodeError:
        raise InputError("invalid_json") from None
    except (RecursionError, DecimalException, ValueError, OverflowError):
        raise InputError("invalid_or_too_complex_json") from None

def typ(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, Decimal):
        return "number"
    if isinstance(v, dict):
        return "object"
    if isinstance(v, list):
        return "array"
    return "string"

def pointer(parts):
    return "".join("/" + part.replace("~", "~0").replace("/", "~1") for part in parts)

def parse_pointer(s):
    if not s.startswith("/"):
        raise InputError("invalid_ignore_pointer")
    # RFC 6901: reject invalid escapes; root ignore intentionally unsupported.
    import re
    parts = tuple(s[1:].split("/"))
    if any(re.search(r"~(?![01])", part) for part in parts):
        raise InputError("invalid_ignore_pointer")
    return tuple(part.replace("~1", "/").replace("~0", "~") for part in parts)

def exists(root, parts):
    v = root
    for part in parts:
        if isinstance(v, dict) and part in v:
            v = v[part]
        elif isinstance(v, list) and part.isascii() and part.isdecimal() and (part == "0" or not part.startswith("0")):
            if len(part) > 10 or int(part) >= len(v):
                return False
            v = v[int(part)]
        else:
            return False
    return True

class Diff:
    def __init__(self, mode, ignores, allow_additions, limit):
        self.mode, self.ignores, self.allow_additions, self.limit = mode, ignores, allow_additions, limit
        self.items, self.total, self.breaking = [], 0, 0

    def add(self, parts, kind, breaking=True, **info):
        self.total += 1
        self.breaking += int(breaking)
        if len(self.items) < self.limit:
            self.items.append({"path":pointer(parts),"kind":kind,"breaking":breaking,**info})

    def walk(self, before, after, path=()):
        if path in self.ignores:
            return
        bt, at = typ(before), typ(after)
        if bt != at:
            self.add(path, "type_changed", before_type=bt, after_type=at)
        elif bt == "object":
            for key in sorted(set(before) | set(after)):
                p = path + (key,)
                if p in self.ignores:
                    continue
                if key not in before:
                    self.add(p, "field_added", not self.allow_additions, after_type=typ(after[key]))
                elif key not in after:
                    self.add(p, "field_removed", before_type=typ(before[key]))
                else:
                    self.walk(before[key], after[key], p)
        elif bt == "array":
            # Positional arrays by design. Length is always a contract signal even if a child is ignored.
            if len(before) != len(after):
                self.add(path, "array_length_changed", before_length=len(before), after_length=len(after))
            for i in range(min(len(before), len(after))):
                self.walk(before[i], after[i], path + (str(i),))
        elif self.mode == "values" and before != after:
            self.add(path, "value_changed", value_type=bt)

def emit(report, code):
    print(json.dumps(report, sort_keys=True, ensure_ascii=True, indent=2))
    return code

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--mode", choices=("shape","values"), default="shape",
                   help="shape compares types and fields; values also compares exact scalar values")
    p.add_argument("--ignore", action="append", default=[], metavar="POINTER")
    p.add_argument("--allow-added-fields", action="store_true")
    p.add_argument("--max-results", type=int, default=250)
    p.add_argument("--version", action="version", version="API Snapshot Diff 1.0.0")
    a = p.parse_args(argv)
    if not 1 <= a.max_results <= 10000:
        return emit({"status":"error","reason":"max_results_out_of_range"}, 2)
    inputs = {}
    for label,path in (("baseline", a.baseline),("candidate",a.candidate)):
        try:
            inputs[label] = read_json(path)
        except InputError as e:
            return emit({"status":"error","input":label,"reason":str(e)}, 2)
    b,c = inputs["baseline"],inputs["candidate"]
    try:
        ignores = {parse_pointer(v) for v in a.ignore}
        if any(not (exists(b,v) or exists(c,v)) for v in ignores):
            raise InputError("ignore_pointer_not_found")
    except InputError as e:
        return emit({"status":"error","reason":str(e)}, 2)
    d = Diff(a.mode, ignores, a.allow_added_fields, a.max_results)
    d.walk(b,c)
    return emit({"status":"fail" if d.breaking else "pass","mode":a.mode,
                 "allow_added_fields":a.allow_added_fields,
                 "difference_count":d.total,"breaking_count":d.breaking,
                 "reported_count":len(d.items),"truncated":d.total>len(d.items),"differences":d.items},
                1 if d.breaking else 0)

if __name__ == "__main__":
    sys.exit(main())
