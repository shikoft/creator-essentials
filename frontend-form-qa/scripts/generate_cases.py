#!/usr/bin/env python3
"""Build deterministic synthetic form-validation cases from an explicit JSON contract."""
import argparse
import hashlib
import json
import math
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

KINDS = {"string", "integer", "number", "boolean", "enum", "date"}
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}\Z")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
VERSION = "1.0.4"
MAX_BYTES = 200_000
MAX_NUM = 10**12
MAX_LEN = 512

class ContractError(ValueError):
    pass

def fail(msg):
    raise ContractError(msg)

def unique_pairs(pairs):
    obj = {}
    for key,value in pairs:
        if key in obj:
            fail(f"Duplicate JSON key: {key}")
        obj[key] = value
    return obj

def json_constant(value):
    fail(f"Non-finite JSON constant: {value}")

def strict_float(literal):
    """Reject overflow and decimal precision lost by the float round-trip."""
    try:
        exact = Decimal(literal)
        converted = float(literal)
        if not math.isfinite(converted) or Decimal(str(converted)) != exact:
            fail("JSON decimal is outside the supported finite float round-trip range/precision.")
        return converted
    except (InvalidOperation, OverflowError):
        fail("JSON decimal is outside the supported finite float range.")


def read_contract(path):
    if not path.is_file():
        fail(f"Contract must be an existing regular file: {path}")
    with path.open("rb") as f:
        raw = f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        fail("Contract exceeds 200 KB.")
    return normalize(json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_pairs,
                                parse_constant=json_constant, parse_float=strict_float))

def as_date(v):
    if type(v) is not str or not DATE.fullmatch(v):
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        return None

def as_number(v, kind):
    if kind == "integer":
        return type(v) is int and abs(v) <= MAX_NUM
    return type(v) in (int,float) and abs(v) <= MAX_NUM and math.isfinite(v)

def normalize(obj):
    if type(obj) is not dict or set(obj)!={"fields"}:
        fail("Contract must be an object containing only 'fields'.")
    fields=obj["fields"]
    if type(fields) is not list or not 1<=len(fields)<=32:
        fail("fields must be a list of 1–32 definitions.")
    names=set()
    common={"name","type","required"}
    for f in fields:
        if type(f) is not dict or not common<=set(f):
            fail("Every field needs name, type and required.")
        name,kind,required=f["name"],f["type"],f["required"]
        if type(name) is not str or not NAME.fullmatch(name) or name in {"__proto__","constructor","prototype"} or name in names:
            fail(f"Invalid or duplicate field name: {name!r}")
        names.add(name)
        if type(kind) is not str or kind not in KINDS or type(required) is not bool:
            fail(f"{name}: unknown type or required is not a JSON boolean.")
        extra={"string":{"minLength","maxLength"},"integer":{"min","max"},
               "number":{"min","max"},"boolean":set(),"enum":{"values"},"date":{"min","max"}}[kind]
        if set(f)-common-extra:
            fail(f"{name}: unsupported field key(s): {sorted(set(f)-common-extra)}")
        if kind=="string":
            lo,hi=f.get("minLength",0),f.get("maxLength",MAX_LEN)
            if type(lo) is not int or type(hi) is not int or not 0<=lo<=hi<=MAX_LEN:
                fail(f"{name}: string lengths must be integers 0..{MAX_LEN}, min <= max.")
        elif kind in ("integer","number"):
            for k in ("min","max"):
                if k in f and not as_number(f[k],kind):
                    fail(f"{name}: {k} must be a finite {kind} in ±{MAX_NUM}.")
            if "min" in f and "max" in f and f["min"]>f["max"]:
                fail(f"{name}: min > max.")
        elif kind=="enum":
            v=f.get("values")
            if type(v) is not list or not 1<=len(v)<=20 or any(type(x) is not str or len(x)>256 or any(0xD800<=ord(c)<=0xDFFF for c in x) for x in v) or len(set(v))!=len(v):
                fail(f"{name}: enum values must be 1–20 unique strings, each ≤256 Unicode scalar values (no lone surrogates).")
        elif kind=="date":
            for k in ("min","max"):
                if k in f and as_date(f[k]) is None:
                    fail(f"{name}: {k} must be a valid YYYY-MM-DD date.")
            if "min" in f and "max" in f and f["min"]>f["max"]:
                fail(f"{name}: date min > max.")
    return fields

def error_for(field, payload):
    """Contract oracle; not browser/API behavior. First error in priority order."""
    name,kind=field["name"],field["type"]
    if name not in payload:
        return "required" if field["required"] else None
    v=payload[name]
    if v is None:
        return "null"
    if kind in ("string","date","enum") and type(v) is not str:
        return "type"
    if kind=="boolean":
        return None if type(v) is bool else "type"
    if kind=="integer" and type(v) is not int:
        return "type"
    if kind=="number" and type(v) not in (int,float):
        return "type"
    if kind=="string":
        # Code points, not UTF-16 code units; no automatic trimming/normalization.
        if len(v)<field.get("minLength",0): return "minLength"
        if "maxLength" in field and len(v)>field["maxLength"]: return "maxLength"
    elif kind=="enum":
        if v not in field["values"]: return "enum"
    elif kind=="date":
        if as_date(v) is None: return "date"
        if "min" in field and v<field["min"]: return "min"
        if "max" in field and v>field["max"]: return "max"
    elif kind in ("integer","number"):
        if type(v) is float and not math.isfinite(v): return "type"
        if "min" in field and v<field["min"]: return "min"
        if "max" in field and v>field["max"]: return "max"
    return None

def baseline(f):
    k=f["type"]
    if k=="string":
        lo,hi=f.get("minLength",0),f.get("maxLength",MAX_LEN)
        return "x"*max(lo,min(hi,6))
    if k in ("integer","number"):
        return max(f.get("min",-MAX_NUM),min(f.get("max",MAX_NUM),0))
    if k=="boolean": return True
    if k=="enum": return f["values"][0]
    return max(f.get("min","0001-01-01"),min(f.get("max","9999-12-31"),"2026-01-01"))

def cases(fields):
    base={f["name"]:baseline(f) for f in fields}
    out=[]
    def add(case_id,kind,payload,field=None,rule=None):
        errors=[{"field":f["name"],"rule":e} for f in fields if (e:=error_for(f,payload))]
        want=[] if kind=="valid" else [{"field":field,"rule":rule}]
        if errors!=want:
            raise AssertionError(f"Invalid generated case {case_id}: {errors!r} != {want!r}")
        out.append({"id":case_id,"kind":kind,"field":field,"rule":rule,
                    "expectedContract": "accept" if kind=="valid" else "reject",
                    "expectedErrors":want,"payload":payload})
    add("baseline","valid",dict(base))
    if any(not f["required"] for f in fields):
        add("all-optionals-omitted","valid",{f["name"]:base[f["name"]] for f in fields if f["required"]})
    for f in fields:
        name,kind=f["name"],f["type"]
        def case(label,value,rule=None):
            p=dict(base);p[name]=value
            add(f"{name}:{label}","invalid" if rule else "valid",p,name,rule)
        p=dict(base);del p[name]
        add(f"{name}:omitted","invalid" if f["required"] else "valid",p,name,"required" if f["required"] else None)
        case("null",None,"null")
        case("wrong-type",123 if kind in ("string","enum","date") else "123","type")
        if kind=="string":
            lo,hi=f.get("minLength",0),f.get("maxLength",MAX_LEN)
            case("length-min","x"*lo)
            if "maxLength" in f and hi!=lo: case("length-max","x"*hi)
            if lo>0: case("length-below","x"*(lo-1),"minLength")
            if "maxLength" in f: case("length-above","x"*(hi+1),"maxLength")
            if lo>1: case("empty-string","","minLength")
            if lo<=3<=hi: case("unicode","é界🙂")
            # An astral code point uses two JS UTF-16 code units. Exercise the
            # exact code-point maximum and just below the minimum independently.
            if "maxLength" in f and hi>0: case("unicode-length-max","🙂"*hi)
            if lo>1: case("unicode-length-below","🙂"*(lo-1),"minLength")
        elif kind in ("integer","number"):
            # JSON strings and booleans are distinct from numbers. Integers reject 1.5.
            case("boolean-not-number",True,"type")
            case("empty-string-not-number","","type")
            if kind=="integer": case("fraction",1.5,"type")
            for bound,sign in (("min",-1),("max",1)):
                if bound in f:
                    v=f[bound];case(bound,v)
                    adj=v+sign if kind=="integer" else math.nextafter(float(v),math.inf*sign)
                    if type(adj) is int or math.isfinite(adj):case(bound+"-outside",adj,bound)
            if "min" not in f and "max" not in f:
                case("negative",-1)
                case("positive",1)
            if kind=="number" and error_for(f,{name:.5}) is None:case("fraction-valid",.5)
        elif kind=="boolean":
            case("false",False)
            case("number-not-boolean",1,"type")
            case("string-true-not-boolean","true","type")
            case("string-false-not-boolean","false","type")
        elif kind=="enum":
            # Empty strings may be explicitly allowed; do not invent a rule.
            case("empty-string","",error_for(f,{name:""}))
            for i,v in enumerate(f["values"][1:],2):case(f"choice-{i}",v)
            x="__not_in_enum__"
            while x in f["values"]:x+="_"
            case("not-in-enum",x,"enum")
        elif kind=="date":
            case("empty-string","","date")
            case("invalid-calendar","2025-02-29","date")
            case("invalid-format","2026/01/01","date")
            for bound,sign in (("min",-1),("max",1)):
                if bound in f:
                    v=f[bound];case(bound,v)
                    try: adj=(as_date(v)+timedelta(days=sign)).isoformat()
                    except OverflowError: continue
                    case(bound+"-outside",adj,bound)
    return out

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version="Frontend Form QA 1.0.4")
    p.add_argument("contract",type=Path,help="Local UTF-8 JSON field contract")
    p.add_argument("--output",type=Path,help="New JSON file, refuses existing paths. Default stdout.")
    args=p.parse_args(argv)
    try:
        fields=read_contract(args.contract)
        canonical=json.dumps({"fields":fields},ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
        result={"schemaVersion":1,"generatorVersion":VERSION,"contractSha256":hashlib.sha256(canonical).hexdigest(),"contractInterpretation":"strict JSON types; no normalization or coercion","caseCount":0,"cases":cases(fields)}
        result["caseCount"]=len(result["cases"])
        if args.output:
            with args.output.open("x",encoding="utf-8",newline="\n") as f:
                json.dump(result,f,ensure_ascii=True,allow_nan=False,indent=2)
                f.write("\n")
            print(f"{result['caseCount']} synthetic cases written to {args.output}",file=sys.stderr)
        else:
            json.dump(result,sys.stdout,ensure_ascii=True,allow_nan=False,indent=2)
            sys.stdout.write("\n")
        return 0
    except (OSError,ValueError,UnicodeError,RecursionError) as e:
        print(f"Error: {e}",file=sys.stderr);return 2

def configure_cli_streams():
    # argparse and filesystem diagnostics may contain Unicode paths/names.
    # Keep the command's stdout JSON and stderr diagnostics UTF-8 even when
    # redirected on Windows with a legacy console/system code page.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")

if __name__=="__main__":
    configure_cli_streams()
    sys.exit(main())
