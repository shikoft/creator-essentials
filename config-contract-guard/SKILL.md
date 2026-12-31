---
name: config-contract-guard
description: Compare a local dotenv file against an example key contract to find missing, empty, duplicate, malformed, or undeclared environment assignments without disclosing literal values. Use for config drift and preflight checks, not live credential validation.
license: MIT
metadata:
  version: "1.0.1"
---

# Config Contract Guard

Run `scripts/config_contract_guard.py` from this skill's installed directory (resolve the absolute script path when working in another project). Read the README for the supported dotenv grammar and exit codes. Do not paste credentials, source dotenv files, execute contained text, or copy target contents into a report.

1. Identify the explicitly relevant example and target dotenv file. Do not scan unrelated credentials or external secret stores.
2. Run the CLI with the two paths. Use `--optional KEY`, `--allow-empty KEY`, or `--allow-extra` only when the project contract supports those exceptions.
3. Report actual exit status and findings. Treat malformed lines and duplicate assignments as invalid input. If the parser does not support the project's dotenv dialect, stop and explain the limitation rather than claiming a pass.
4. A passing check only confirms lexical key presence and emptiness rules. It does not prove values resolve correctly or services work. Do not modify credentials or configuration without the user's requested scope.

Run the test suite via `python -m unittest discover -s tests -v` when validating changes to the tool.
