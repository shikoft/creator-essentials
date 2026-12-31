# Creator Essentials

Four free, independently runnable agent skills from Shiko Works. Each includes a license, source, instructions and reproducible offline tests.

| Skill | What it does | Documentation |
|---|---|---|
| [Frontend Form QA](frontend-form-qa/) | Generate valid, invalid and boundary JSON fixtures for form/API contracts. | 52 sample cases |
| [Release Preflight](release-preflight/) | Check scoped tracked files before publishing; redact potential secrets. | 16 test cases |
| [Creator Video QA](creator-video-qa/) | Check export dimensions, FPS, audio, and long static holds. | 7 smoke tests (FFmpeg required) |
| [Subtitle Timing QA](subtitle-timing-qa/) | Detect invalid or overlapping SRT timestamps. | 9 smoke fixture groups |

## Install
Copy the entire folder of the skill you need into your agent's documented skill directory (not only SKILL.md). For Claude Code, use .claude/skills/; for Antigravity, see its current official skill documentation. Read each README for dependencies, CLI commands and limitations. Tests are offline; automated discovery inside individual agent runtimes is not claimed.

- [Claude Code skills](https://code.claude.com/docs/en/skills)
- [Antigravity skills](https://antigravity.google/docs/skills/)
- [Agent Skills specification](https://agentskills.io/specification)

## Feedback
[Download and documentation](https://shiko-works.luutanloc39s.chatgpt.site/free/). Open an issue with a minimal synthetic example if you find a bug. Do not paste passwords, tokens, private data or private media.

Everything is free, MIT-licensed; support is entirely optional at [Shiko Works](https://shiko-works.luutanloc39s.chatgpt.site/support/).
