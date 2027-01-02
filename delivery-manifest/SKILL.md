---
name: delivery-manifest
description: Create and verify an offline SHA-256 manifest for a deliverable folder, reporting missing, changed, unexpected and duplicate-content paths plus portability hazards. Use for copied media/client handoff folders, not video-quality inspection, backup, or malware analysis.
license: MIT
metadata:
  version: "1.0.1"
---

# Delivery Manifest

Protect handoffs by hashing the source and independently checking the recipient/copy folder.

1. Identify the approved source folder and whether verification of an already copied folder is the goal. Work only with that folder. Keep the manifest outside any scanned folder.
2. Stop editing the folder while hashing. For a source manifest run `python <skill-dir>/scripts/delivery_manifest.py create <source-folder> --out <new-manifest.json>`. The CLI never edits source data or overwrites an existing output.
3. For comparison run `python <skill-dir>/scripts/delivery_manifest.py verify <copied-folder> <manifest.json>`. Exact path, size and SHA-256 are compared. Renamed paths appear as missing/extra. Do not silently allow extra paths; use `--allow-extra` only when extras are expected, and disclose them.
4. Exit 0 means matching under the selected policy. Exit 1 means a verified mismatch; show missing/changed/extra paths. Exit 2 means the scan/manifest was untrustworthy or unsupported; stop, report the error, and do not claim a match. Duplicate-content groups are informative, not permission to delete files.
5. Do not delete, rename, copy or upload files without the necessary authorization. The manifest proves byte equality to the given reference; it does not prove authorship, safe file content, delivery completion, or perceptual quality.

See [README](README.md) for examples, output schema and limitations including unstable/adversarial directories and strict portable-name policy.
