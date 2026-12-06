# Research Modes — source priorities, angles, report emphasis

Pick ONE mode per run. Blend only when the user explicitly asks.

## technical (engineering evaluation)
Sources: official docs (t1/official project domains), RFCs/standards
(t1), GitHub repos/releases, engineering blogs from maintainers (t4),
benchmarks papers (t2). Angles: current capability, version/ecosystem
state, performance data, failure modes, adoption. Report emphasis:
facts vs. marketing separation; version numbers + dates mandatory.
Red flag: blog claims about capability without primary confirmation.

## academic (literature-grounded)
Sources: arXiv/DOI journals (t2) via the `arxiv` skill for retrieval,
Semantic Scholar, university pages (t1 edu). Angles: consensus view,
active debates (contradictions expected — report them), key papers
(method, sample, finding), replication status. Report emphasis: claim →
study mapping; never generalize beyond what studies measured. Red flag:
single-study findings stated as consensus.

## business / competitor
Sources: SEC/regulatory filings (t1), official company pages & press
releases (t4-primary), reputable business press (t3), review platforms
and forums (t5 — sentiment only, never facts). Angles: positioning,
pricing, funding, headcount signals, product velocity, customer
sentiment. Report emphasis: separate verified facts from analyst
opinion; date-stamp everything (this space moves fast).

## market
Sources: government statistics (t1), central banks, international orgs
(IMF/OECD/World Bank), industry reports, financial press (t3).
Angles: size, growth, drivers, constraints, regional differences,
forecasts vs. realized numbers. Report emphasis: cite the vintage of
every statistic; flag when sources disagree on market size (common) and
explain methodology differences.

## general (default)
Balanced mix per source-evaluation.md tiers; news-sensitive topics get
recency-qualified queries; prefer t1/t2 anchors for load-bearing claims.