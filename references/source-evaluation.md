# Source Evaluation Rubric

source_score.py encodes this table. Tier is a prior, not a verdict:
a t1 page can still be wrong or stale; adjudicate per claim.

| Tier | Score base | Examples | Use for |
|------|-----------|----------|---------|
| t1_authoritative | 100 | .gov, .edu, .mil, .int, WHO, UN, OECD, IMF, IETF, W3C, ISO, SEC/EDGAR | load-bearing facts, statistics, regulation |
| t2_academic | 80 | arXiv, PubMed, DOI journals, IEEE/ACM, Springer/Elsevier/Wiley, JSTOR, Semantic Scholar | academic mode core; technical claims |
| t3_major_media | 60 | Reuters, AP, Bloomberg, FT, WSJ, BBC, Guardian, Economist, NPR, DW | current events, business facts |
| t4_general | 40 | company blogs, docs sites, industry blogs, Wikipedia (lead-finder only) | context, leads to verify elsewhere |
| t5_forums_social | 20 | Reddit, HN, Stack Overflow, Quora, X, YouTube | sentiment and lead discovery ONLY — never sole support for a report claim |

Modifiers: +5 https; +5 date-in-URL recency signal; cap 100.

Operational rules:
- A report's load-bearing claims (the ones the executive summary rests
  on) must each have ≥1 t1/t2 source in their ledger group or be
  explicitly marked single-source.
- t5 can only appear in the ledger with notes=sentiment and must never
  be the sole entry for a claim group.
- Wikipedia: use it to find primary sources; cite those instead.
- Preprints (arXiv/bioRxiv): fine for "what the research says"; add
  "peer-reviewed status unknown" when true.