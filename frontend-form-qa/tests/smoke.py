"""No dependencies. Actual subprocess tests with synthetic contracts and fixtures."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts/generate_cases.py"
EXAMPLE=ROOT/"examples/profile-contract.json"
def run(*args, legacy_encoding=False):
    env=dict(os.environ)
    if legacy_encoding:
        # Deliberately simulate a redirected legacy code-page process.
        env.update(PYTHONUTF8="0",PYTHONIOENCODING="cp1252")
    else:
        env.update(PYTHONUTF8="1",PYTHONIOENCODING="utf-8")
    result=subprocess.run([sys.executable,str(SCRIPT),*map(str,args)],capture_output=True,env=env)
    # Decode bytes synchronously and strictly. On Windows, text-mode
    # subprocess reader threads can otherwise swallow decode failures.
    try:
        stdout=result.stdout.decode("utf-8",errors="strict")
        stderr=result.stderr.decode("utf-8",errors="strict")
    except UnicodeDecodeError as exc:
        raise AssertionError(f"CLI emitted non-UTF-8 bytes: {exc}") from exc
    return subprocess.CompletedProcess(result.args,result.returncode,stdout,stderr)
def generated(path):
    r=run(path);assert r.returncode==0,r.stderr;return json.loads(r.stdout)

with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    report=generated(EXAMPLE)
    assert report["caseCount"]==57
    cases=report["cases"];by={c["id"]:c for c in cases}
    assert len(by)==57 and sum(c["kind"]=="valid" for c in cases)==18
    assert by["baseline"]["payload"]=={"displayName":"xxxxxx","age":18,"score":0,"newsletter":True,"theme":"light","startDate":"2026-01-01"}
    assert "score" not in by["all-optionals-omitted"]["payload"]
    assert by["displayName:length-min"]["payload"]["displayName"]=="xx"
    assert len(by["displayName:length-above"]["payload"]["displayName"])==41
    assert by["displayName:unicode"]["payload"]["displayName"]=="é界🙂"
    # v1.0.3: explicit emptiness and UTF-16-vs-code-point boundaries.
    for case_id,field,value,rule in [
        ("displayName:empty-string","displayName","","minLength"),
        ("displayName:unicode-length-below","displayName","🙂","minLength"),
        ("theme:empty-string","theme","","enum"),
        ("startDate:empty-string","startDate","","date")
    ]:
        c=by[case_id]
        assert c["payload"][field]==value and c["expectedContract"]=="reject"
        assert c["expectedErrors"]==[{"field":field,"rule":rule}]
    c=by["displayName:unicode-length-max"]
    assert c["payload"]["displayName"]=="🙂"*40 and c["expectedContract"]=="accept"
    assert len(c["payload"]["displayName"].encode("utf-16-le"))==160
    assert by["age:min-outside"]["payload"]["age"]==17 and by["age:max-outside"]["payload"]["age"]==121
    assert by["age:boolean-not-number"]["payload"]["age"] is True
    assert by["age:fraction"]["payload"]["age"]==1.5
    assert type(by["age:wrong-type"]["payload"]["age"]) is str
    assert by["newsletter:false"]["payload"]["newsletter"] is False and by["newsletter:false"]["expectedContract"]=="accept"
    assert by["newsletter:number-not-boolean"]["expectedErrors"]==[{"field":"newsletter","rule":"type"}]
    # Coercion regression fixtures: these exact serialized JSON values must be
    # rejected by the strict contract, even where a framework might coerce them.
    for field,case,value in [
        ("age","empty-string-not-number",""),
        ("score","empty-string-not-number",""),
        ("newsletter","string-true-not-boolean","true"),
        ("newsletter","string-false-not-boolean","false")
    ]:
        c=by[field+":"+case]
        assert c["payload"][field]==value and type(c["payload"][field]) is str
        assert c["expectedContract"]=="reject" and c["expectedErrors"]==[{"field":field,"rule":"type"}]
    canonical=json.dumps(json.loads(EXAMPLE.read_text(encoding="utf-8")),ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    assert report["generatorVersion"]=="1.0.3" and report["contractSha256"]==hashlib.sha256(canonical).hexdigest()

    assert by["theme:not-in-enum"]["expectedErrors"]==[{"field":"theme","rule":"enum"}]
    assert by["startDate:invalid-calendar"]["payload"]["startDate"]=="2025-02-29"
    assert by["startDate:max-outside"]["payload"]["startDate"]=="2031-01-01"
    assert by["score:max-outside"]["payload"]["score"]>10
    # Negative cases alter only the named field versus the valid baseline.
    base=by["baseline"]["payload"]
    for c in cases:
        if c["kind"]=="invalid":
            changed=[n for n in base if n not in c["payload"] or type(c["payload"][n]) is not type(base[n]) or c["payload"][n]!=base[n]]
            assert changed==[c["field"]],c
    assert run(EXAMPLE).stdout==run(EXAMPLE).stdout
    assert report==json.loads((ROOT/"examples/profile-cases.json").read_text())
    output=root/"cases.json"
    r=run(EXAMPLE,"--output",output);assert r.returncode==0 and output.exists()
    before=output.read_bytes();r=run(EXAMPLE,"--output",output);assert r.returncode==2 and output.read_bytes()==before

    basefield={"name":"test","type":"string","required":True}
    def contract(fields):
        return json.dumps({"fields":fields},ensure_ascii=False)
    def invalid(raw):
        p=root/"bad.json";p.write_text(raw,encoding="utf-8");r=run(p);assert r.returncode==2 and not r.stdout,(raw,r.stdout,r.stderr)
    invalid('{"fields":[{"name":"x","name":"y","type":"string","required":true}]}')
    invalid('{"fields":[{"name":"x","type":"number","required":true,"min":NaN}]}')
    invalid(contract([{**basefield,"required":"true"}]))
    invalid(contract([{**basefield,"minLength":True}]))
    invalid(contract([{**basefield,"minLength":4,"maxLength":3}]))
    invalid(contract([{**basefield,"maxLength":513}]))
    invalid(contract([{**basefield,"min":0}]))
    invalid(contract([basefield,basefield]))
    invalid(contract([{**basefield,"name":"__proto__"}]))
    invalid(contract([{"name":"x","type":"integer","required":True,"min":1.1}]))
    invalid(contract([{"name":"x","type":"number","required":False,"min":5,"max":4}]))
    invalid(contract([{"name":"x","type":"number","required":False,"min":True}]))
    invalid(contract([{"name":"x","type":"date","required":True,"min":"2025-02-29"}]))
    invalid(contract([{"name":"x","type":"date","required":True,"min":"2030-01-01","max":"2029-12-31"}]))
    invalid(contract([{"name":"x","type":"enum","required":False,"values":["a","a"]}]))
    invalid(contract([{"name":"x","type":"enum","required":False,"values":[1]}]))
    invalid('{"fields":[]}')
    invalid('{"fields":[],"other":1}')
    invalid('not-json')
    p=root/"bad-utf8.json";p.write_bytes(b'\xc3\x28');assert run(p).returncode==2
    assert run(root/"missing.json").returncode==2
    # Portable encoding regression: exact Vietnamese diagnostics must survive
    # a child process whose requested I/O encoding is a legacy code page.
    vn=root/"mẫu Việt.json";vn.write_text(EXAMPLE.read_text(encoding="utf-8"),encoding="utf-8")
    legacy=run(vn,legacy_encoding=True)
    assert legacy.returncode==0 and json.loads(legacy.stdout)==report and legacy.stderr==""
    legacy_out=root/"kết quả.json"
    legacy=run(vn,"--output",legacy_out,legacy_encoding=True)
    assert legacy.returncode==0 and legacy_out.exists() and "kết quả.json" in legacy.stderr
    missing=root/"không tồn tại.json"
    legacy=run(missing,legacy_encoding=True)
    assert legacy.returncode==2 and legacy.stdout=="" and "không tồn tại.json" in legacy.stderr
    legacy=run(vn,"--sai-đối-số",legacy_encoding=True)
    assert legacy.returncode==2 and legacy.stdout=="" and "--sai-đối-số" in legacy.stderr
    unicode_bad=root/"lỗi trường.json"
    unicode_bad.write_text(contract([{**basefield,"name":"tênĐẹp"}]),encoding="utf-8")
    legacy=run(unicode_bad,legacy_encoding=True)
    assert legacy.returncode==2 and legacy.stdout=="" and "tênĐẹp" in legacy.stderr


    # Edge contracts: no invented semantic max, explicit zero length, min==max,
    # leap-year extremes, numeric generator limits and negative optional bounds.
    p=root/"edge.json";p.write_text(contract([
        {"name":"loose","type":"string","required":True},
        {"name":"enumEmpty","type":"enum","required":True,"values":["","chosen"]},
        {"name":"zero","type":"string","required":True,"minLength":0,"maxLength":0},
        {"name":"equal","type":"integer","required":True,"min":4,"max":4},
        {"name":"floor","type":"number","required":False,"min":-10**12,"max":-2.5},
        {"name":"dateEdge","type":"date","required":True,"min":"0001-01-01","max":"9999-12-31"}
    ]),encoding="utf-8")
    edge={c["id"]:c for c in generated(p)["cases"]}
    assert "loose:length-above" not in edge and "loose:length-max" not in edge
    assert edge["enumEmpty:empty-string"]["payload"]["enumEmpty"]==""
    assert edge["enumEmpty:empty-string"]["expectedContract"]=="accept"
    assert edge["zero:length-min"]["payload"]["zero"]==""
    assert edge["zero:length-above"]["payload"]["zero"]=="x"
    assert edge["equal:min"]["payload"]["equal"]==4 and edge["equal:max"]["payload"]["equal"]==4
    assert edge["floor:min-outside"]["payload"]["floor"]< -10**12
    assert not any(k.startswith("dateEdge:") and k.endswith("-outside") for k in edge)
    print("PASS: sample 57 cases, 18 valid/39 invalid; deterministic byte output, exclusive write; 21 malformed/missing input checks; edge contracts; 39 one-field mutations, four strict coercion fixtures, five new empty-string/Unicode sample probes plus enum-empty acceptance, version/digest, five strict UTF-8 I/O regressions.")
