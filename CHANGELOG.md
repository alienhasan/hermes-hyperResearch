# Changelog

All notable changes to Hermes HyperResearch will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-06

### Added
- Initial release of Hermes HyperResearch (renamed from deep-research-max)
- 7-phase verified deep research workflow
- Evidence ledger (append-only JSONL with deduplication)
- Source tier scoring (t1_authoritative through t5_forums_social)
- Cross-source verification with VERIFIED/CORROBORATED/SINGLE_SOURCE verdicts
- Contradiction detection via antonym/negation pairs
- Gap analysis (covered/weak/gap) with recursive round support
- Parallel subagent delegation pattern
- Methodology block auto-generation
- Comprehensive documentation (SKILL.md, 6 reference files, 2 templates)
- Full stdlib-only test suite (selftest.py)
- Zero external dependencies
- No API keys required (uses Hermes built-in web_search/web_extract)

### Changed
- Renamed skill from `deep-research-max` to `hermes-hyperresearch`
- Updated all internal references, documentation, and CLI output
- Skill manifest name: `hermes-hyperresearch`
- Display name: "Hermes HyperResearch"

### Verified
- Self-test suite passes (32 checks)
- All scripts use Python stdlib only
- Installation tested on Hermes Agent
- Skill recognized by Hermes as "Hermes HyperResearch"