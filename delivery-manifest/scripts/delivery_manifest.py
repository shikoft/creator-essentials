#!/usr/bin/env python3
"""Content-hash manifest for handoff folders. Python 3.10+, standard library only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import unicodedata

SCHEMA = "shiko.delivery-manifest/v1"
MAX_FILES = 100_000
MAX_DEPTH = 128
MAX_MANIFEST_BYTES = 64 * 1024 * 1024
BAD_WIN = re.compile(r'[<>:"\\|?*\x00-\x1f]')
RESERVED_WIN = re.compile(r"^(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\..*)?$", re.I)

class Problem(Exception):
    pass

def canonical(rel):
    return unicodedata.normalize("NFC", rel).casefold()

def valid_rel(rel):
    if not isinstance(rel, str) or not rel or len(rel) > 8192:
        raise Problem("empty, non-string or excessive relative path")
    parts = rel.split("/")
    for part in parts:
        if (part in ("", ".", "..") or BAD_WIN.search(part)
            or part.endswith((" ", ".")) or RESERVED_WIN.fullmatch(part)
            or any(unicodedata.category(ch) == "Cs" for ch in part)):
            raise Problem(f"unsafe or non-portable path: {rel!r}")
    return rel

def file_snapshot(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

def digest_file(path):
    """Do not read links or special files; detect ordinary concurrent changes."""
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise Problem(f"not a regular file: {path.name!r}")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    h = hashlib.sha256()
    count = 0
    with os.fdopen(fd, "rb") as f:
        opened = os.fstat(f.fileno())
        if not stat.S_ISREG(opened.st_mode) or file_snapshot(opened) != file_snapshot(before):
            raise Problem(f"file changed while opening: {path.name!r}")
        while True:
            # Do not chase a file that is being appended to. Read no more
            # than its original size plus one byte (the growth sentinel).
            block = f.read(min(1024 * 1024, before.st_size - count + 1))
            if not block:
                break
            count += len(block)
            if count > before.st_size:
                raise Problem(f"file grew while hashing: {path.name!r}")
            h.update(block)
        if file_snapshot(opened) != file_snapshot(os.fstat(f.fileno())):
            raise Problem(f"file changed while hashing: {path.name!r}")
    after = path.lstat()
    if file_snapshot(after) != file_snapshot(before) or count != before.st_size or not stat.S_ISREG(after.st_mode):
        raise Problem(f"file changed while hashing: {path.name!r}")
    return count, h.hexdigest()

def add_path(seen, rel):
    key = canonical(rel)
    if key in seen and seen[key] != rel:
        raise Problem(f"case/Unicode path collision: {seen[key]!r} and {rel!r}")
    seen[key] = rel

def scan(root):
    root_stat = root.lstat()
    if not stat.S_ISDIR(root_stat.st_mode) or getattr(root_stat, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
        raise Problem("root must be an existing non-symlink, non-reparse directory")
    seen = {}
    records = []
    # No recursion through symlinks. Folder is assumed stable and non-adversarial.
    def visit(folder, prefix="", depth=0):
        if depth > MAX_DEPTH:
            raise Problem("directory nesting too deep")
        before = folder.lstat()
        if not stat.S_ISDIR(before.st_mode):
            raise Problem("directory changed while scanning")
        entries = []
        with os.scandir(folder) as iterator:
            for entry in iterator:
                if len(seen) + len(entries) >= MAX_FILES:
                    raise Problem("too many paths (limit includes directories)")
                entries.append(entry)
        entries.sort(key=lambda e: e.name)
        for entry in entries:
            rel = f"{prefix}/{entry.name}" if prefix else entry.name
            valid_rel(rel)
            add_path(seen, rel)
            if len(seen) > MAX_FILES:
                raise Problem("too many paths (limit includes directories)")
            p = Path(entry.path)
            mode = entry.stat(follow_symlinks=False).st_mode
            if stat.S_ISDIR(mode):
                # Windows directory junctions are reparse points; refuse all such
                # entries where Python exposes their reparse attribute.
                attrs = getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0)
                if attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
                    raise Problem(f"reparse point is not supported: {rel!r}")
                visit(p, rel, depth + 1)
            elif stat.S_ISREG(mode):
                attrs = getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0)
                if attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
                    raise Problem(f"reparse point is not supported: {rel!r}")
                size, sha = digest_file(p)
                records.append({"path": rel, "size": size, "sha256": sha})
            else:
                raise Problem(f"symlink or special path unsupported: {rel!r}")
        after = folder.lstat()
        if not stat.S_ISDIR(after.st_mode) or file_snapshot(before) != file_snapshot(after):
            raise Problem(f"directory changed while scanning: {prefix or '<root>'!r}")
    visit(root)
    return sorted(records, key=lambda r: r["path"])

def duplicates(records):
    groups = {}
    for rec in records:
        groups.setdefault((rec["size"], rec["sha256"]), []).append(rec["path"])
    ans = []
    for (size, sha), paths in groups.items():
        if len(paths) > 1:
            ans.append({"size": size, "sha256": sha, "paths": sorted(paths)})
    return sorted(ans, key=lambda g: g["paths"])

def document(records):
    return {"schema": SCHEMA, "algorithm": "sha256", "files": records}

def json_text(obj):
    return json.dumps(obj, ensure_ascii=True, indent=2, sort_keys=True, allow_nan=False) + "\n"

def save_exclusive(path, data):
    if not path.parent.is_dir():
        raise Problem("output parent directory must already exist")
    # Exclusive creation refuses even dangling links and does not overwrite.
    # Complete serialization happens before opening the output.
    payload = json_text(data)
    if len(payload) > MAX_MANIFEST_BYTES: # ensure own output fits reader limit
        raise Problem("serialized manifest exceeds 64 MiB")
    created = False
    try:
        with path.open("x", encoding="utf-8", newline="\n") as f:
            created = True
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
    except OSError:
        if created:
            try:
                path.unlink()
            except OSError:
                pass
        raise

def no_duplicate_keys(pairs):
    ans = {}
    for key, value in pairs:
        if key in ans:
            raise Problem(f"duplicate JSON key {key!r}")
        ans[key] = value
    return ans

def load_manifest(path):
    if path.is_symlink() or not path.is_file():
        raise Problem("manifest must be an existing non-symlink regular file")
    with path.open("rb") as f:
        raw = f.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise Problem("manifest exceeds 64 MiB")
    doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=no_duplicate_keys)
    if not isinstance(doc, dict) or set(doc) != {"schema", "algorithm", "files"}:
        raise Problem("invalid manifest object keys")
    if doc["schema"] != SCHEMA or doc["algorithm"] != "sha256":
        raise Problem("unsupported schema or hash algorithm")
    records = doc["files"]
    if not isinstance(records, list) or len(records) > MAX_FILES:
        raise Problem("invalid or excessive files array")
    seen, exact, dirs = {}, set(), set()
    for rec in records:
        if not isinstance(rec, dict) or set(rec) != {"path", "size", "sha256"}:
            raise Problem("invalid file record")
        rel = valid_rel(rec["path"])
        if rel in exact:
            raise Problem(f"duplicate manifest path: {rel!r}")
        exact.add(rel)
        parts = rel.split("/")
        if len(parts) > MAX_DEPTH + 1:
            raise Problem("manifest path nesting too deep")
        for i in range(1, len(parts) + 1):
            partial = "/".join(parts[:i])
            add_path(seen, partial)
            if len(seen) > MAX_FILES:
                raise Problem("manifest contains too many paths (including directories)")
            if i < len(parts):
                dirs.add(partial)
        size, sha = rec["size"], rec["sha256"]
        if type(size) is not int or size < 0 or not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{64}", sha):
            raise Problem(f"invalid size/hash for {rel!r}")
    if exact & dirs:
        raise Problem("manifest file also used as a directory")
    return records

def compare(expected, actual, allow_extra):
    e = {r["path"]: r for r in expected}
    a = {r["path"]: r for r in actual}
    missing = sorted(e.keys() - a.keys())
    extra = sorted(a.keys() - e.keys())
    changed = [
        {"path": p, "expected_size": e[p]["size"], "actual_size": a[p]["size"],
         "expected_sha256": e[p]["sha256"], "actual_sha256": a[p]["sha256"]}
        for p in sorted(e.keys() & a.keys()) if e[p] != a[p]
    ]
    ok = not missing and not changed and (allow_extra or not extra)
    return {"ok": ok, "missing": missing, "extra": extra, "changed": changed,
            "matched": len(e.keys() & a.keys()) - len(changed), "expected_count": len(e),
            "actual_count": len(a), "allow_extra": allow_extra, "duplicate_content": duplicates(actual)}

def outside_root(root, output):
    resolved_root = root.resolve()
    resolved_out = output.resolve()
    if resolved_root == resolved_out or resolved_root in resolved_out.parents:
        raise Problem("manifest must be stored outside the scanned folder")

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version="Delivery Manifest 1.0.1")
    subs = parser.add_subparsers(dest="command", required=True)
    create = subs.add_parser("create", help="hash files and write a new JSON manifest")
    create.add_argument("root", type=Path)
    create.add_argument("--out", type=Path, required=True)
    verify = subs.add_parser("verify", help="compare copied folder to the original manifest")
    verify.add_argument("root", type=Path)
    verify.add_argument("manifest", type=Path)
    verify.add_argument("--allow-extra", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "create":
            outside_root(args.root, args.out)
            if args.out.exists() or args.out.is_symlink():
                raise Problem("output already exists; choose another filename")
            records = scan(args.root)
            save_exclusive(args.out, document(records))
            result = {"ok": True, "files": len(records), "bytes": sum(r["size"] for r in records),
                      "manifest": str(args.out), "duplicate_content": duplicates(records)}
        else:
            outside_root(args.root, args.manifest)
            result = compare(load_manifest(args.manifest), scan(args.root), args.allow_extra)
        print(json_text(result), end="")
        return 0 if result["ok"] else 1
    except (Problem, OSError, UnicodeError, ValueError, RecursionError, RuntimeError) as e:
        print(json_text({"ok": False, "error": str(e)}), end="")
        return 2

if __name__ == "__main__":
    sys.exit(main())
