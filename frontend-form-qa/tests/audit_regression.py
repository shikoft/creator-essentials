"""Additional synthetic CLI regressions; no network or application data."""
import json, os, random, subprocess, sys, tempfile
from decimal import Decimal
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/generate_cases.py"

def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str,args)], capture_output=True, timeout=8)

def number_contract(raw_min, raw_max=None):
    return '{"fields":[{"name":"x","type":"number","required":true,"min":'+raw_min+(',"max":'+raw_max if raw_max else '')+'}]}'

with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp); contract=root/"contract.json"
    bad = [number_contract(x) for x in ("1e-324","-1e-324","1000000000000.00001","0.100000000000000005","1e500","1e9999999999999999999999")]
    bad += [r'{"fields":[{"name":"x","type":"enum","required":true,"values":["\ud800"]}]}',
            r'{"fields":[{"name":"x","type":"enum","required":true,"values":["\udfff"]}]}']
    for fixture in bad:
        contract.write_text(fixture, encoding="utf-8")
        p=run(contract)
        assert p.returncode==2 and not p.stdout and b"Traceback" not in p.stderr, (fixture,p)
    # Valid decimal values must preserve the contract and exact emitted fixture meaning.
    rng=random.Random(44)
    pairs=[("0.1","0.3"),("5e-324","1e-323"),("-1e12","1e12"),("0","0"),("-3.5","-3.5")]
    for _ in range(45):
        lo,hi=sorted([rng.randint(-99999,99999),rng.randint(-99999,99999)])
        pairs.append((str(Decimal(lo)/1000),str(Decimal(hi)/1000)))
    for lo,hi in pairs:
        contract.write_text(number_contract(lo,hi),encoding="utf-8")
        p=run(contract); assert p.returncode==0,p.stderr
        report=json.loads(p.stdout,parse_float=Decimal)
        for c in report["cases"]:
            v=c["payload"].get("x")
            valid=not isinstance(v,bool) and isinstance(v,(int,Decimal)) and Decimal(lo)<=v<=Decimal(hi)
            assert valid == (c["expectedContract"]=="accept"), (lo,hi,c)
    contract.write_text(r'{"fields":[{"name":"x","type":"enum","required":true,"values":["\ud83d\ude42","é"]}]}',encoding="utf-8")
    assert run(contract).returncode==0
    assert run(root).returncode==2
    if hasattr(os,"mkfifo"):
        fifo=root/"fifo"; os.mkfifo(fifo)
        assert run(fifo).returncode==2
    example=SCRIPT.parents[1]/"examples/profile-contract.json"
    out=root/"new.json"
    p=run(example,"--output",out)
    assert p.returncode==0 and out.read_bytes()==run(example).stdout
    before=out.read_bytes()
    assert run(example,"--output",out).returncode==2 and out.read_bytes()==before
print("PASS: 8 precision/Unicode failures, 50 decimal contracts independently evaluated, valid surrogate pair, nonregular paths, stream byte parity/no overwrite.")
