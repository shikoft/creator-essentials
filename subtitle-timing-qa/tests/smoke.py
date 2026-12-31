import json, os, subprocess, sys, tempfile
from pathlib import Path
SCRIPT=Path(__file__).resolve().parents[1]/'scripts'/'subtitle_qa.py'
with tempfile.TemporaryDirectory() as d:
    root=Path(d); good=root/'valid.srt'; bad=root/'bad.srt'; warn=root/'warn.srt'; enc=root/'encoding.srt'; out=root/'shifted.srt'; missing_sep=root/'separator.srt'
    src='1\r\n00:00:01,000 --> 00:00:03,000\r\nChào bạn!\r\n\r\n2\r\n00:00:04,000 --> 00:00:06,000\r\n<i>Tạm biệt.</i>\r\n'.encode('utf-8-sig'); good.write_bytes(src); bad.write_text('1\n00:00:61,000 --> 00:00:03,000\nbad',encoding='utf-8'); enc.write_bytes(b'\xc3\x28'); warn.write_text('1\n00:00:01,000 --> 00:00:04,000\none\n\n1\n00:00:02,000 --> 00:00:03,000\n'+'x'*30+'\n\n3\n00:00:10,000 --> 00:00:12,000\nok',encoding='utf-8');missing_sep.write_text('1\n00:00:01,000 --> 00:00:02,000\nA\n2\n00:00:03,000 --> 00:00:04,000\nB',encoding='utf-8')
    def run(*args):
        p=subprocess.run([sys.executable,str(SCRIPT),*map(str,args),'--json'],capture_output=True,text=True,encoding='utf-8');return p.returncode,json.loads(p.stdout)
    rc,r=run(good);assert rc==0 and r[0]['cues']==2 and r[0]['warnings']==0
    rc,r=run(good,bad);assert rc==1 and r[1]['errors']==1
    rc,r=run(enc);assert rc==2 and 'io_error' in r[0]
    rc,r=run(warn);assert rc==0 and sorted(i['code'] for i in r[0]['issues'])==['duplicate','gap','overlap','speed']
    rc,r=run(good,'--shift-ms','-1001','--output',out);assert rc==1 and not out.exists()
    rc,r=run(good,'--shift-ms','-1000','--output',out);assert rc==0 and out.exists() and '00:00:00,000 --> 00:00:02,000' in out.read_text(encoding='utf-8') and 'Chào bạn!' in out.read_text(encoding='utf-8')
    prev=out.read_bytes();rc,r=run(good,'--shift-ms','1000','--output',out);assert rc==2 and out.read_bytes()==prev and good.read_bytes()==src
    rc,r=run(missing_sep);assert rc==1 and any(i['code']=='separator' for i in r[0]['issues'])
    rc,r=run(root/'missing.srt');assert rc==2
    # CP1252 simulates a requested legacy Windows output code page.
    # Byte captured stdout/stderr must remain valid UTF-8.
    def legacy(*args):
        env=dict(os.environ, PYTHONUTF8="0", PYTHONIOENCODING="cp1252")
        r=subprocess.run([sys.executable,str(SCRIPT),*map(str,args)],
                         capture_output=True,env=env)
        return r.returncode,r.stdout.decode("utf-8",errors="strict"),r.stderr.decode("utf-8",errors="strict")
    vn=root/'phụ đề tiếng Việt.srt'; vn.write_bytes(src)
    rc,stdout,stderr=legacy(vn)
    assert rc==0 and "phụ đề tiếng Việt.srt" in stdout and "2 cues" in stdout and not stderr
    shifted=root/'kết quả phù hợp.srt'
    rc,stdout,stderr=legacy(vn,'--shift-ms','200','--output',shifted)
    assert rc==0 and "kết quả phù hợp.srt" in stdout and not stderr
    assert "00:00:01,200 --> 00:00:03,200" in shifted.read_text(encoding="utf-8") and vn.read_bytes()==src
    rc,stdout,stderr=legacy(root/'không tồn tại.srt')
    assert rc==2 and "không tồn tại.srt" in stdout and "I/O ERROR:" in stdout and not stderr
    rc,stdout,stderr=legacy(vn,'--không-hợp-lệ')
    assert rc==2 and not stdout and "--không-hợp-lệ" in stderr
    rc,stdout,stderr=legacy(vn,'--json')
    assert rc==0 and not stderr and json.loads(stdout)[0]['file']==str(vn)
    # A long interior blank run is valid separator whitespace. Previously the
    # end-trim regex tried each interior newline and could stall small inputs.
    blank_run=root/'many-blank-lines.srt'
    blank_run.write_text('1\n00:00:00,000 --> 00:00:01,000\nA\n'+'\n'*20000+'2\n00:00:01,000 --> 00:00:02,000\nB\n',encoding='utf-8')
    p=subprocess.run([sys.executable,str(SCRIPT),str(blank_run),'--json'],capture_output=True,text=True,encoding='utf-8',timeout=6)
    assert p.returncode==0 and json.loads(p.stdout)[0]['cues']==2
    print('9 CLI smoke fixture groups + 5 strict UTF-8 legacy-codepage groups + 1 blank-line performance regression passed')
