# GTI 4.4 — Synthetic Market Intelligence Data

Scenario `gti-4.4`, window 18 months (2024-07 … 2025-12), all rows marked synthetic.

| Table | Rows | Meaning |
|---|---|---|
| products | 26 | HS6 → chapter + industry, EN/VI names |
| company_products | 2,016 | each company's own exported HS6 |
| market_import_stats | 14,193 | market × HS6 × month × origin country |
| buyer_purchases | 4,345 | buyer-level purchases inside a market/HS6 |

Consistency check: the VN-origin rows of `market_import_stats` equal the customs
export total per market and month. Example: US, all months, origin VN =
USD 357,641,929.08, identical to `trade_records` (difference 0.00).

Consequence: market demand is a derived, explainable layer — the VN slice is the
company's own export statistics, the rest is a synthetic competitive split. No
row claims to be official import data.
