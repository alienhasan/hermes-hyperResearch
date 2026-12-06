# Verification Playbook

## Ledger verdicts (verify_claims.py)
- VERIFIED — identical claim from ≥2 distinct domains including a
  t1/t2 source. May be stated as fact.
- CORROBORATED — identical claim from ≥2 distinct domains, best tier
  ≥3. State as fact with normal confidence.
- SINGLE_SOURCE — one source only. Report with attribution
  ("According to X, ...") or chase a second source.
- CONTRADICTION_REVIEW — similar claims where one carries negation or
  antonym signal. You MUST read both sources. If the conflict is real,
  report both positions with citations and explain plausible causes
  (different dates, scopes, methodologies). If it was a false positive
  (different scopes), log a note and proceed.

## Corroboration discipline
- Distinct domains only. Syndicated copies of one article = one source.
- Independence check: ask "could source B have just copied source A?"
  If yes, weight accordingly in prose.
- Recency conflicts: newer authoritative data supersedes older, but say
  so explicitly ("earlier figures reported X; updated figures show Y").

## Confidence rubric (state in report header and per major claim)
- HIGH — VERIFIED, sources current, no contradiction flags.
- MEDIUM — CORROBORATED, or t3-only corroboration, or minor scope caveats.
- LOW — any load-bearing claim is SINGLE_SOURCE or sources conflict.

## Citation grounding format
[n] maps to: Author/Org, "Title", URL (domain, tier), accessed YYYY-MM-DD.
In-text claims must be checkable against the logged verbatim quote.
If a claim paraphrases, the quote must still contain the supporting
sentence(s) — not a tangentially related passage.