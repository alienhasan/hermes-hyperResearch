# Verification Playbook

## Claim verdicts (`verify_claims.py`)

Grouping starts from normalized claim text (lowercased, whitespace-collapsed),
then merges near-identical paraphrases — see "Merging paraphrases" below.
Domains are collapsed to the **registrable domain**, so `www.reuters.com` /
`news.reuters.com` / `REUTERS.COM` count as one publisher.

- **VERIFIED** — same claim from ≥2 registrable domains and the best tier is
  t1 or t2. May be stated as fact.
- **CORROBORATED** — ≥2 registrable domains, best tier t3 or better. State as
  fact with normal confidence.
- **WEAK_SOURCES** — ≥2 domains but every one is t4/t5. Sentiment or lead
  context only. Never the sole support for a load-bearing claim.
- **SINGLE_SOURCE** — one publisher. Report with attribution ("According to X,
  …") or chase a second independent source.
- **CONTRADICTION_REVIEW** — see below.

Merging paraphrases: before verdicts are assigned, claims are canonicalised
(`12 percent` → `12pct`; a small verb-family map collapses grew/rose/expanded
→ increase, fell/declined/dropped → decrease) and merged when the Jaccard
similarity of their content words is ≥0.7, their lengths are comparable, and
their place/time qualifiers are identical. Merged groups list every wording in
`claim_variants`, so you can audit what was treated as one assertion. Pairs
that were flagged as contradictions are never merged. Set
`--similarity-threshold 1.0` to disable merging and get exact-text grouping
only.

Merging will not catch real synonymy that is outside the table (e.g. "market
size" vs "total addressable spend"). Two single-source claims that clearly
state the same fact can be forced together by logging one shared claim
sentence both quotes support, or kept as separate attributed statements. Do
not inflate confidence by hand.

## Contradictions

The detector flags a pair when the claims share ≥2 content words (prefix
tolerant, so *achieve*/*achieved* match) **and** either:

- carry opposite polarity on an antonym axis (increase/decrease, higher/lower,
  faster/slower, legal/illegal, effective/ineffective, with inflected forms:
  rose/fell, grew/shrank, lost/gained), or
- one inserts a negation directly before a shared content word
  ("did **not** achieve", "**never** reached").

If the contrasting claims also differ in a place/time qualifier ("in Europe"
vs "in Asia", "in 2024" vs "in 2020"), the pair is routed to `scope_pairs` as
**SCOPE_DIFFERENCE** instead of `contradiction_pairs`. Read both before
deciding: scope differences are frequently compatible, but occasionally they
are the real story.

What the detector cannot do: understand implication, numeric disagreement
("12%" vs "15%" is not an antonym), or negation expressed lexically
("failed to", "lacks"). Read the pairs; do not treat `Contradictions: 0` as
proof that sources agree — treat it as "nothing lexical triggered".

### Adjudication (required, and persisted)

Every `CONTRADICTION_REVIEW` must be resolved by reading both sources, then
appending one line to `adj.jsonl`:

```json
{"pair_id": "a1b2c3d4e5f6", "verdict": "real_conflict", "note": "2024 vs 2025 figures; both correct for their period"}
```

`verdict` ∈ `real_conflict | false_positive | scope_difference`. Re-run
verification with `--adjudications adj.jsonl`; the pair keeps its resolution
across runs and `unresolved_contradictions` drops. The report's Methodology
block quotes the unresolved count, so the acceptance test
("0 unresolved flags") is now machine-checkable.

## Corroboration discipline

- Distinct **publishers** only. Syndicated copies of one article = one source,
  even on different domains — ask "could B have copied A?".
- Recency conflicts: newer authoritative data supersedes older, but say so
  explicitly ("earlier figures reported X; updated figures show Y").
- Numeric claims need the same unit, period and population before they count
  as agreement.

## Confidence rubric (state in the report header and per major claim)

- **HIGH** — VERIFIED, sources current, no unresolved contradiction flags.
- **MEDIUM** — CORROBORATED, or a t3-only corroboration, or a minor scope
  caveat that you name.
- **LOW** — any load-bearing claim is SINGLE_SOURCE, WEAK_SOURCES, or sources
  conflict without an adjudication.

## Coverage thresholds (`coverage.py`)

- `covered` — ≥3 live entries across ≥2 registrable domains, at least one
  non-empty verbatim quote each (`--min-entries` / `--min-domains` to tune;
  academic runs often use 4).
- `weak` — fewer entries/domains, or all sources t5, or entries whose quotes
  are empty (counted as invalid, not as coverage).
- `gap` — no usable evidence.
- `orphan_subqs` — ledger tags that do not appear in the plan. Either add the
  sub-question to the plan or retag the evidence; do not leave it dangling.

## Citation grounding (`cite_check.py`)

`[n]` → reference line → URL → ledger row → non-empty verbatim quote.

- E1 citation with no reference entry
- E2 duplicate reference number
- E3 reference with no URL
- E4 reference URL absent from the ledger
- E5 ledger row with an empty quote
- E6 ledger row never cited (`--strict` makes this an error)

Reference format: `[n] Author/Org, "Title", URL (domain, tier), accessed
YYYY-MM-DD.` The in-text claim must be checkable against the logged quote — a
paraphrase is fine only if the quote contains the supporting sentence, not a
tangentially related passage.
