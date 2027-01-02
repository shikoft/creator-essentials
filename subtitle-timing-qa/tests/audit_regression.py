"""Additional synthetic real CLI regressions for SRT v1.1.1."""
import json, random, re, subprocess, sys, tempfile, unicodedata
from pathlib import Path

SCRIPT=Path(__file__).resolve().parents[1]/"scripts/subtitle_qa.py"
def run(*args, use_json=True, timeout=15):
    return subprocess.run([sys.executable,str(SCRIPT),*map(str,args),*(["--json"] if use_json else [])],capture_output=True, timeout=timeout)
def report(p): return json.loads(p.stdout)[0]
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp); cue1="1\n00:00:01,000 --> 00:00:02,000\n A\u2028B  "
    cue2="2\n00:00:03,000 --> 00:00:04,000\n C  "
    rng=random.Random(73); src=root/"cues.srt"
    for i in range(100):
        sep="\n"+"\n".join("".join(rng.choice(" \t") for _ in range(rng.randrange(6))) for _ in range(rng.randint(1,6)))+"\n"
        raw=(" \t\n\n"+cue1+sep+cue2+"\n\t\n\n ").replace("\n",rng.choice(["\n","\r\n","\r"]))
        src.write_bytes(raw.encode("utf-8-sig"))
        p=run(src); j=report(p)
        assert p.returncode==0 and j["cues"]==2 and j["errors"]==0,(sep,j)
        dst=root/f"shifted-{i}.srt"
        p=run(src,"--shift-ms",100,"--output",dst)
        assert p.returncode==0,p.stdout
        expected=(cue1+"\n\n"+cue2+"\n").replace("01,000","01,100").replace("02,000","02,100").replace("03,000","03,100").replace("04,000","04,100")
        assert dst.read_text(encoding="utf-8")==expected,(expected,dst.read_text())
    for text in [cue1.replace(" A"," A\x00"),cue1.replace("02,000","02,000 \x00")]:
        src.write_bytes(text.encode("utf-8"))
        dst=root/"nul-output.srt"; p=run(src,"--shift-ms",0,"--output",dst)
        assert p.returncode==1 and not dst.exists() and any(x["code"]=="nul" for x in report(p)["issues"])
    mass=root/"mass.srt"; row="1\n00:00:01,000 --> 00:00:02,000\nA\n\n"
    mass.write_text(row*100000, encoding="utf-8")
    p=run(mass); j=report(p)
    assert p.returncode==0 and j["cues"]==100000 and j["warnings"]==199998 and j["errors"]==0
    assert len(j["issues"])==10000 and j["issues_omitted"]==189998
    p=run(mass,use_json=False);assert b"189998 additional issues omitted" in p.stdout
    mass.write_text(row*100001, encoding="utf-8")
    dst=root/"limit-output.srt";p=run(mass,"--shift-ms",0,"--output",dst);j=report(p)
    assert p.returncode==1 and j["partial"] is True and j["cues"]==100000 and not dst.exists()
    assert any(x["code"]=="limit" for x in j["issues"])
    mass.write_text(row*11000+row.replace("A\n\n","\x00\n\n"),encoding="utf-8")
    p=run(mass);assert p.returncode==1 and any(x["code"]=="nul" for x in report(p)["issues"])
    # Multi-input JSON is streamed as a single parseable array, preserves error status.
    src.write_text(cue1,encoding="utf-8")
    p=run(src,root/"missing.srt",mass)
    rr=json.loads(p.stdout)
    assert p.returncode==2 and len(rr)==3 and rr[0]["cues"]==1 and "io_error" in rr[1] and rr[2]["errors"]==1
    # Markup counting must not hang on long malformed text or alter visible
    # Unicode code-point handling, including whitespace-delimited tags.
    markup_cases=[
        ("<font"+(" "*1_000_000)+"x", 7),
        ("<font "*20_000, len(("<font "*20_000).strip())),
        ('<font color="red">A</font> <B>é🙂</B> <u\u00a0attr=x>中</u>', 6),
        ('x<İ>á</ı> y <font x<bad>z</font>', 6),
    ]
    for payload, count in markup_cases:
        src.write_text("1\n00:00:00,000 --> 00:00:01,000\n"+payload,encoding="utf-8")
        p=run(src,"--cps","0.01",timeout=5);j=report(p)
        assert p.returncode==0 and j["cues"]==1 and j["errors"]==0,j
        assert j["warnings"]==1 and j["issues"][0]["message"]==f"Approx. {count:.1f} characters/second.",(count,j)
print("PASS: 100 randomized blank separator + shift pairs, 2 NUL cases, 100k/100001 boundaries, issue detail counts, multi-file JSON/exit parity, and 4 linear markup cases.")
