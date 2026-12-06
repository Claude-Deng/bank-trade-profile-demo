"""GEI 6.3.3.1 — navigation history and rendering stability guard rails.

Pins the three P0 contracts:
* one stable company DOM (identity is filled in place, no second view swap);
* a single navigation history (tab pushState carries the entity, popstate
  restores the tab without re-rendering the profile);
* a validated ``returnTo`` for the network page instead of an untyped flag.
"""
import io
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def js(name):
    return io.open(ROOT / "web" / "v2" / name, encoding="utf-8").read()


def test_company_shell_has_identity_and_panes_hosts():
    s = js("app.js")
    skel = s[s.index("function companySkeleton()"):s.index("async function renderCompany")]
    assert 'id="ent-identity"' in skel
    assert 'id="ent-panes"' in skel


def test_identity_is_filled_in_place_not_by_rewriting_view():
    s = js("app.js")
    body = s[s.index("async function renderCompany"):s.index("/* ---------------- network")]
    assert 'document.getElementById("ent-identity")' in body
    assert "ident.innerHTML = identityHtml" in body
    # the full-view write may only survive as the no-host fallback
    assert body.count("view.innerHTML = identityHtml + ") <= 1


def test_profile_clears_placeholder_before_mounting_panes():
    s = js("profile.js")
    mount = s[s.index("async function mount(view, ctx)"):s.index("window.__applyEntityTab = applyTab")]
    assert 'body.innerHTML = ""' in mount
    assert "body.appendChild(tabs)" in mount


def test_tab_history_carries_entity_and_popstate_restores_it():
    app = js("app.js")
    prof = js("profile.js")
    assert "history.pushState({ tab: id, entity: uid }" in prof
    assert 'window.addEventListener("popstate"' in app
    assert "window.__applyEntityTab(tab, false)" in app


def test_popstate_does_not_route_when_tab_is_restored():
    s = js("app.js")
    handler = s[s.index('window.addEventListener("popstate"'):]
    handler = handler[: handler.index("});") + 3]
    assert "return;" in handler
    assert "route();" in handler


def test_network_link_encodes_a_full_return_to():
    prof = js("profile.js")
    assert "returnTo=${encodeURIComponent(" in prof
    assert '#/entity/" + ((graph.center || {}).uid || "") + "/graph' in prof


def test_network_back_target_validates_return_to():
    s = js("app.js")
    fn = s[s.index("function networkBackTarget"):s.index("async function renderNetwork")]
    assert 'r.indexOf("#/entity/" + uid + "/") === 0' in fn
    assert "ENTITY_TABS.indexOf(tab) >= 0" in fn
    assert "decodeURIComponent(returnTo)" in fn
    assert 'fallback = "#/entity/" + uid + "/graph"' in fn
    assert "catch (e)" in fn


def test_return_to_is_not_trusted_across_entities():
    s = js("app.js")
    fn = s[s.index("function networkBackTarget"):s.index("async function renderNetwork")]
    assert 'return "#/entity/" + uid + "/" + tab' in fn
    assert 'location.href' not in fn and "http" not in fn


def test_trade_activation_loads_market_intel_once():
    s = js("profile.js")
    apply = s[s.index("function applyTab(id, push)"):s.index("window.__applyEntityTab = applyTab")]
    assert "window.__companyAfter" in apply
    app = js("app.js")
    assert "let intelDone = false;" in app
    assert "if (!intelDone) { intelDone = true; renderMarketIntel(uid); }" in app


def test_entity_tab_whitelist_exists():
    s = js("app.js")
    assert 'const ENTITY_TABS = ["overview", "profile", "ownership", "people", "group", "graph", "legal", "ip", "licences", "trade"];' in s
