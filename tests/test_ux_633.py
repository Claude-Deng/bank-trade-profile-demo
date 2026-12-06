"""GEI 6.3.3 — UX continuity guard rails.

Structural assertions that pin the 6.3.3 fixes: one stable company shell,
tab switching without refetching, a from-aware network back path, per-hash
scroll memory, a list that keeps its table while loading, and in-place nav
updates. Real interaction behaviour is verified in a browser; these checks
prevent the regressions from silently coming back.
"""
import io
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]


def js(name):
    return io.open(ROOT / "web" / "v2" / name, encoding="utf-8").read()


def test_company_shell_paints_before_the_first_request():
    s = js("app.js")
    assert "function companySkeleton()" in s
    render = s.index("async function renderCompany")
    skeleton = s.index("view.innerHTML = companySkeleton();", render)
    first_fetch = s.index('const eP = get("/entities/', render)
    assert skeleton < first_fetch, "skeleton must paint before data is requested"


def test_profile_builds_tabs_before_awaiting_data():
    s = js("profile.js")
    mount = s.index("async function mount(view, ctx)")
    append = s.index("body.appendChild(tabs)", mount)
    fetch_block = s.index("const [reg, shs, off, grp", mount)
    assert append < fetch_block, "tabs must exist before the data fan-out"


def test_tab_switch_does_not_refetch():
    s = js("profile.js")
    mount = s.index("async function mount(view, ctx)")
    apply = s.index("function applyTab(id, push)", mount)
    end = s.index("window.__applyEntityTab = applyTab", apply)
    block = s[apply:end]
    assert "fetch(" not in block and "get(" not in block


def test_tabs_use_push_state_and_expose_api():
    s = js("profile.js")
    assert "history.pushState({ tab: id, entity: uid }" in s
    assert "window.__applyEntityTab = applyTab" in s


def test_route_reuses_the_open_entity_for_tab_changes():
    s = js("app.js")
    assert 'window.__applyEntityTab && state.uid === uid && document.getElementById("ent-tabs")' in s


def test_scroll_memory_is_keyed_per_hash():
    s = js("app.js")
    assert 'history.scrollRestoration = "manual"' in s
    assert "function scrollMap()" in s
    assert "m[LAST_HASH] = window.scrollY" in s
    assert "scrollMap()[location.hash]" in s


def test_network_back_path_is_from_aware():
    app = js("app.js")
    assert 'qs.get("returnTo")' in app
    assert 'from === "trade" ? "#/entity/" + uid + "/trade"' in app
    assert "function networkBackTarget(uid, from, returnTo)" in app
    prof = js("profile.js")
    assert "?from=graph" in prof


def test_companies_list_keeps_its_table_while_loading():
    s = js("app.js")
    assert "let cseq = 0;" in s
    assert 'host.classList.add("is-loading")' in s
    assert "if (my !== cseq) return;" in s
    assert 'const first = !host.querySelector("table")' in s


def test_nav_updates_in_place_when_signature_matches():
    s = js("app.js")
    assert "host.dataset.sig === sig" in s
    assert "host.dataset.sig = sig" in s


def test_etabs_do_not_wrap():
    css = io.open(ROOT / "web" / "v2" / "app.css", encoding="utf-8").read().replace(" ", "")
    assert ".etabs{display:flex;flex-wrap:nowrap" in css
    prof = js("profile.js").replace(" ", "")
    assert ".etabs{display:flex" in prof and "flex-wrap:nowrap" in prof


def test_skeleton_styles_exist_and_respect_reduced_motion():
    css = io.open(ROOT / "web" / "v2" / "app.css", encoding="utf-8").read()
    assert ".skel{" in css
    assert "@keyframes skel" in css
    assert "prefers-reduced-motion" in css


def test_network_picker_copy_in_three_languages():
    s = js("i18n.js")
    assert s.count('"net.pick.sub"') >= 3


def test_asset_version_is_pinned_in_index():
    html = js("index.html")
    versions = re.findall(r"\?v=(\d+)", html)
    assert versions, "index.html must pin asset versions"
    assert len(set(versions)) == 1, "mixed asset versions: %s" % sorted(set(versions))
