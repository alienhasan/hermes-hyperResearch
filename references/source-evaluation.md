# Source Evaluation Rubric

`source_score.py` encodes this rubric as **data, matched against the hostname
only** (never the URL path). Tier is a prior, not a verdict: a t1 page can
still be wrong or stale, so adjudicate per claim.

| Tier | Base | Examples | Use for |
|------|------|----------|---------|
| t1_authoritative | 100 | `.gov` / `.gov.xx` / `.mil` / `.int` / `.ac.xx`; europa.eu (incl. ecb, ec.europa.eu); gov.uk; who.int; un.org; worldbank.org; imf.org; oecd.org; bis.org; wto.org; sec.gov; federalreserve.gov; national statistics offices | load-bearing facts, statistics, regulation |
| t2_academic | 80 | arXiv, bioRxiv/medRxiv, DOI journals, PubMed/NCBI, Nature, Science, IEEE/ACM, Springer, Wiley, Elsevier, JSTOR, PLOS, Lancet/NEJM/BMJ | academic mode core; technical claims |
| t3_major_media | 60 | Reuters, AP, Bloomberg, FT, WSJ, BBC, Guardian, Economist, NPR, DW, Al Jazeera, NYT, WaPo, Politico, Axios, CNBC | current events, business facts |
| t4_general | 40 | company blogs, docs sites, industry blogs, Wikipedia (lead-finder only) | context, leads to verify elsewhere |
| t5_forums_social | 20 | Reddit, HN, Stack Overflow, Quora, X, YouTube, TikTok, Facebook, Instagram, LinkedIn | sentiment and lead discovery ONLY — never sole support for a report claim |

Modifiers: +5 https; +5 date-in-URL recency signal; cap 100.

Every row in `scores.csv` also carries `registrable` (the eTLD+1, e.g.
`news.reuters.com` → `reuters.com`) and `matched_rule` (the domain or TLD rule
that fired, or `default`). Use `matched_rule` when a tier looks wrong — it
tells you whether to fix the table or the URL.

Why hostname-only and anchored: version 1.0.0 searched unanchored patterns
against the hostname *and the path*, which produced `netflix.com → t5`,
`swift.com → t3`, `sun.org → t1` and `.../report.gov → t1`. If you extend the
table, keep the boundary semantics: a domain entry matches itself or a
subdomain, nothing else.

Operational rules:
- A report's load-bearing claims (the ones the executive summary rests on)
  each need ≥1 t1/t2 source in their claim group, or an explicit
  single-source label.
- t5 entries belong in the ledger with `--note "sentiment only"`. Verification
  returns `WEAK_SOURCES` for a 2+ domain group whose best tier is below t3 —
  that is context, not corroboration.
- Wikipedia: use it to find primary sources; cite those instead.
- Preprints (arXiv/bioRxiv): fine for "what the research says"; add
  "peer-reviewed status unknown" when true.
- Add `--tier` to ledger entries only when you have classified the URL
  yourself (e.g. an internal document); otherwise let `scores.csv` decide.
