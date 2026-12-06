# -*- coding: utf-8 -*-
"""GEI 6.1 — external brand naming tests (visible surfaces only)."""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

VIEW = os.path.join(ROOT, "web", "v2")


def read(name):
    return io.open(os.path.join(VIEW, name), encoding="utf-8").read()


def test_browser_title_and_shell_branding():
    html = read("index.html")
    assert "<title>GEI — Global Enterprise Intelligence</title>" in html
    assert '<div class="mark">GEI</div>' in html
    assert re.search(r'<div>GEI 6\.\d+</div>', html), "version line"
    assert ">GTI<" not in html
    assert "GTI 6.1" not in html


def test_i18n_brand_and_positioning_in_three_languages():
    src = read("i18n.js")
    assert src.count('"app.title"') >= 3
    assert '"app.title": "GEI — Global Enterprise Intelligence"' in src
    assert '"app.title": "GEI — 全球企业情报"' in src
    assert "GEI — Tình báo doanh nghiệp toàn cầu" in src
    for phrase in ["A Global Enterprise Intelligence Platform",
                   "Nền tảng tình báo doanh nghiệp toàn cầu",
                   "全球企业情报平台"]:
        assert phrase in src, phrase
    assert len(re.findall(r"GEI 6\.\d+ ·", src)) >= 3, "footer version per language"
    assert "GTI 6.1 ·" not in src


def test_no_current_page_uses_legacy_brand():
    for name in ["index.html", "app.js", "profile.js", "i18n.js", "viewer.js", "graph.js"]:
        src = read(name)
        assert "Global Trade Intelligence" not in src, name
        assert "Tình báo thương mại" not in src, name


def test_internal_identifiers_preserved():
    app = read("app.js")
    for key in ["gti.lang", "gti.uid", "gti.navopen"]:
        assert key in app, key
    assert "gei.lang" not in app
    prof = read("profile.js")
    assert "window.GTIProfile" in prof
    viewer = read("viewer.js")
    assert "window.GTIViewer" in viewer


def test_api_still_serves_meta():
    from fastapi.testclient import TestClient
    import app as app_mod
    c = TestClient(app_mod.app)
    r = c.get("/v1/meta")
    assert r.status_code == 200
    assert r.json()["entities"]["total"] > 1000
    assert app_mod.app.title.startswith("GEI")


def test_meta_and_social_tags_use_gei():
    html = read("index.html")
    assert 'name="description" content="GEI — Global Enterprise Intelligence Platform.' in html
    assert "GTI" not in html.split("<body")[0]
    for tag in ['property="og:title" content="GEI', 'name="twitter:title" content="GEI',
                'property="og:site_name" content="GEI"']:
        assert tag in html, tag


def test_current_file_headers_are_gei():
    assert read("app.js").startswith("/* GEI 6.1")
    assert read("i18n.js").startswith("/* GEI 6.1")


def test_readme_leads_with_gei_and_keeps_history_separate():
    doc = io.open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    first = doc.split("\n", 1)[0]
    assert first.startswith("# GEI — Global Enterprise Intelligence"), first
    i_hist = doc.index("# 历史版本（GTI，仅存档）")
    assert doc.index("## 产品能力与实现状态") < i_hist
    assert doc.index("## 快速开始") < i_hist
    assert doc.index("## GTI Demo 1.3") > i_hist
