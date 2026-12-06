# Research Modes — source priorities, angles, report emphasis

Pick ONE mode per run. Blend only when the user explicitly asks.

## technical (engineering evaluation)
Sources: official docs (t1/official project domains), RFCs/standards (t1),
GitHub repos/releases, maintainer engineering blogs (t4), benchmark papers
(t2). Angles: current capability, version/ecosystem state, performance data,
failure modes, adoption. Report emphasis: separate facts from marketing;
version numbers + dates mandatory. Red flag: a blog claiming capability with no
primary confirmation.

## academic (literature-grounded)
Sources: arXiv/DOI journals (t2; use the `arxiv` skill for retrieval if it is
installed, otherwise `web_search` + `web_extract` on arXiv/PubMed), Semantic
Scholar, university pages (t1 edu). Angles: consensus view, active debates
(contradictions expected — report them), key papers (method, sample, finding),
replication status. Report emphasis: claim → study mapping; never generalize
beyond what studies measured. Raise coverage to `--min-entries 4`. Red flag:
single-study findings stated as consensus.

## business / competitor
Sources: SEC/regulatory filings (t1), official company pages & press releases
(t4-primary), reputable business press (t3), review platforms and forums (t5 —
sentiment only). Angles: positioning, pricing, funding, headcount signals,
product velocity, customer sentiment. Report emphasis: separate verified facts
from analyst opinion; date-stamp everything (this space moves fast). Press
releases agreeing with each other are one company's voice, not corroboration.

## market
Sources: government statistics (t1), central banks, international orgs
(IMF/OECD/World Bank), industry reports, financial press (t3). Angles: size,
growth, drivers, constraints, regional differences, forecasts vs realized
numbers. Report emphasis: cite the vintage of every statistic (`--published`);
when sources disagree on market size (common), present both and explain the
methodology difference instead of averaging them.

## general (default)
Balanced mix per source-evaluation.md; news-sensitive topics get
recency-qualified queries; prefer t1/t2 anchors for load-bearing claims.
Default coverage threshold: 3 entries across 2 registrable domains.

## Mode → verification expectations

| Mode | Typical best tier | Coverage | Notes |
|---|---|---|---|
| technical | t1 docs + t2 benchmarks | 3×2 | version-pinned claims; check dates |
| academic | t2 majority | 4×2 | contradictions are findings, not noise |
| business | t1 filings + t3 press | 3×2 | t5 only for sentiment |
| market | t1 statistics | 3×2 | always record statistic vintage |
| general | t1/t3 | 3×2 | default |
