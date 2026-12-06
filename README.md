# Hermes HyperResearch

<img width="1145" height="196" alt="Hermes_Caught_1145x196" src="https://github.com/user-attachments/assets/3e808c35-0495-4beb-8b83-f28947c13be5" />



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
| **Evidence Ledger** | Append-only JSONL log — every claim tied to source URL, verbatim quote, sub-question tag, access date; validated on write, retractable via tombstones |
| **Source Tier Scoring** | Hostname-anchored tier classification (t1 authoritative → t5 forums/social) with registrable domain and `matched_rule` for auditability |
| **Cross-Source Verification** | Groups identical and near-identical claims (canonical tokens, audited `claim_variants`) and collapses subdomains to the registrable publisher; verdicts: VERIFIED, CORROBORATED, WEAK_SOURCES, SINGLE_SOURCE |
| **Contradiction Detection** | Inflected antonym axes + structural negation, with scope-qualified pairs split out; verdicts persist in an adjudication file |
| **Citation Grounding** | `cite_check.py`: every `[n]` → reference → ledger row → non-empty verbatim quote |
| **Gap Analysis** | Compares research plan sub-questions against ledger coverage; reports orphans and empty-quote entries |
| **Recursive Research Rounds** | Up to 3 targeted follow-up rounds to close gaps |
| **Parallel Subagent Support** | Delegate sub-question batches to subagents; merge with `evidence_ledger.py merge` (id dedupe) |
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
│   ├── source_score.py           # URL → tier/score, registrable domain, matched_rule
│   ├── evidence_ledger.py        # JSONL ledger CLI (init/add/list/retract/merge/stats)
│   ├── verify_claims.py          # Corroboration, contradiction + scope detection, adjudications
│   ├── coverage.py               # Plan vs. ledger gap analysis (thresholds, orphans)
│   ├── cite_check.py             # Report citations → references → ledger grounding
│   ├── report_stats.py           # Methodology block generator
│   └── selftest.py               # Offline stdlib-only regression suite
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
| `source_score.py` | Classify URL hostname into tier (t1–t5), with registrable domain and matched rule | URL(s) or file | CSV/JSON with tier, score, domain, registrable, matched_rule |
| `evidence_ledger.py` | Validated append-only claim log; retract, merge, stats | claim, url, title, quote, subq, date | JSONL ledger file |
| `verify_claims.py` | Group claims, count distinct publishers, detect contradictions and scope differences | ledger + scores.csv [+ adj.jsonl] | verify.json with verdicts and unresolved count |
| `coverage.py` | Compare plan sub-questions against ledger entries | plan.md + ledger | coverage.json (covered/weak/gap + orphans) |
| `cite_check.py` | Ground every report citation in the ledger | report.md + ledger | pass/fail with coded issues |
| `report_stats.py` | Generate standardized Methodology block | ledger + verify.json + metadata | Markdown methodology section |
| `selftest.py` | Offline regression suite (stdlib only) | — | Exit 0 = all checks passed |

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
git clone https://github.com/alienhasan/hermes-hyperResearch.git \
  ~/.hermes/skills/research/hermes-hyperResearch

# Verify installation
python3 ~/.hermes/skills/research/hermes-hyperResearch/scripts/selftest.py
```

Expected output (abridged; 100 checks total, ending with):
```
Results: 100 passed, 0 failed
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

### Run Directory

Each run lives in `~/.hermes/research/<slug>/` and contains `plan.md`,
`urls.txt`, `scores.csv`, `evidence.jsonl`, `adj.jsonl`, `verify.json`,
`coverage.json`, `STATE.md` and `report.md`. Use a new slug per run:
`evidence_ledger.py init` refuses to reuse a populated ledger unless you pass
`--force` (which discards the old evidence deliberately).

---

## Usage

### Quick Start (Interactive)

1. **Ask Hermes**: "Research the current state of solid-state battery commercialization"
2. Hermes loads the skill and confirms mode/depth only if the request is ambiguous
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

# 6. Verify claims (adjudications persist across re-runs)
python3 ~/.hermes/skills/research/hermes-hyperResearch/scripts/verify_claims.py \
  evidence.jsonl --scores scores.csv --adjudications adj.jsonl --out verify.json

# 6b. Record a verdict for each CONTRADICTION_REVIEW pair, then re-run
#     echo '{"pair_id":"a1b2c3d4e5f6","verdict":"false_positive","note":"different scopes"}' >> adj.jsonl

# 7. Check coverage (default: 3 entries x 2 registrable domains)
python3 ~/.hermes/skills/research/hermes-hyperResearch/scripts/coverage.py \
  --plan plan.md --ledger evidence.jsonl --scores scores.csv --out coverage.json

# 8. Generate methodology block
python3 ~/.hermes/skills/research/hermes-hyperResearch/scripts/report_stats.py \
  --ledger evidence.jsonl --verify verify.json \
  --queries 12 --rounds 2 --topic "Solid-state batteries"

# 9. Write report using templates/report-template.md, then ground it
python3 ~/.hermes/skills/research/hermes-hyperResearch/scripts/cite_check.py \
  --report report.md --ledger evidence.jsonl --strict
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

# Retract a bad entry (tombstone, history preserved)
python3 scripts/evidence_ledger.py retract evidence.jsonl <id> --reason "mis-quoted"

# Merge subagent ledgers (id dedupe, retractions applied)
python3 scripts/evidence_ledger.py merge evidence.jsonl parts/sq1-3.jsonl parts/sq4-6.jsonl

# Health summary
python3 scripts/evidence_ledger.py stats evidence.jsonl
```

### Verification & Coverage
```bash
# Verify claims (adjudications persist)
python3 scripts/verify_claims.py evidence.jsonl --scores scores.csv \
  --adjudications adj.jsonl --out verify.json

# Coverage analysis (thresholds, orphans, empty quotes)
python3 scripts/coverage.py --plan plan.md --ledger evidence.jsonl \
  --scores scores.csv --out coverage.json

# Ground the finished report
python3 scripts/cite_check.py --report report.md --ledger evidence.jsonl --strict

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
| **No sub-questions found in plan** | The tag must start the line: `SQ1: …`, `- SQ1 — …`, `**SQ1:** …`, `1. SQ1: …` |
| **Empty quote rejected** | Intended. A claim without a verbatim quote is not evidence — re-read the source |
| **init refuses to run** | The ledger already has evidence. Use a new slug, or `--force` to discard it deliberately |
| **Duplicate entries not skipped** | The id hashes claim+url+quote+subq; any difference makes a new entry |
| **Contradiction false positives** | Impossible to eliminate — adjudicate in `adj.jsonl`; scope-qualified pairs go to `scope_pairs` |
| **Claim came back SINGLE_SOURCE** | Paraphrases are not merged. Log a shared claim sentence the quotes both support, or keep both attributed |
| **Uncited ledger entry (cite_check E6)** | Either cite it in the report or retract it — an entry that supports nothing is dead weight |
| **Single-source claims** | Either find a second independent publisher or mark explicitly in the report |
| **Round overrun** | Max 3 rounds; check in with the user before continuing |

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
