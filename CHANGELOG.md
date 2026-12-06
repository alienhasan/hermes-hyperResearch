# Changelog

All notable changes to Hermes HyperResearch will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - 2026-12-06

Audit-driven correctness release. Every item below was reproduced with a probe
before being fixed, and each now has a regression check in `selftest.py`.

### Fixed — verification correctness
- **Tier classification matched URL paths and unanchored substrings.** `netflix.com`
  scored t5, `swift.com` t3, `sun.org` t1, `/files/report.gov` t1. Rules now match
  the hostname only, anchored at a domain boundary, from a data table.
- **Authoritative domains fell through to t4.** `ec.europa.eu`, `europa.eu`,
  `gov.uk`, `nature.com`, `worldbank.org`, `bis.org` were all "general blogs".
  Added EU/intergovernmental/U.S./statistical/research apex domains plus
  `.gov.xx`, `.ac.xx`, `.int` suffix rules.
- **Subdomains counted as independent publishers.** `www.reuters.com` +
  `reuters.com` produced CORROBORATED. Domains are now lowercased and collapsed
  to the registrable domain (bundled public-suffix subset).
- **CORROBORATED ignored tier.** Two forum posts produced a fact-level verdict.
  CORROBORATED now requires best tier >= t3; otherwise `WEAK_SOURCES`.
- **Contradiction detection missed real conflicts and invented others.**
  Measured 60% precision / 50% recall on a labelled set: rose/fell and
  grew faster/grew slower were missed, while "market is large" vs "market is not
  small" was flagged. Rebuilt with inflected antonym axes, structural negation
  next to a shared content word, a minimum of two shared content words, and a
  token inverted index. Scope-qualified pairs are routed to `scope_pairs`.
  Regression set now scores 1.00/1.00.
- **Paraphrases were never recognised as the same claim**, so two sources
  stating one fact in different words both stayed SINGLE_SOURCE. Claims are now
  canonicalised (percent forms, verb families) and merged above a 0.7 Jaccard
  threshold when their scope qualifiers match and they are not a contradiction
  pair; every merged group lists `claim_variants`. Disable with
  `--similarity-threshold 1.0`.
- **Adjudications were lost on every re-run.** `verify.json` was regenerated
  wholesale. `--adjudications adj.jsonl` now persists pair verdicts and
  `unresolved_contradictions` is reported separately from raw flags.
- **Missing `scores.csv` silently downgraded everything to t4.** Verification now
  reuses `source_score.py`'s tier table to classify domains itself, errors when
  an explicitly given scores file is missing, and warns when none was supplied.

### Fixed — evidence integrity
- Empty quotes, non-URLs, malformed sub-question tags and impossible dates were
  accepted. All are now rejected at `add` time.
- Entry ids joined fields with `|`, so `claim="A|B", url="C"` collided with
  `claim="A", url="B|C"`. Ids now hash JSON-framed `[claim,url,quote,subq]`.
- One quote could not serve a second sub-question (subq was outside the hash),
  so shared evidence gave no coverage credit. `subq` is now part of the id.
- `init` on an existing ledger was a no-op `touch()`, so a re-run inherited
  stale evidence. `init` now refuses a non-empty ledger unless `--force`.
- No way to withdraw a bad quote. Added `retract <id> --reason` tombstones,
  honoured by verify/coverage/report_stats.
- `list` raised `KeyError` on a line missing `id`; corrupt lines in other
  tools were silently dropped. All loaders now skip-and-report.
- `cat`-merging subagent ledgers retained duplicate ids. Added
  `evidence_ledger.py merge` (id dedupe + retraction filtering).
- Missing files produced tracebacks in coverage/verify/report_stats. All now
  exit 2 with an actionable message.

### Fixed — coverage and reporting
- `covered` was awarded at 2 entries, while Phases 2–3 require 3–8 sources.
  Threshold is now 3 entries / 2 registrable domains (configurable).
- Coverage ignored empty quotes, orphan sub-question tags, and the t5-only
  case. All three are surfaced.
- The plan parser only accepted `SQ1:`; bullets, bold, headings, en-dashes and
  numbered prefixed forms now parse.
- `report_stats.py` counted ledger rows as "sources read", used UTC for a
  non-UTC user, and crashed without `verify.json`. It now reports distinct
  URLs/domains, uses local time, discloses retractions, and states when
  verification was not run.
- No citation-grounding tool existed despite being an acceptance criterion.
  Added `cite_check.py` (report `[n]` → reference → ledger → verbatim quote).

### Fixed — robustness and docs
- Non-ASCII claims/quotes crashed under a C or Windows locale. Files are UTF-8
  and argv surrogates are recovered, so Bengali text round-trips.
- Contradiction scanning was O(n²) (18 s at 1,200 entries); an inverted index
  brings 1,200 entries under 5 s.
- `selftest.py` used a hand-written stdlib allowlist (would flag `os`, `time`),
  printed a PASS line even after recording failures, never checked
  references/templates, and asserted the buggy coverage behaviour. Rebuilt:
  100 checks, negative-heavy.
- Two divergent report specs unified under `templates/report-template.md`.
- README claimed "semantic similarity" grouping and id-deduped concatenation;
  both corrected. Removed the unimplemented `HERMES_RESEARCH_DIR` claim.
- Dangling `blocked-page-recovery` / `arxiv` references are now guarded with
  "if installed".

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
- Documentation (SKILL.md, 5 reference files, 2 templates)
- Stdlib-only test suite (selftest.py)
- Zero external dependencies; no API keys required
