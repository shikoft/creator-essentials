import json, subprocess, sys, tempfile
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
    print('9 CLI smoke fixture groups passed')
