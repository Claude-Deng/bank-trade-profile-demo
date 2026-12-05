# GTI Demo 1.3 — Relationship Network

Version 1.3 turns the network page from a country diagram into an evidence view:
named suppliers sit on the import side, named buyers on the export side, and the
country ring stays what it always was — a statistical aggregate. Nothing on the
canvas is drawn without a record behind it.

Scope of this release: the network page only. Dashboard, Company, Report and
Coverage keep their 1.2 behaviour, eight core stories are untouched, and no new
framework, database or API shape was introduced.

## 1. Files changed

| File | Change |
| --- | --- |
| `gti/repo.py` | `_network_edges()` builds one flat edge list with `source`, `target`, `direction`, `evidence` and `aggregate`; `network()` adds named suppliers, `country_name`/`direction`/`evidence` on counterparties, `export_usd`/`import_usd` and the `summary` block |
| `gti/api.py` | unchanged routes; `/v1/entities/{uid}/network` now returns the richer payload (404 unchanged) |
| `web/v2/graph.js` | rewritten: three rings, three arrow markers, buyers as circles, suppliers as diamonds, edge click, tooltips, empty state |
| `web/v2/app.js` | `renderNetSide()` handles `center` / `country` / `buyer` / `supplier` / `edge`; legend has five entries |
| `web/v2/app.css` | `.edge-country/.edge-buyer/.edge-supplier`, supplier node, label halo, `.rowline` spacing, `.agg-note` |
| `web/v2/i18n.js` | `net.legend.supplier`, `net.supplier.role`, `net.buyer.role`, `net.kpi`, `net.buyers`, `net.months`, `net.edge.*`, `net.ev.*`, `net.empty`, `common.none` (en / vi / zh) |
| `tests/test_demo13.py` | 26 network checks |
| `docs/shots/demo13/` | six screenshots |

## 2. Node and edge semantics

| Element | Meaning | Evidence |
| --- | --- | --- |
| Centre circle | the company being viewed | company row + coverage |
| Country circle | every company in the dataset trading with that country | customs aggregates — **not** one company |
| Named buyer circle (cyan) | a buyer named on a bill of lading | `bl_records` |
| Named supplier diamond (amber) | a counterparty named in an import declaration | `trade_records.partner_entity_uid` |
| Thin slate line | centre ↔ country aggregate, no arrowhead | customs aggregates |
| Cyan line + arrow outward | centre → buyer, export | bills of lading |
| Amber line + arrow inward | supplier → centre, import | import declarations |

Unnamed import flow stays inside the country aggregate: the API only returns a
supplier node when `partner_entity_uid` resolves to a real counterparty row. That
is why CORE07 shows three suppliers and CORE08 shows none, rather than a mesh of
anonymous dots.

## 3. Verification

```
tests/test_demo13.py        26 passed
tests/test_demo12 (core)    31 passed
tests/test_demo11.py        18 passed
tests/test_demo10.py        24 passed
tests/test_phase1_api.py    33 checks, 0 failed
tests/test_phase1_1.py      17 passed, 2 not tested (HTTP cases need GTI_BASE)
tests/test_identity_vi.py   15 cases, 0 failed
```

Key figures for CORE07 (An Phát Precision Mechanics):

* countries 5, suppliers 3 (China 6,984,660 / Japan 2,514,495 / Korea 1,938,258),
  buyers 2 (Nippon Machinery 7,967,843 / Midwest Automation 6,124,560);
* exports 18,519,292, imports 11,437,413, total 29,956,705, 36 months;
* named flows (16.57M) never exceed the customs total (29.96M).

CORE08 (Đồng Tháp Agri) has no trade records: the page shows the company, dashes
instead of zeros, and the note "no counterparty is named in the demo records".
No node is invented.

## 4. Known limits

* Country nodes are aggregates; the sidebar says so, but a viewer who skims may
  still read a country circle as a company. The legend and the notice are the
  guard.
* The layout is deterministic (angle by value share) rather than force-directed;
  with 40+ named counterparties labels will crowd. The current cap is 24 buyers
  and 24 suppliers.
* Buyer lines rest on bills of lading, which cover only part of the export flow;
  the line width is therefore not comparable with customs totals.
* No PDF export of the network; the report page remains the printable artefact.

## 5. Screenshots

`docs/shots/demo13/`

1. `01-network-core07-en.png` — CORE07, English, centre selected
2. `02-network-core07-zh.png` — same, Chinese
3. `03-network-core07-vi.png` — same, Vietnamese
4. `04-network-core08-en.png` — CORE08, honest empty state
5. `05-buyer-side-zh.png` — buyer selected, B/L evidence
6. `06-network-core08-zh.png` — CORE08 in Chinese

## 6. Run

```
python -m uvicorn app:app --host 127.0.0.1 --port 8000
# http://127.0.0.1:8000/v2/#/network/vn-core-07
```
