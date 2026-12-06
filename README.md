# Hermes HyperResearch

**Verified deep research skill for Hermes Agent** — plan, parallel multi-source search, evidence ledger, cross-source verification, contradiction detection, and grounded cited reports.

[![Hermes Agent](https://img.shields.io/badge/Hermes-Agent-blue)](https://hermes-agent.nousresearch.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python: 3.8+](https://img.shields.io/badge/Python-3.8%2B-blue)](https://python.org)

---

## Overview

Hermes HyperResearch is a production-ready skill for Hermes Agent that conducts **verified, citation-grounded deep research**. Unlike simple web searches, it builds an append-only evidence ledger, cross-checks claims across independent sources, detects contradictions, and produces professional reports where every factual sentence traces to a verbatim quote from a source that was actually read in full.

### Key Features

| Feature | Description |
|---------|-------------|
| **Evidence Ledger** | Append-only JSONL log — every claim tied to source URL, verbatim quote, sub-question tag, and access date |
| **Source Tier Scoring** | Automatic tier classification (t1 authoritative → t5 forums/social) via heuristic rules |
| **Cross-Source Verification** | Groups claims by semantic similarity; verdicts: VERIFIED, CORROBORATED, SINGLE_SOURCE |
| **Contradiction Detection** | Lexical antonym/negation detection flags conflicting claims for human adjudication |
| **Gap Analysis** | Compares research plan sub-questions against ledger coverage (covered/weak/gap) |
| **Recursive Research Rounds** | Up to 3 targeted follow-up rounds to close gaps |
| **Parallel Subagent Support** | Delegate sub-question batches to subagents; merge ledgers via id-hash deduplication |
| **Zero External Dependencies** | All helper scripts use Python stdlib only — no `pip install` needed |
| **No API Keys Required** | Uses Hermes' built-in `web_search` / `web_extract` tools |

---

## How It Works

Hermes HyperResearch follows a **7-phase workflow**:

```
Phase 0: Scope          → Clarify goal, pick research mode
Phase 1: Plan           → Decompose into SQ1..SQn, init ledger
Phase 2: Search         → Multi-query search, source scoring, selection
Phase 3: Deep-Read      → Full extraction, log claims with verbatim quotes
Phase 4: Verify         → Cross-source verification, contradiction detection
Phase 5: Gap Analysis   → Coverage check, recursive rounds (max 3)
Phase 6: Synthesis      → Render report from ledger (not from memory)
Phase 7: Delivery       → Executive summary + full report file
```

**Core principle**: The final report is a *rendering of the evidence ledger*, not a fresh draft. Every `[n]` citation maps to a ledger entry containing a verbatim quote from the extracted source text.

---

## Main Components

```
hermes-hyperResearch/
├── SKILL.md                      # Skill manifest & workflow documentation
├── scripts/
│   ├── source_score.py           # URL → tier/score classification
│   ├── evidence_ledger.py        # Append-only JSONL ledger CLI (init/add/list)
│   ├── verify_claims.py          # Cross-source verification & contradiction detection
│   ├── coverage.py               # Plan vs. ledger gap analysis
│   ├── report_stats.py           # Methodology block generator
│   └── selftest.py               # Offline stdlib-only self-test suite
├── templates/
│   ├── report-template.md        # Report structure template
│   └── research-plan-template.md # Research plan template
└── references/
    ├── research-modes.md         # Mode-specific source priorities (technical/academic/business/market/general)
    ├── source-evaluation.md      # Tier rubric & operational rules
    ├── verification-playbook.md  # Verdict semantics & confidence rubric
    ├── subagent-delegation.md    # Parallel subagent pattern & prompt template
    └── report-templates.md       # Report structure variants
```

### Script Responsibilities

| Script | Purpose | Input | Output |
|--------|---------|-------|--------|
| `source_score.py` | Classify URL domain into tier (t1–t5) with confidence score | URL(s) or file | CSV/JSON with tier, score, domain |
| `evidence_ledger.py` | Append-only claim log with deduplication | claim, url, title, quote, subq, date | JSONL ledger file |
| `verify_claims.py` | Group claims, cross-check domains, detect contradictions | ledger + scores.csv | verify.json with verdicts |
| `coverage.py` | Compare plan sub-questions against ledger entries | plan.md + ledger | coverage.json (covered/weak/gap) |
| `report_stats.py` | Generate standardized Methodology block | ledger + verify.json + metadata | Markdown methodology section |
| `selftest.py` | Offline test suite (stdlib only) | — | Exit 0 = all checks passed |

---

## Dependencies & Requirements

| Requirement | Version | Notes |
|-------------|---------|-------|
| **Hermes Agent** | Latest | Skill runtime environment |
| **Python** | 3.8+ | All scripts use stdlib only |
| **Hermes Tools** | Built-in | `web_search`, `web_extract`, `delegate_task`, `skill_view` |

**No external Python packages required.** All scripts (`source_score.py`, `evidence_ledger.py`, `verify_claims.py`, `coverage.py`, `report_stats.py`, `selftest.py`) use only Python standard library modules.

---

## Installation

### Method 1: Hermes Agent Skill Install (Recommended)

```bash
# Clone the repository to your Hermes skills directory
git clone https://github.com/<your-username>/hermes-hyperResearch.git \
  ~/.hermes/skills/research/hermes-hyperResearch

# Verify installation
python3 ~/.hermes/skills/research/hermes-hyperResearch/scripts/selftest.py
```

Expected output:
```
============================================================
Hermes HyperResearch SELF-TEST
============================================================
  ✓ source_score.py exists
  ✓ evidence_ledger.py exists
  ✓ verify_claims.py exists
  ✓ coverage.py exists
  ✓ report_stats.py exists
  ✓ selftest.py exists
  ✓ All imports are stdlib
  ✓ gov domain → t1_authoritative
  ✓ arxiv → t2_academic
  ✓ reddit → t5_forums_social
  ✓ unknown → t4_general
  ✓ JSON output works
  ✓ JSON structure correct
  ✓ init creates file
  ✓ add entry works
  ✓ duplicate rejection works
  ✓ list works
  ✓ JSON list works
  ✓ JSON list structure
  ✓ verify_claims runs
  ✓ VERIFIED claim detected (cross-domain t1)
  ✓ SINGLE_SOURCE flagged
  ✓ CONTRADICTION_REVIEW detected (increased vs decreased)
  ✓ coverage runs
  ✓ SQ1 → covered (2+ entries, 2+ domains)
  ✓ SQ2 → weak (1 entry)
  ✓ SQ3 → gap (0 entries)
  ✓ SQ4 → gap (0 entries)
  ✓ Summary counts correct
  ✓ report_stats runs
  ✓ Topic in output
  ✓ Verification stats in output
  ✓ Tier in output
============================================================
Results: 32 passed, 0 failed
ALL CHECKS PASSED
```

### Method 2: Manual Copy (Offline)

```bash
# Create target directory
mkdir -p ~/.hermes/skills/research/hermes-hyperResearch/scripts \
         ~/.hermes/skills/research/hermes-hyperResearch/templates \
         ~/.hermes/skills/research/hermes-hyperResearch/references

# Copy all files from this repository preserving structure
cp -r ./* ~/.hermes/skills/research/hermes-hyperResearch/

# Run self-test
python3 ~/.hermes/skills/research/hermes-hyperResearch/scripts/selftest.py
```

---

## Configuration

No configuration files required. The skill operates via:

1. **SKILL_DIR** — automatically resolved by Hermes to the skill's directory
2. **Research run directory** — created per-topic at `~/.hermes/research/<slug>/`
3. **Runtime arguments** — passed via CLI to helper scripts

### Environment Variables (Optional)

```bash
# Override default research output directory
export HERMES_RESEARCH_DIR=~/my-research-output

# The skill respects this if set, otherwise uses ~/.hermes/research/
```

---

## Usage

### Quick Start (Interactive)

1. **Ask Hermes**: "Research the current state of solid-state battery commercialization"
2. Hermes loads the skill, asks 1–2 clarifying questions (mode, depth)
3. Follows the 7-phase workflow automatically
4. Delivers executive summary + full report file

### Manual CLI Workflow (For Testing/Automation)

```bash
# 1. Create run directory
mkdir -p ~/.hermes/research/solid-state-batteries
cd ~/.hermes/research/solid-state-batteries

# 2. Create plan from template
cp ~/.hermes/skills/research/hermes-hyperResearch/templates/research-plan-template.md plan.md
# Edit plan.md with your sub-questions (SQ1:, SQ2:, etc.)

# 3. Initialize evidence ledger
python3 ~/.hermes/skills/research/hermes-hyperResearch/scripts/evidence_ledger.py init evidence.jsonl

# 4. Search & score sources (example for SQ1)
echo "https://arxiv.org/abs/2301.12345
https://www.energy.gov/articles/battery-breakthrough
https://www.nature.com/articles/s41560-023-01234" > urls.txt

python3 ~/.hermes/skills/research/hermes-hyperResearch/scripts/source_score.py \
  --file urls.txt --out scores.csv

# 5. Deep-read & log claims (repeat per source)
python3 ~/.hermes/skills/research/hermes-hyperResearch/scripts/evidence_ledger.py add evidence.jsonl \
  --claim "Solid-state batteries achieve 500 Wh/kg in lab" \
  --url "https://arxiv.org/abs/2301.12345" \
  --title "High-energy solid-state batteries" \
  --quote "Our prototype demonstrates 500 Wh/kg at room temperature" \
  --subq SQ1 --accessed 2026-12-06

# 6. Verify claims
python3 ~/.hermes/skills/research/hermes-hyperResearch/scripts/verify_claims.py \
  evidence.jsonl --scores scores.csv --out verify.json

# 7. Check coverage
python3 ~/.hermes/skills/research/hermes-hyperResearch/scripts/coverage.py \
  --plan plan.md --ledger evidence.jsonl --out coverage.json

# 8. Generate methodology block
python3 ~/.hermes/skills/research/hermes-hyperResearch/scripts/report_stats.py \
  --ledger evidence.jsonl --verify verify.json \
  --queries 12 --rounds 2 --topic "Solid-state batteries"

# 9. Write report using templates/report-template.md
```

### Research Modes

Pick one mode per run (Phase 0):

| Mode | Best For | Source Priority |
|------|----------|-----------------|
| `technical` | Engineering evaluation, capability assessment | Official docs (t1), RFCs (t1), maintainer blogs (t4), benchmarks (t2) |
| `academic` | Literature-grounded answers | arXiv/DOI (t2), .edu (t1), Semantic Scholar |
| `business` | Competitor analysis, market positioning | SEC filings (t1), press releases (t4), business press (t3), forums (t5-sentiment) |
| `market` | Market sizing, forecasts, trends | Gov stats (t1), IMF/OECD (t1), industry reports, financial press (t3) |
| `general` | Default balanced mix | Balanced tiers, recency-qualified queries |

Load mode playbook:
```bash
skill_view("hermes-hyperresearch", "references/research-modes.md")
```

---

## Example Commands

### Source Scoring
```bash
# Single URL
python3 scripts/source_score.py "https://arxiv.org/abs/2401.12345"

# Batch from file with CSV output
python3 scripts/source_score.py --file urls.txt --out scores.csv

# JSON output for scripting
python3 scripts/source_score.py --file urls.txt --json
```

### Evidence Ledger
```bash
# Initialize
python3 scripts/evidence_ledger.py init evidence.jsonl

# Add claim
python3 scripts/evidence_ledger.py add evidence.jsonl \
  --claim "Claim text" --url "https://example.com" \
  --title "Page Title" --quote "Verbatim quote" \
  --subq SQ1 --accessed 2026-12-06

# List all entries
python3 scripts/evidence_ledger.py list evidence.jsonl

# List filtered by sub-question
python3 scripts/evidence_ledger.py list evidence.jsonl --subq SQ1

# JSON output
python3 scripts/evidence_ledger.py list evidence.jsonl --json
```

### Verification & Coverage
```bash
# Verify claims
python3 scripts/verify_claims.py evidence.jsonl --scores scores.csv --out verify.json

# Coverage analysis
python3 scripts/coverage.py --plan plan.md --ledger evidence.jsonl --out coverage.json

# Report methodology
python3 scripts/report_stats.py --ledger evidence.jsonl --verify verify.json \
  --queries 15 --rounds 2 --topic "Your Topic"
```

### Self-Test
```bash
python3 scripts/selftest.py
# Exit code 0 = all checks passed
```

---

## Troubleshooting

### Self-Test Fails

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ModuleNotFoundError` | Running from wrong directory | Run from skill's `scripts/` directory or use absolute paths |
| `Permission denied` | Scripts not executable | `chmod +x ~/.hermes/skills/research/hermes-hyperResearch/scripts/*.py` |
| JSON decode errors | Corrupted ledger line | Check ledger file for malformed JSON lines |
| `web_extract` returns empty | Page blocked/paywalled | Try browser tools or `blocked-page-recovery` skill; drop source if unrecoverable |

### Common Issues

| Issue | Resolution |
|-------|------------|
| **No sub-questions found in plan** | Plan must contain lines like `SQ1: Your question` — check template format |
| **Duplicate entries not skipped** | Ensure `--quote` is verbatim; hash includes claim+url+quote |
| **Contradiction false positives** | Antonym detection is lexical — adjudicate by reading both sources |
| **Single-source claims** | Either find a second independent source or mark explicitly in report |
| **Round overrun** | Max 3 rounds; check in with user before continuing |

### Debugging Tips

```bash
# Inspect ledger
python3 scripts/evidence_ledger.py list evidence.jsonl --json

# Inspect verification output
cat verify.json | jq '.'

# Inspect coverage
cat coverage.json | jq '.'

# Check source scores
cat scores.csv
```

---

## Repository Maintenance

### Updating the Skill

1. **Pull latest changes**:
   ```bash
   cd ~/.hermes/skills/research/hermes-hyperResearch
   git pull origin main
   ```

2. **Run self-test**:
   ```bash
   python3 scripts/selftest.py
   ```

3. **Verify Hermes recognizes the skill**:
   - In Hermes chat: "What research skills do you have?"
   - Should list "Hermes HyperResearch"

### Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature/your-feature`
3. Make changes, ensure all scripts pass `selftest.py`
4. Update relevant documentation (SKILL.md, references/, README.md)
5. Submit PR with description of changes and test results

### Versioning

- **Semantic Versioning** (MAJOR.MINOR.PATCH)
- Breaking workflow changes → MAJOR
- New features/scripts → MINOR
- Bug fixes, doc updates → PATCH

### Release Checklist

- [ ] `selftest.py` passes (exit 0)
- [ ] All references updated (no stale `deep-research-max` references)
- [ ] README.md examples tested
- [ ] CHANGELOG.md updated
- [ ] Git tag created: `vX.Y.Z`

---

## License

MIT License — see [LICENSE](LICENSE) for details.

---

## Support

- **Hermes Agent Documentation**: https://hermes-agent.nousresearch.com/docs
- **Issues**: GitHub Issues tab
- **Skill Development Guide**: `skill_view("hermes-agent")` in Hermes

---

*Official Hermes Agent skill repository — maintained for the Hermes community.*