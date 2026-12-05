# GTI 4.7 — AI Commercial Advisor

`gti/advisor.py` builds a context from 4.5/4.6 (never from raw SQL) and renders
five layers: Observed evidence → Analytical findings → Hypotheses to validate →
Recommended next steps → Data gaps.

With no `GTI_LLM_*` configuration the advisor returns `llm_used = false` and the
deterministic template, so the product works offline; when a model is configured
its prose is attached as `narrative` and the structured sections stay unchanged.

UI: the company page gains a "Market intelligence" block — product peer table,
markets not entered (A/B/C/D), ranked opportunities with confidence bands, and
the five-layer briefing. Trilingual (zh/en/vi). Companies without trade records
show an explicit empty state instead of empty tables.

Known limitations: briefing sentences are generated in English (localised
section titles only); peer matching relies on simulated HS6 classification, which
is labelled in the UI and in every API response.
