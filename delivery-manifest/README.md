# Delivery Manifest 1.0.1

**Know whether a copied handoff actually matches the original.** Use it before you deliver a folder of exports, graphics, stems, captions, edit notes or other files to a client or collaborator. A folder can have the same names and total size yet contain the wrong version of a file.

Delivery Manifest computes SHA-256 in 1 MiB chunks. It generates a deterministic JSON snapshot and independently compares another folder against it, showing exact paths that are missing, changed, unexpected or duplicates by content. It never deletes, moves, renames, copies, uploads, or modifies any source file. No network, subscription or external Python package required.

## Quick start

Requires Python 3.10+.

```shell
python scripts/delivery_manifest.py create examples/source --out example-manifest.json
python scripts/delivery_manifest.py verify examples/source example-manifest.json
python scripts/delivery_manifest.py verify examples/changed example-manifest.json
```

Expected: first two commands exit 0; the changed fixture exits 1 and reports a changed notes.txt (same byte length), missing readme.txt and extra other.txt. Source shares same bytes in notes.txt and notes-copy.txt, so duplicate groups are shown without automatic deletion.

To tolerate extra files in a destination by choice:

```shell
python scripts/delivery_manifest.py verify recipient-folder trusted-manifest.json --allow-extra
```

The allowance applies to otherwise safe, portable extra files only; they are still reported. Missing or changed files remain failures. Save the original manifest separately and trust its origin; a maliciously rewritten reference is not proof of sender identity.

## Input / output

The input must be a stable, existing, non-symlink folder. Keep the manifest outside the scanned directory. The output parent must exist and the manifest must not already exist (including dangling links). It does not need Python packages. Windows shell paths with spaces require quotes, like any CLI.

Manifest schema is shiko.delivery-manifest/v1, algorithm sha256, files array containing path (relative POSIX-style path), size (bytes, integer) and lowercase hex sha256. Duplicate keys, duplicate paths, unsafe paths, bad digests and malformed records are rejected. The format never embeds absolute source paths or file content.

The console returns UTF-8-compatible ASCII JSON with Unicode escaped, so parsing is portable. Create shows file count, bytes and duplicate_content. Verify returns expected_count, actual_count, matched, changed with expected/actual size and digest, missing, extra, and duplicate_content. Exit 0 = created/verified; exit 1 = mismatch; exit 2 = invalid input, scan incomplete, or operational error. With `--allow-extra`, extras alone result in exit 0.

It recursively includes hidden files and has no exclusions. Empty directories are not tracked. Hard links are treated as separate regular-file paths. Content-hash duplicate groups can be legitimate intentional copies; no deduplication is performed. Portable-name checks reject traversal, backslashes, Windows reserved/punctuation/trailing-dot names, case and Unicode normalization collisions. All directory symlinks, symbolic files, special entries and reported reparse points are rejected. A strict portable-name policy is deliberate; not every Windows/macOS filename restriction is modeled.

The folder must be quiescent. Ordinary file stat changes during hashing are checked; reads are bounded by the initial file size plus one growth-sentinel byte, but this is not a transactional or adversarial-filesystem snapshot. It does not prove folder consistency when another process actively edits or swaps directory entries, nor does it prove malware safety, perceptual equality, upload completion, authenticity or license rights. It limits manifests to 64 MiB, paths to 100,000 including directories, and nesting to 128 levels; output storage must have room for the manifest.

## Verify & test

```shell
python -m unittest discover -s tests -v
```

Tests invoke the real CLI with synthetic, temporary folders; test counts are reported in TEST-RESULTS.txt. The tool uses standard-library APIs; Windows/macOS execution is not proven by Linux CI.

## Installed version

Run `python scripts/delivery_manifest.py --version` from this skill folder.

## Patch release changes

Stop hashing once growth beyond the initial size is detected, and fail closed for ordinary file replacement. Tested a 1,000-file real-CLI copy and same-size change.
