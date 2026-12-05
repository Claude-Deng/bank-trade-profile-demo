# GTI 4.6 — Commercial Opportunity Engine

`gti/opportunity_engine.py`, rule version `gti-4.6.1`. Score weights:
demand 25, growth 15, peer 15, product 15, buyer 20, readiness 10. Missing
dimensions are removed from the denominator and recorded in `data_gaps`.

CORE01 returns 8 opportunities: market_expansion IN 73.9 (medium),
buyer_acquisition US 71.2 (medium, ~USD 39k indicative), market_expansion CN 66.9
(high confidence). Every item carries `evidence_level`, `confidence_score`,
`confidence_band`, `rule_version` and `data_gaps`.

CORE08 (no trade records) returns `insufficient = true` with zero opportunities —
an empty answer, not a zero score.

Determinism: two independent runs over the same database return identical
(type, market, score) tuples.
