# Creator Essentials

Ten free, independently runnable local tools and agent skills from Shiko Works. Each includes a license, source, instructions and reproducible offline tests. The six new tools have been tested on Linux with synthetic datasets, not production customer data.

| Skill | What it does | Documentation |
|---|---|---|
| [Frontend Form QA](frontend-form-qa/) | Generate valid, invalid and boundary JSON fixtures for form/API contracts. | 57 sample cases (18 valid, 39 invalid) |
| [Release Preflight](release-preflight/) | Check scoped tracked files before publishing; redact potential secrets. | 19 CLI tests |
| [Creator Video QA](creator-video-qa/) | Check export dimensions, FPS, audio, and long static holds. | 10 smoke tests (FFmpeg required) |
| [Subtitle Timing QA](subtitle-timing-qa/) | Audit SRT and ASS cue timing; SRT uniform shift, ASS read-only. | 30 ASS tests + 15 SRT groups + 14 independent CLI tests |
| [Delivery Manifest](delivery-manifest/) | Verify file handoffs against a trusted SHA-256 manifest. | 26 CLI tests |
| [Chaptercraft](chaptercraft/) | Generate YouTube chapter timestamps from CSV markers and validate gaps. | 28 CLI tests |
| [Config Contract Guard](config-contract-guard/) | Check dotenv key contracts; omit literal values from diagnostics. | 27 CLI tests |
| [API Snapshot Diff](api-snapshot-diff/) | Compare saved JSON response shapes and optional values offline. | 31 CLI tests |
| [Ledger Lens](ledger-lens/) | Attribute exact CSV reconciliation discrepancies without guessing duplicate matches. | 14 CLI tests · [Web edition](ledger-lens/web/) |
| [Import Gate](import-gate/) | Preflight CSV imports against schema, keys and formula-risk rules. | 16 CLI tests |

## Standalone browser tools

- [Bảng Tiến Độ / Progress Board](progress-board/): project task schedule, Gantt view and planned team workload with local CSV import/export. [Try it in your browser](https://shiko-works.luutanloc39s.chatgpt.site/tools/progress-board/). No account required; data stays in that browser, not synced between devices.

## Install
Extract the published archive (ZIP or TAR.GZ). If it contains SKILL.md directly at the top level, put the extracted contents in a folder with the skill slug; if it already contains a named folder, retain that folder. Copy the entire folder of the skill you need into your agent's documented skill directory (not only SKILL.md). For Claude Code, use .claude/skills/; for Antigravity, see its current official skill documentation. Read each README for dependencies, CLI commands and limitations. Tests are offline; automated discovery inside individual agent runtimes is not claimed.

- [Claude Code skills](https://code.claude.com/docs/en/skills)
- [Antigravity skills](https://antigravity.google/docs/skills/)
- [Agent Skills specification](https://agentskills.io/specification)

## Feedback
[English download directory](https://shiko-works.luutanloc39s.chatgpt.site/en/) · [Vietnamese downloads and documentation](https://shiko-works.luutanloc39s.chatgpt.site/free/) · [Field notes and examples](https://shiko-works.luutanloc39s.chatgpt.site/journal/). Open an issue with a minimal synthetic example if you find a bug. Do not paste passwords, tokens, private data or private media.

The tools are free and MIT-licensed (bundled fonts retain their OFL license); support is entirely optional at [Shiko Works](https://shiko-works.luutanloc39s.chatgpt.site/support/).

Related directory: [ToolIndex](https://toolindex.org/) — an index of agent tools and skills.
