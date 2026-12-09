"""Portal trilingual dictionary: every Chinese source string must carry en + vi."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
I18N = ROOT / "web" / "portal" / "i18n.js"
APP = ROOT / "web" / "portal" / "portal.js"

ENTRY = re.compile(r'"((?:[^"\\]|\\.)+)"\s*:\s*\{\s*en:\s*"', re.S)


def _matches(text: str):
    return list(ENTRY.finditer(text))


def test_every_entry_has_en_and_vi():
    text = I18N.read_text(encoding="utf-8")
    ms = _matches(text)
    assert len(ms) >= 120, f"dictionary too small: {len(ms)}"
    bad = []
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        block = text[m.start():end]
        if "vi:" not in block:
            bad.append(m.group(1))
    assert not bad, f"missing vi: {bad[:8]}"


def test_no_duplicate_source_keys():
    text = I18N.read_text(encoding="utf-8")
    keys = [m.group(1) for m in _matches(text)]
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    assert not dupes, f"duplicate keys: {dupes[:8]}"


def test_every_key_used_in_portal_exists():
    text = I18N.read_text(encoding="utf-8")
    known = {m.group(1) for m in _matches(text)}
    used = set(re.findall(r'T\(\s*"((?:[^"\\]|\\.)+)"', APP.read_text(encoding="utf-8")))
    missing = used - known
    assert not missing, f"portal.js uses unknown keys: {sorted(missing)[:8]}"
