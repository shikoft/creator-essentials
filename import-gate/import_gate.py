#!/usr/bin/env python3
"""Import Gate: offline, privacy-conscious CSV import preflight."""
import argparse
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

VERSION = "1.0.0"
MAX_BYTES = 64 * 1024 * 1024
MAX_ROWS = 100_000
MAX_FIELDS = 500
TYPES = {"text","integer","decimal","date","email","boolean","enum"}
INT = re.compile(r"[+-]?[0-9]{1,18}")
DEC = re.compile(r"[+-]?[0-9]{1,18}(?:\.[0-9]{1,6})?")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
FIELD_OPTIONS = {"type","required","max_length","values","scale"}
FIELD_NAME = re.compile(r"[^\x00-\x1f\x7f]+")
FORMULA_PREFIXES = ("=", "+", "-", "@", "\uff1d", "\uff0b", "\uff0d", "\uff20")

class Invalid(ValueError):
    pass

def no_duplicate_keys(items):
    d={}
    for key,value in items:
        if key in d:
            raise Invalid("duplicate_schema_property")
        d[key]=value
    return d

def schema_load(path):
    if not path.is_file() or path.stat().st_size > 1_000_000:
        raise Invalid("schema_missing_or_too_large")
    try:
        x=json.loads(path.read_text(encoding="utf-8-sig"),object_pairs_hook=no_duplicate_keys)
    except (UnicodeError,json.JSONDecodeError,RecursionError):
        raise Invalid("malformed_schema_json") from None
    if not isinstance(x,dict) or set(x)-{"fields","unique_key"}:
        raise Invalid("unknown_schema_properties")
    f=x.get("fields")
    if not isinstance(f,dict) or not 1<=len(f)<=MAX_FIELDS:
        raise Invalid("invalid_fields")
    for name, spec in f.items():
        if not name or name!=name.strip() or not FIELD_NAME.fullmatch(name):
            raise Invalid("invalid_field_name")
        if not isinstance(spec,dict) or set(spec)-FIELD_OPTIONS or not isinstance(spec.get("type"),str) or spec["type"] not in TYPES:
            raise Invalid("invalid_field_spec")
        if "required" in spec and type(spec["required"]) is not bool:
            raise Invalid("invalid_required")
        if "max_length" in spec and (type(spec["max_length"]) is not int or not 1<=spec["max_length"]<=1_000_000):
            raise Invalid("invalid_max_length")
        if spec["type"]=="enum":
            vals=spec.get("values")
            if not isinstance(vals,list) or not vals or any(not isinstance(v,str) or not v or v!=v.strip() for v in vals) or len(set(vals))!=len(vals):
                raise Invalid("invalid_enum_values")
        elif "values" in spec:
            raise Invalid("values_for_non_enum")
        if "scale" in spec and (spec["type"]!="decimal" or type(spec["scale"]) is not int or not 0<=spec["scale"]<=6):
            raise Invalid("invalid_scale")
    key=x.get("unique_key",[])
    if not isinstance(key,list) or any(not isinstance(k,str) for k in key) or len(set(key))!=len(key) or any(k not in f or f[k].get("required") is not True or f[k]["type"]!="text" for k in key):
        raise Invalid("unique_key_requires_distinct_required_text_fields")
    return f,key

def scan(path, delimiter, fields):
    if not path.is_file() or path.stat().st_size>MAX_BYTES:
        raise Invalid("input_missing_or_exceeds_64_mib")
    csv.field_size_limit(1_000_000)
    with path.open("r", encoding="utf-8-sig",newline="") as f:
        reader=csv.reader(f,delimiter=delimiter,strict=True)
        header=next(reader,None)
        if not header or len(header)>MAX_FIELDS or any(not h or h!=h.strip() or not FIELD_NAME.fullmatch(h) for h in header):
            raise Invalid("invalid_header")
        if len(set(header))!=len(header):
            raise Invalid("duplicate_header")
        if set(header)!=set(fields):
            raise Invalid("header_schema_mismatch")
        rows=[]
        for record,row in enumerate(reader,2):
            if record-1>MAX_ROWS:
                raise Invalid("input_exceeds_100000_records")
            rows.append((record,dict(zip(header,row)) if len(row)==len(header) else None))
    return rows

def formula_risk(raw):
    # Leading whitespace may be stripped by spreadsheet software.
    stripped = raw.lstrip()
    return raw.lstrip(" ").startswith(("\t","\r","\n")) or stripped.startswith(FORMULA_PREFIXES)

def issues(raw,spec, *, key_field=False):
    v=raw.strip()
    kind=spec["type"]
    found=[]
    if "\x00" in raw or any((ord(c)<32 and c not in "\t\r\n") or ord(c)==127 for c in raw):
        found.append("unsafe_control_character")
    if not v:
        if spec.get("required"):
            found.append("required_empty")
        # A blank field beginning with a tab/line break can still trigger spreadsheet interpretation.
        if formula_risk(raw):
            found.append("formula_prefix")
        return found
    if "max_length" in spec and len(v)>spec["max_length"]:
        found.append("max_length")
    if key_field and any(ord(c)<32 or ord(c)==127 for c in raw):
        found.append("invalid_key_control")
    if kind=="integer":
        if not INT.fullmatch(v):
            found.append("invalid_integer")
    elif kind=="decimal":
        if not DEC.fullmatch(v):
            found.append("invalid_decimal")
        elif len(v.partition(".")[2])>spec.get("scale",6):
            found.append("excess_decimal_places")
    elif kind=="date":
        try:
            if not DATE.fullmatch(v):
                raise ValueError
            date.fromisoformat(v)
        except ValueError:
            found.append("invalid_date")
    elif kind=="email":
        if not EMAIL.fullmatch(v):
            found.append("invalid_email_shape")
    elif kind=="boolean":
        if v not in {"true","false","1","0"}:
            found.append("invalid_boolean")
    elif kind=="enum":
        if v not in spec["values"]:
            found.append("unexpected_enum")
    # A signed numeric text is allowed only if validated as an actual number, and
    # no leading tab/line ending. This also catches formulas in non-text fields.
    numeric_ok = kind in {"integer","decimal"} and not any(c in found for c in ("invalid_integer","invalid_decimal","excess_decimal_places"))
    if formula_risk(raw) and (not numeric_ok or raw.lstrip(" ").startswith(("\t","\r","\n"))):
        found.append("formula_prefix")
    return found

def safe_scan(path, sep, fields, source):
    try:
        return scan(path,sep,fields),[]
    except UnicodeError:
        return [],[{"source":source,"code":"invalid_utf8"}]
    except csv.Error:
        return [],[{"source":source,"code":"malformed_csv"}]
    except OSError:
        return [],[{"source":source,"code":"cannot_read_input"}]
    except Invalid as exc:
        return [],[{"source":source,"code":str(exc)}]

def evaluate(rows, fields, key, existing):
    findings=[]
    groups=defaultdict(list)
    blocked=set()
    for record,row in rows:
        if row is None:
            findings.append({"record":record,"code":"column_count_mismatch"})
            blocked.add(record)
            continue
        key_valid=True
        for field,spec in fields.items():
            codes=issues(row[field],spec,key_field=field in key)
            for code in codes:
                findings.append({"record":record,"field":field,"code":code})
                blocked.add(record)
                if field in key: key_valid=False
        if key and key_valid:
            tuple_key=tuple(row[k].strip() for k in key)
            groups[tuple_key].append(record)
    for tuple_key,records in groups.items():
        if len(records)>1:
            findings.append({"records":records,"code":"duplicate_in_batch"})
            blocked.update(records)
        if tuple_key in existing:
            findings.append({"records":records,"existing_records":existing[tuple_key],"code":"key_already_exists"})
            blocked.update(records)
    result={
        "status":"review" if findings else "clean",
        "total_records":len(rows),
        "blocked_record_count":len(blocked),
        "eligible_record_count":len(rows)-len(blocked),
        "issue_counts":dict(sorted(Counter(x["code"] for x in findings).items())),
        "quarantine_record_numbers":sorted(blocked),
        "issues":findings,
    }
    if not rows:
        result.update({"status":"invalid","issues":[{"code":"input_has_no_records"}],"issue_counts":{"input_has_no_records":1}})
    return result

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version",action="version",version=VERSION)
    p.add_argument("csv_path",type=Path); p.add_argument("schema",type=Path)
    p.add_argument("--existing-keys",type=Path,help="CSV containing exactly unique key columns; create-only checks")
    p.add_argument("--delimiter",choices=["comma","semicolon","tab"],default="comma")
    p.add_argument("--existing-delimiter",choices=["comma","semicolon","tab"],default="comma")
    p.add_argument("--output",type=Path,help="new JSON report only, otherwise stdout")
    a=p.parse_args(argv)
    seps={"comma":",","semicolon":";","tab":"\t"}
    report={"tool":"Import Gate","version":VERSION,"raw_values_in_report":False}
    try:
        fields,key=schema_load(a.schema)
        if a.existing_keys and not key:
            raise Invalid("existing_keys_requires_unique_key")
        if a.existing_keys and a.existing_keys.exists() and a.csv_path.exists() and os.path.samefile(a.csv_path,a.existing_keys):
            raise Invalid("existing_keys_must_be_different_file")
        rows,errors=safe_scan(a.csv_path,seps[a.delimiter],fields,"incoming")
        existing=defaultdict(list)
        if a.existing_keys:
            prior, errs=safe_scan(a.existing_keys,seps[a.existing_delimiter],{k:fields[k] for k in key},"existing")
            errors+=errs
            for record,row in prior:
                if row is None or any(issues(row[k],fields[k],key_field=True) for k in key):
                    errors.append({"source":"existing","record":record,"code":"invalid_existing_key_record"})
                else:
                    existing[tuple(row[k].strip() for k in key)].append(record)
            for existing_records in existing.values():
                if len(existing_records)>1:
                    errors.append({"source":"existing","records":existing_records,"code":"duplicate_existing_keys"})
        if errors:
            report.update({"status":"invalid","issues":errors})
        else:
            report.update(evaluate(rows,fields,key,existing))
            report["existing_key_check_performed"]=bool(a.existing_keys)
    except OSError:
        report.update({"status":"invalid","issues":[{"source":"schema","code":"cannot_read_schema"}]})
    except Invalid as exc:
        report.update({"status":"invalid","issues":[{"source":"configuration","code":str(exc)}]})
    payload=json.dumps(report,ensure_ascii=True,indent=2)+"\n"
    try:
        if a.output:
            with a.output.open("x",encoding="utf-8",newline="\n") as out:
                out.write(payload)
        else:
            sys.stdout.write(payload)
    except OSError:
        print("Import Gate: unable to write a new output file.",file=sys.stderr)
        return 2
    return {"clean":0,"review":1,"invalid":2}[report["status"]]

if __name__=="__main__":
    sys.exit(main())
