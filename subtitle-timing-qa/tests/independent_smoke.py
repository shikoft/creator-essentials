from pathlib import Path
import json,os,subprocess,sys,tempfile,time,unittest,hashlib
SRC=Path(__file__).resolve().parents[1]/'scripts/subtitle_qa.py'
def stamp(n):
 return f'{n//360000}:{n//6000%60:02d}:{n//100%60:02d}.{n%100:02d}'
def event(layer,a,b,style='Default',body='SECRET_SYNTHETIC_DIALOGUE_DO_NOT_LOG'):
 return f'Dialogue: {layer},{a},{b},{style},{body}\n'
HEAD='[Events]\nFormat: Layer, Start, End, Style, Text\n'
class QA(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def runcli(self,data,suffix='.ass',flags=(),timeout=20,expect=None):
  p=self.root/('sample'+suffix);p.write_bytes(data if isinstance(data,bytes) else data.encode('utf-8'))
  sha=hashlib.sha256(p.read_bytes()).hexdigest()
  cp=subprocess.run([sys.executable,'-B',str(SRC),str(p),'--json',*flags],capture_output=True,timeout=timeout)
  self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),sha)
  self.assertNotIn(b'Traceback',cp.stderr);self.assertNotIn(b'SECRET_SYNTHETIC_DIALOGUE_DO_NOT_LOG',cp.stdout+cp.stderr)
  if expect is not None:self.assertEqual(cp.returncode,expect,(cp.stdout[-300:],cp.stderr))
  return cp,json.loads(cp.stdout)[0] if cp.stdout else None
 def test_dynamic_format_case_bom_and_commas(self):
  data='\ufeff[Events]\r\nFormat: End, Style, Layer, Start, Text\r\nDialogue: 0:00:03.00, Việt, 2, 0:00:00.00, {\\pos(1,2)}SECRET_SYNTHETIC_DIALOGUE_DO_NOT_LOG, x\r\nFormat: Layer, Start, End, Style, Text\r\nDialogue: 2,0:00:01.00,0:00:02.00,Việt,x\r\n'
  _,r=self.runcli(data,suffix='.ASS',expect=0);self.assertEqual(r['valid_dialogues'],2);self.assertEqual(r['overlap_summary']['same_lane_overlap_cues'],1)
 def test_multi_category_nested_and_touch(self):
  data=HEAD+event(0,'0:00:00.00','0:00:05.00')+event(0,'0:00:01.00','0:00:04.00','Other')+event(1,'0:00:01.50','0:00:03.00')+event(0,'0:00:02.00','0:00:02.50')+event(0,'0:00:05.00','0:00:06.00')
  _,r=self.runcli(data,expect=0);self.assertEqual(r['overlap_summary'],{'same_lane_overlap_cues':1,'same_layer_other_style_overlap_cues':2,'other_layer_overlap_cues':2});self.assertEqual([x['code'] for x in r['issues']],['overlap-same-lane'])
 def test_cross_lane_not_warning(self):
  _,r=self.runcli(HEAD+event(0,'0:00:00.00','0:00:04.00')+event(1,'0:00:01.00','0:00:03.00'),expect=0);self.assertEqual(r['warnings'],0);self.assertEqual(r['overlap_summary']['other_layer_overlap_cues'],1)
 def test_header_invalid_then_recover(self):
  data=HEAD+'Format: Layer, Start, End, Text, Style\n'+event(0,'0:00:00.00','0:00:01.00')+'Format: Layer, Start, End, Style, Text\n'+event(0,'0:00:00.00','0:00:01.00')
  _,r=self.runcli(data,expect=1);self.assertEqual(r['valid_dialogues'],1);self.assertEqual([i['code'] for i in r['issues']],['format','missing-format'])
 def test_boundary_max_centiseconds(self):
  _,r=self.runcli(HEAD+event(-2147483648,'999:59:59.98','999:59:59.99'),expect=0);self.assertEqual(r['valid_dialogues'],1)
 def test_timestamp_and_layer_overflow(self):
  data=HEAD+event(2147483648,'0:00:00.00','0:00:01.00')+event(1,'999:59:59.99','1000:00:00.00')+event(0,'0:00:00.100','0:00:01.00')
  _,r=self.runcli(data,expect=1);self.assertEqual({i['code'] for i in r['issues']},{'layer','timestamp'})
 def test_ambiguous_format_text_not_final(self):
  _,r=self.runcli('[Events]\nFormat: Layer, Start, Text, End, Style\nDialogue: 0,0:00:00.00,Hi,0:00:01.00,Default\n',expect=1);self.assertEqual(r['valid_dialogues'],0)
 def test_non_utf8_and_size_limit(self):
  _,r=self.runcli(b'\xff\xff',expect=2);self.assertIn('io_error',r)
  _,r=self.runcli(b'x'*10_000_001,expect=2);self.assertIn('10 MB',r['io_error'])
 def test_100000_actual_dialogue_boundary(self):
  data=HEAD+''.join(event(0,stamp(i),stamp(i+1),body='x') for i in range(100001))
  self.assertLess(len(data.encode()),10_000_000)
  _,r=self.runcli(data,expect=1,timeout=25);self.assertEqual(r['cues'],100000);self.assertEqual(r['valid_dialogues'],100000);self.assertTrue(r['partial']);self.assertEqual(r['errors'],1);self.assertEqual(r['warnings'],0)
 def test_ass_shift_denied_no_output(self):
  output=self.root/'new.ass'
  cp,r=self.runcli(HEAD+event(0,'0:00:00.00','0:00:01.00'),flags=('--shift-ms','20','--output',str(output)),expect=2);self.assertIsNone(r);self.assertFalse(output.exists());self.assertIn(b'audit-only',cp.stderr)
 def test_srt_old_output_no_overwrite(self):
  output=self.root/'existing.srt';output.write_bytes(b'keep')
  data='1\n00:00:00,010 --> 00:00:01,000\nFixture\n'
  _,r=self.runcli(data,'.srt',('--shift-ms','10','--output',str(output)),expect=2);self.assertEqual(output.read_bytes(),b'keep')
 def test_srt_real_shift_preserves_order_text(self):
  output=self.root/'new.srt'
  data='2\n00:00:02.001 --> 00:00:03.000\nTiếng Việt\n\n1\n00:00:01,001 --> 00:00:02,000\nCues\n'
  _,r=self.runcli(data,'.srt',('--shift-ms','10','--output',str(output)),expect=0);self.assertEqual(output.read_text(),'2\n00:00:02,011 --> 00:00:03,010\nTiếng Việt\n\n1\n00:00:01,011 --> 00:00:02,010\nCues\n')
 def test_unsupported_vtt_never_false_clean(self):
  _,r=self.runcli('WEBVTT\n\n00:01.000 --> 00:02.000\nExample\n','.vtt',expect=1);self.assertGreater(r['errors'],0)
 def test_srt_many_blank_lines_no_slowdown(self):
  data='1\n00:00:00,000 --> 00:00:01,000\nA\n'+'\n'*20000+'2\n00:00:01,000 --> 00:00:02,000\nB\n'
  start=time.monotonic();_,r=self.runcli(data,'.srt',timeout=6,expect=0);print('blank-run elapsed',time.monotonic()-start);self.assertEqual(r['cues'],2)
if __name__=='__main__':unittest.main(verbosity=2)
