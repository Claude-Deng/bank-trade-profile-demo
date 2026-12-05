# GTI 4.5 — Product-level Peer Intelligence

`gti/peer_intel.py` computes five matching levels from the same window and
validity filter (positive USD, non-transit, export direction, 18 months).

CORE01 (HS 854442, own exports USD 11,051,635):

| Level | Peers |
|---|---|
| exact_product / HS6 | 43 |
| HS4 | 43 |
| HS2 | 43 |
| industry | 43 |

Peer exports in the same product: USD 44,335,801 across the 43 companies.
Top peer markets: US 43 peers / USD 34.7M, CN 36 / 16.9M, JP 36 / 14.0M,
KR 31 / 10.1M, DE 32 / 9.9M, NL 25 / 7.0M.

Whitespace levels (evidence, not size): A peers + origin demand, B origin demand
with thin peers, C peers without demand data, D weak evidence. CORE01: CN = A
(36 peers, USD 16.9M peer exports, USD 185.8M origin demand), IN = C (19 peers,
USD 4.5M, no demand rows).
