# Report Templates

`templates/report-template.md` is the single source of truth for the skeleton.
This file describes what goes in each section and the variants; where the two
disagree, the template wins.

## Full structure

1. **Title + metadata line** — date, mode, distinct URLs / registrable domains,
   queries, rounds, overall confidence, word count.
2. **Executive Summary** — 5–8 sentences a decision-maker can act on; each
   load-bearing sentence carries `[n]` and its confidence.
3. **Key Findings** — bullets, each with `[n]` citations and a confidence tag.
4. **Body sections** — one per theme; facts first, then analysis.
   Contradictions are written as "Source A reports X [n]; source B reports
   Y [m]. Adjudication: …".
5. **Limitations & Open Questions** — single-source load-bearing claims,
   `WEAK_SOURCES` usage, scope differences you did not resolve, blocked
   sources, remaining coverage gaps, and anything the ledger could not settle.
6. **References** — `[n] Author/Org, "Title", URL (domain, tier), accessed
   YYYY-MM-DD.` Numbering must be dense and match `cite_check.py`.
7. **Methodology** — paste `report_stats.py` output verbatim.

## Short format (<1500 words)

Executive Summary, Key Findings, one compact Findings section, Limitations,
References, Methodology. Confidence still appears per finding — brevity is not
permission to drop grounding.

## Per-section confidence

State a confidence for each body section, derived from its claims (HIGH if all
are VERIFIED and current; LOW if any is SINGLE_SOURCE or contested). A section
cannot be more confident than its weakest load-bearing claim.

## Before delivery

```
python3 <SKILL_DIR>/scripts/cite_check.py --report <RUN>/report.md \
  --ledger <RUN>/evidence.jsonl --strict
```

Must exit 0. Delivery rule: if the full report exceeds ~40 lines of chat, post
the executive summary + key findings and attach the file.
