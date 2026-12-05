# GTI Demo Data Strategy — Vietnam-first Presentation Dataset

**Version:** Phase 1.2 · 5 December 2026
**Scope:** data audit, Vietnam-first defaults, eight core demo companies
**Status:** implemented, all test suites green

---

## 1. What was wrong (audit)

| # | Finding | Evidence | Fix |
|---|---------|----------|-----|
| 1 | Landing dashboard counted the whole database | `gti/repo.py::dashboard()` had no country filter; CN legacy rows dominated value ranking | `dashboard(conn, country="VN")`, `?country=GLOBAL` opens the full market |
| 2 | Company register had no default country | `/v1/entities` returned CN rows first (sorted by value) | default `country="VN"`, `country=ALL` restores the global list |
| 3 | Vietnamese sample was random | `gti/datasets/vn_demo.py` combined legal form + industry + brand + province randomly; buyers were generic (`Northwind Trading`) | new curated layer `gti/datasets/core_demo.py` with eight written stories |
| 4 | Trade rows could duplicate | `trade_records.record_id` has no unique key, so `INSERT OR REPLACE` appended | build clears its own rows first; one-off de-duplication applied (`51,792 → 51,756`) |
| 5 | Coverage page crashed on unconfigured countries | counterparty markets (DE, US, JP…) are not country configs → `KeyError: 'country_name'` | unknown codes fall back to `enabled: false` and are labelled by code |

The two defaults are deliberate: GTI is a global product, but Phase 1 sells Vietnam. The global dataset stays one click away.

---

## 2. Data layers

| Layer | Size | Purpose |
|-------|------|---------|
| Core demo companies | 8 | the only companies used to tell a story on stage |
| Relationship network | 30 counterparties + 369 named buyers + 144 bills of lading | makes the network graph look like trade, not random wiring |
| Background pool | ~800 Vietnamese companies (567 with trade) | search, industry distribution, market statistics, comparisons |

Totals after rebuild: **808 VN entities**, **21,634 VN trade records** (2023-01 → 2025-12); global view **1,138 entities / 51,756 records** (CN 2025-01 → 2026-09). China is kept as a market inside the global network, not as the home market.

---

## 3. The eight stories

| ID | Company | Industry | What the demo shows |
|----|---------|----------|---------------------|
| CORE01 | Công ty Cổ phần Điện tử Sao Mai | Electronics | export compounding ~3.5%/month, EU market added in 2024-07, spread buyers |
| CORE02 | Công ty TNHH Nội thất Gỗ Việt Thanh | Furniture | 68% of value to the US, then a −60% month in 2025-06: concentration risk |
| CORE03 | Công ty Cổ phần Cà phê Đắk Lắk Xanh | Coffee | EU share climbing from 2024-10 while US softens |
| CORE04 | Công ty TNHH Thủy sản Cà Mau Biển Đông | Seafood | −55% shock in 2025-08 and one buyer (Gulf Coast) disappears |
| CORE05 | Công ty Cổ phần Dệt may Hưng Yên | Garments | 3 buyers, largest at ~40%: buyer-concentration story |
| CORE06 | Công ty TNHH Giày dép Hải Phòng Star | Footwear | first record 2024-09: newcomer, short history, no comparable base |
| CORE07 | Công ty Cổ phần Cơ khí Chính xác An Phát | Machinery | imports 38% from JP/KR/CN/DE; suppliers dominate the network |
| CORE08 | Công ty TNHH Nông sản Đồng Tháp Xanh | Agriculture | identity and registration only, zero trade records — "no data is not zero" |

Every company is fictional; the dataset is synthetic everywhere and says so in the UI, the API (`data_status`) and the footer.

---

## 4. API and UI changes

- `GET /v1/dashboard` — default `country=VN`; `country=GLOBAL` for the whole database. Response adds `scope`, `global_totals`, and `featured` lists the eight core companies first.
- `GET /v1/entities` — default `country=VN`; `country=ALL` to browse everything; `industry_en` for the English UI.
- `GET /v1/entities/{uid}/network` — adds `suppliers` (counterparties aggregated through `partner_entity_uid`) and a flat `edges` array (`kind = country | supplier | buyer`, with value, records, first/last month, direction).
- `GET /v1/entities/{uid}/report` — unchanged contract; facts are derived from verified identifiers and recorded months, not from the company name.
- Front end (`web/v2`): **Vietnam / Global** switch in the hero, register defaults to Vietnam, featured cards show the eight stories, network page gains a *Suppliers (import side)* panel, and three languages stay complete (`en`, `vi`, `zh`).

Run: `python -m uvicorn app:app --host 127.0.0.1 --port 8000` → `http://127.0.0.1:8000/v2/`.

---

## 5. Tests

| Suite | Result |
|-------|--------|
| `tests/test_demo10.py` | 24 passed |
| `tests/test_demo11.py` | 18 passed |
| `tests/test_phase1_api.py` | 33 checks passed |
| `tests/test_phase1_1.py` | 17 passed, 2 not tested (live-only) |
| `tests/test_identity_vi.py` | 14 cases, 0 failed |

Each suite is a standalone script that starts nothing; run the server first.

---

## 6. Known limits

1. Vietnam has 36 months of history, so year-on-year comparisons use equal windows and cannot use a five-year trend.
2. The relationship graph shows **observed trade**, not ownership or contracts; the UI says so above the canvas.
3. Counterparty companies are lightweight by design (name, country, direction, value); they are not full profiles.
4. Bill-of-lading coverage is partial: 145 of 1,100 entities have any B/L, which is realistic and used in the narrative ("no B/L is not no activity").
5. The map is a schematic projection with a minimal land outline; it is labelled as an illustration, not a border-accurate map.

---

## 7. Next

- Investor script: 12 minutes on the eight stories (dashboard → CORE01 growth → CORE02 concentration → CORE04 shock → CORE07 suppliers → CORE08 no-data → report).
- Replace `vn_demo.py` background generator with a rules-based one so industry/product pairs stay coherent.
- Add a `data_quality` panel that surfaces the de-duplication and the 1899/negative rows from the legacy CN extract.
