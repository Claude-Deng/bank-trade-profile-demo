# GTI 4.8-A.1 — Data Quality Report

Database: `D:\harnessspaces\bank_demo_data\demo.db`  
Scenario: `gti-4.8`  
Checks: **24 passed / 24 total**

| # | Check | Value | Result | Note |
|---|---|---|---|---|
| 1 | market matrix combinations | 4992 | PASS | 8 markets x 26 HS6 x months |
| 2 | matrix months | 24 | PASS | 24 months required for 12v12 growth |
| 3 | matrix products | 26 | PASS |  |
| 4 | combinations without VN exports | 2481 | PASS | demand independent of VN footprint |
| 5 | non-positive market totals | 0 | PASS |  |
| 6 | rows missing quantity | 0 | PASS |  |
| 7 | negative values | 0 | PASS |  |
| 8 | duplicate market/origin/period rows | 0 | PASS |  |
| 9 | combinations without a VN origin row | 0 | PASS |  |
| 10 | buyer purchase rows | 4861 | PASS |  |
| 11 | buyer rows without a buyer entity | 0 | PASS |  |
| 12 | buyer country != destination | 0 | PASS |  |
| 13 | named supplier rows | 1733 | PASS |  |
| 14 | unknown supplier rows | 3128 | PASS | unknown must stay distinguishable |
| 15 | named supplier without entity | 0 | PASS |  |
| 16 | supplier country != entity country | 0 | PASS |  |
| 17 | unknown supplier with entity | 0 | PASS |  |
| 18 | purchases without product id | 0 | PASS |  |
| 19 | purchases above market value | 0 | PASS |  |
| 20 | products with category | 26 | PASS |  |
| 21 | products missing material/application | 0 | PASS |  |
| 22 | company_products with invalid status | 0 | PASS |  |
| 23 | buyer rows without provenance | 0 | PASS |  |
| 24 | invalid period format | 0 | PASS |  |

## Unresolved / limitations

- The demo dataset only contains company entities for VN and CN; named suppliers can therefore
  only be drawn from those two countries. Purchases whose origin is DE/US/JP/KR/TW/IN/TH/MY/ID
  are retained as `unknown_supplier` instead of inventing an entity.
- `exact_product` remains explicitly unavailable (`exact_product_available=false`); peer levels
  start at HS6 and every HS6 code is synthetic.
- Buyer purchases are a procurement sample, so they reconcile against the market total only as
  an upper bound (`sum(purchases) <= market value`), not as a full population.
