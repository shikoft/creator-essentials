# Creator Essentials

Ten free, independently runnable local tools and agent skills from Shiko Works. Each includes a license, source, instructions and reproducible offline tests. The patch releases were re-verified on Linux against synthetic datasets, not production customer data. Windows and macOS execution remain unverified.

| Skill | What it does | Version | Verification |
|---|---|---|---|
| [Frontend Form QA](frontend-form-qa/) | Generate valid, invalid and boundary JSON fixtures for form/API contracts. | 1.0.4 | 57 sample cases; 2 real CLI suites (precision / Unicode / bounds) |
| [Release Preflight](release-preflight/) | Check scoped tracked files before publishing; redact potential secrets. | 1.0.3 | 22 CLI test methods |
| [Creator Video QA](creator-video-qa/) | Check export dimensions, FPS, audio, and long static holds. | 1.0.3 | 13 smoke test methods (FFmpeg required) |
| [Subtitle Timing QA](subtitle-timing-qa/) | Audit SRT and ASS cue timing; SRT uniform shift, ASS read-only. | 1.1.1 | 30 ASS + 14 independent CLI methods; 15 SRT groups and adversarial/linear-markup regressions |
| [Delivery Manifest](delivery-manifest/) | Verify file handoffs against a trusted SHA-256 manifest. | 1.0.1 | 28 test methods (27 CLI + bounded-growth regression) |
| [Chaptercraft](chaptercraft/) | Generate YouTube chapter timestamps from CSV markers and validate gaps. | 1.0.1 | 30 CLI test methods |
| [Config Contract Guard](config-contract-guard/) | Check dotenv key contracts; omit literal values from diagnostics. | 1.0.2 | 28 CLI test methods |
| [API Snapshot Diff](api-snapshot-diff/) | Compare saved JSON response shapes and optional values offline. | 1.0.1 | 32 CLI test methods |
| [Ledger Lens](ledger-lens/) | Attribute exact CSV reconciliation discrepancies without guessing duplicate matches. | 1.0.1 | 15 CLI methods + 15 Web differential/core methods; Chromium browser tests |
| [Import Gate](import-gate/) | Preflight CSV imports against schema, keys and formula-risk rules. | 1.0.1 | 23 CLI test methods |

The machine-readable [version inventory](VERSIONS.json) lists the installed entrypoint and exact versioned archive names; the [archive SHA-256 manifest](ARCHIVES.json) records checksums and byte lengths for these releases.

## Standalone browser tools

- [Bảng Tiến Độ / Progress Board 1.0.1](progress-board/): project task schedule, Gantt view and planned team workload with local CSV import/export. [Try it in your browser](https://shiko-works.luutanloc39s.chatgpt.site/tools/progress-board/). No account required; data stays in that browser, not synced between devices.

## Install
Extract the published archive (ZIP or TAR.GZ). If it contains SKILL.md directly at the top level, put the extracted contents in a folder with the skill slug; if it already contains a named folder, retain that folder. Copy the entire folder of the skill you need into your agent's documented skill directory (not only SKILL.md). For Claude Code, use .claude/skills/; for Antigravity, see its current official skill documentation. Read each README for dependencies, CLI commands and limitations. Tests are offline; automated discovery inside individual agent runtimes is not claimed.

- [Claude Code skills](https://code.claude.com/docs/en/skills)
- [Antigravity skills](https://antigravity.google/docs/skills/)
- [Agent Skills specification](https://agentskills.io/specification)

## Feedback
[English download directory](https://shiko-works.luutanloc39s.chatgpt.site/en/) · [Vietnamese downloads and documentation](https://shiko-works.luutanloc39s.chatgpt.site/free/) · [Field notes and examples](https://shiko-works.luutanloc39s.chatgpt.site/journal/). Open an issue with a minimal synthetic example if you find a bug. Do not paste passwords, tokens, private data or private media.

The tools are free and MIT-licensed (bundled fonts retain their OFL license); support is entirely optional at [Shiko Works](https://shiko-works.luutanloc39s.chatgpt.site/support/).

Related directory: [ToolIndex](https://toolindex.org/) — an index of agent tools and skills.
