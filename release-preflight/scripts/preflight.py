#!/usr/bin/env python3
"""Read-only bounded tracked-working-tree release hygiene."""
import argparse,hashlib,json,os,re,stat,subprocess,sys
from pathlib import Path,PurePosixPath
MIB=1024*1024
ENV={k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
ENV.update(GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0",GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_SYSTEM=os.devnull)
PATTERNS={
 "private_key_marker":re.compile(rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"),
 "aws_key_id_shape":re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
 "github_token_shape":re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})\b"),
 "credential_assignment_shape":re.compile(rb"""(?im)(?<![A-Za-z0-9_])(?:api[_-]?key|access[_-]?token|client[_-]?secret|secret[_-]?key|password)\s*(?:["']\s*)?[:=]\s*["'][^"'\r\n]{12,}["']"""),
}
def git(root,*args):
 return subprocess.run(["git","-c","core.fsmonitor=false","-c","core.untrackedCache=false","-C",str(root),*args],env=ENV,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=30,check=True).stdout
def verify_root(value):
 root=Path(value).expanduser().resolve(strict=True)
 if not root.is_dir():raise ValueError("not_directory")
 meta=root/".git"
 def redirected(p):return p.is_symlink() or (hasattr(p,"is_junction") and p.is_junction())
 # Never follow a .git pointer or linked worktree outside the selected root.
 if not meta.is_dir() or redirected(meta) or meta.resolve(strict=True)!=meta:raise ValueError("unsupported_git_layout")
 if any((meta/n).exists() or (meta/n).is_symlink() for n in ("commondir","gitdir")):raise ValueError("unsupported_git_layout")
 for n in ("config","index","HEAD","config.worktree"):
  q=meta/n
  if redirected(q):raise ValueError("unsafe_git_metadata_path")
  if q.exists() and not q.is_file():raise ValueError("unsafe_git_metadata_path")
 # Query local config names only with includes disabled before invoking any
 # repo-discovering Git command. No values are printed or retained.
 cfg=subprocess.run(["git","config","--file",str(meta/"config"),"--no-includes","--name-only","--get-regexp",r"^(include(if)?\.|core\.worktree$|extensions\.worktreeconfig$)"],env=ENV,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15,check=False)
 if cfg.returncode!=1:raise ValueError("unsupported_git_config")
 actual=Path(os.fsdecode(git(root,"rev-parse","--show-toplevel").rstrip(b"\r\n"))).resolve(strict=True)
 if actual!=root:raise ValueError("not_exact_repository_root")
 return root
def index_entries(root):
 entries={}
 for record in git(root,"ls-files","--stage","-z","--").split(b"\0"):
  if not record:continue
  metadata,path=record.split(b"\t",1)
  mode,oid,stage=metadata.split()
  entries.setdefault(path,[]).append((mode,stage,oid))
 return entries
def identifier(raw_path,number):
 return {"file_number":number,"path_id":hashlib.sha256(raw_path).hexdigest()[:16]}
def candidate_path(root,raw_path):
 name=os.fsdecode(raw_path);posix=PurePosixPath(name)
 if not name or posix.is_absolute() or "\\" in name or any(p in ("",".","..") or p.casefold()==".git" for p in name.split("/")) or any(":" in p for p in posix.parts):return None,"excluded_path"
 current=root
 try:
  for part in posix.parts:
   current=current/part
   if current.is_symlink() or (hasattr(current,"is_junction") and current.is_junction()):return None,"symlink_or_junction"
  resolved=current.resolve(strict=True)
  if resolved!=current or root not in resolved.parents:return None,"excluded_path"
  if not stat.S_ISREG(current.lstat().st_mode):return None,"not_regular"
  return current,None
 except OSError:return None,"missing_or_unreadable"
def filename_signal(path):
 name=path.name.casefold()
 if name==".env" or (name.startswith(".env.") and name not in {".env.example",".env.sample",".env.template"}):return "environment_file"
 if name.endswith((".pem",".p12",".pfx",".key")):return "key_material_filename"
 if name in {"id_rsa","id_ed25519","id_dsa","id_ecdsa"}:return "private_key_filename"
 if name in {"credentials.json","service-account.json",".netrc",".npmrc",".pypirc"}:return "credential_configuration_filename"
 return None
def has_test_name(path):
 p=PurePosixPath(os.fsdecode(path));name=p.name.casefold()
 return any(part.casefold() in {"tests","test","__tests__"} for part in p.parts[:-1]) or name.startswith("test_") or name.endswith("_test.py") or ".test." in name or ".spec." in name
def file_snapshot(st):
 return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns
def bounded_read(path,limit,before):
 flags=os.O_RDONLY|getattr(os,"O_BINARY",0)|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0)
 fd=os.open(path,flags)
 try:
  opened=os.fstat(fd)
  if not stat.S_ISREG(opened.st_mode) or file_snapshot(opened)!=file_snapshot(before):raise OSError("file_changed_during_scan")
  with os.fdopen(fd,"rb") as stream:
   fd=None;data=stream.read(limit+1)
   if file_snapshot(os.fstat(stream.fileno()))!=file_snapshot(opened) or file_snapshot(path.lstat())!=file_snapshot(opened):raise OSError("file_changed_during_scan")
   return data
 finally:
  if fd is not None:os.close(fd)
def scan(root,large_limit,content_limit,total_limit,require_index_match=False):
 entries=index_entries(root);findings=[];skipped={};read_files=read_bytes=test_files=eligible=0
 readme_present=license_present=False;incomplete=False
 index_checked=0;index_mismatches=[];index_unchecked=0
 def skip(reason):skipped[reason]=skipped.get(reason,0)+1
 def add(kind,file_id=None,**extra):
  item={"kind":kind}
  if file_id:item.update(file_id)
  item.update(extra);findings.append(item)
 for number,(raw_path,stages) in enumerate(entries.items(),1):
  fid=identifier(raw_path,number)
  if len(stages)!=1 or stages[0][1]!=b"0":skip("unmerged_index");add("unmerged_index",fid);incomplete=True;continue
  mode=stages[0][0]
  if mode==b"160000":skip("submodule");continue
  if mode==b"120000":skip("symlink");continue
  if mode not in {b"100644",b"100755"}:skip("unsupported_index_mode");continue
  path,reason=candidate_path(root,raw_path)
  if reason:
   skip(reason);add(reason,fid);incomplete=True;continue
  eligible+=1;basename=path.name.casefold()
  try:
   before=path.lstat();size=before.st_size
   is_readme=path.parent==root and (basename=="readme" or basename.startswith("readme."))
   is_license=path.parent==root and (basename in {"license","licence","copying"} or basename.startswith(("license.","licence.","copying.")))
   if path.parent==root:
    if is_readme:
     readme_present=True
     if size==0:add("empty_root_readme",fid)
    if is_license:
     license_present=True
     if size==0:add("empty_root_license",fid)
   test_files+=int(has_test_name(raw_path))
   signal=filename_signal(path)
   if signal:add(signal,fid)
   if size>large_limit:add("large_tracked_file",fid,bytes=size)
   if size>content_limit:skip("per_file_content_limit");incomplete=True;continue
   remaining=total_limit-read_bytes
   if size+1>remaining:skip("total_content_limit");incomplete=True;continue
   limit=min(content_limit,remaining-1);data=bounded_read(path,limit,before);read_bytes+=len(data)
   if len(data)>limit:skip("file_grew_during_scan");incomplete=True;continue
   # Compare only already-authorized, bounded bytes with the index object ID.
   # No staged object is opened, no filters or project code are invoked.
   oid=stages[0][2]
   if len(oid) in (40,64):
    digest=hashlib.new("sha1" if len(oid)==40 else "sha256")
    digest.update(b"blob "+str(len(data)).encode("ascii")+b"\0");digest.update(data)
    index_checked+=1
    if digest.hexdigest().encode("ascii")!=oid:index_mismatches.append(fid)
   if b"\0" in data:skip("binary_or_non_utf8_encoding");continue
   try:decoded=data.decode("utf-8-sig")
   except UnicodeDecodeError:skip("binary_or_non_utf8_encoding");continue
   if data and not decoded.strip():
    if is_readme:add("blank_root_readme",fid)
    if is_license:add("blank_root_license",fid)
   read_files+=1
   if data.startswith(b"version https://git-lfs.github.com/spec/v1\n"):add("lfs_pointer_review_required",fid)
   for kind,pattern in PATTERNS.items():
    match=pattern.search(data)
    if match:add(kind,fid,line=data.count(b"\n",0,match.start())+1)
  except OSError:skip("unreadable");add("unreadable",fid);incomplete=True
 index_unchecked=eligible-index_checked
 if require_index_match and (index_mismatches or index_unchecked):incomplete=True
 if not readme_present:add("missing_root_readme")
 if not license_present:add("missing_root_license")
 if not test_files:add("no_conventional_test_filename_evidence")
 return {"scope":"tracked working-tree regular files only; offline","status":"incomplete" if incomplete else "findings" if findings else "no_findings_within_scope","unique_index_paths":len(entries),"eligible_regular_files":eligible,"text_files_content_scanned":read_files,"bytes_read":read_bytes,"conventional_test_filename_count":test_files,"root_readme_name_present":readme_present,"root_license_name_present":license_present,"skipped":skipped,"findings":findings,"tests_executed":False,"security_guarantee":False,"index_byte_match":{"required":require_index_match,"checked_regular_files":index_checked,"unchecked_eligible_files":index_unchecked,"mismatched_regular_files":len(index_mismatches),"mismatches":index_mismatches,"note":"Raw working-tree bytes vs stage-0 object IDs; filters/line ending normalization can differ. Staged content not read."}},2 if incomplete else 1 if findings else 0
def bounded_number(low,high):
 def parse(value):
  n=int(value)
  if not low<=n<=high:raise argparse.ArgumentTypeError(f"must be between {low} and {high}")
  return n
 return parse
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",required=True,help="Exact Git working-tree root");p.add_argument("--large-mib",type=bounded_number(1,1024),default=10);p.add_argument("--content-mib",type=bounded_number(1,16),default=1);p.add_argument("--total-mib",type=bounded_number(1,512),default=64);p.add_argument("--require-index-match",action="store_true",help="Return incomplete (2) when checked working-tree bytes differ from stage-0 IDs; exact raw-byte check, does not invoke Git filters");p.add_argument("--version",action="version",version="Release Preflight 1.0.3");a=p.parse_args()
 try:
  root=verify_root(a.root);report,code=scan(root,a.large_mib*MIB,a.content_mib*MIB,a.total_mib*MIB,a.require_index_match)
 except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):
  report={"status":"error","reason":"Git unavailable, invalid root, unsupported Git layout/config, or scan error","security_guarantee":False};code=2
 print(json.dumps(report,indent=2,ensure_ascii=True));return code
if __name__=="__main__":sys.exit(main())
