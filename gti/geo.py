"""Entity name normalisation and match scoring.

Design rules (see docs/GTI-AI-v2.0-audit.md):
  * never merge two companies on name similarity alone;
  * every candidate carries a match_type and the evidence that produced it;
  * Vietnamese names are compared with tone marks folded, but the stored value
    always keeps the original spelling.
"""

import difflib
import re
import unicodedata

# legal-form tokens that carry no identity information (vi / en / zh)
# Legal forms only. Geographic words (ha, noi, viet, nam ...) belong to the name
# and must never be stripped, otherwise "May mặc Hà Nội" collapses to "may mac".
LEGAL_TOKENS = {
    "cong", "ty", "tnhh", "mtv", "cp", "co", "phan", "jsc", "ltd", "limited",
    "company", "corporation", "corp", "inc", "llc", "plc", "group", "tap", "doan",
}

_WS = re.compile(r"\s+")
# Keep every script that carries letters (CJK included); only drop punctuation
# and symbols. \w already covers CJK, so one class is enough.
_NON_WORD = re.compile(r"[^\w\s]+", re.UNICODE)


def strip_tones(text):
    """Fold Vietnamese/European diacritics: Công ty TNHH Đại Việt -> cong ty tnhh dai viet."""
    if not text:
        return ""
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return unicodedata.normalize("NFC", text)


def normalize(text):
    """Lower-case, tone-folded, punctuation-free form used for matching."""
    text = strip_tones(text or "").lower()
    text = _NON_WORD.sub(" ", text)
    return _WS.sub(" ", text).strip()


def tokens(text):
    return [t for t in normalize(text).split(" ") if t]


def core(text):
    """Normalised form with legal-form tokens removed (keeps the distinctive part)."""
    kept = [t for t in tokens(text) if t not in LEGAL_TOKENS]
    out = " ".join(kept) if kept else normalize(text)
    for legal in ("股份有限公司", "有限责任公司", "有限公司", "集团"):
        out = out.replace(legal, " ").strip()
    return _WS.sub(" ", out).strip() or normalize(text)


def similarity(query, candidate):
    """0..1 score for a free-text query against one candidate name."""
    q, c = normalize(query), normalize(candidate)
    if not q or not c:
        return 0.0
    if q == c:
        return 1.0
    qc, cc = core(query), core(candidate)
    if qc and qc == cc:
        return 0.97
    qs, cs = qc.split(), cc.split()
    # CJK has no word breaks: compare the compacted strings, not the token lists.
    qa, ca = qc.replace(" ", ""), cc.replace(" ", "")
    if qa and qa != ca and _has_cjk(qa) and qa in ca:
        return round(0.78 + 0.12 * min(1.0, len(qa) / max(1, len(ca))), 4)
    if len(qs) == 1 and qs[0] not in cs:
        # a single short token is too weak for substring tricks ("go" inside "ngoc")
        return difflib.SequenceMatcher(None, qc, cc).ratio() * 0.70
    if _window_in(qs, cs):                          # full token run, not a character blob
        return 0.80 + 0.15 * (len(qs) / len(cs))
    if _window_in(cs, qs):
        ratio = len(cs) / len(qs)
        if ratio < 0.60:                            # too little of the query is explained
            return 0.45
        return 0.55 + 0.25 * ratio
    if set(qs).issubset(set(cs)):
        return 0.78 + 0.15 * (len(set(qs)) / len(set(cs)))
    return difflib.SequenceMatcher(None, qc, cc).ratio() * 0.75


def _has_cjk(text):
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


def _window_in(needle, haystack):
    """True when the token list `needle` appears contiguously in `haystack`."""
    if not needle or len(needle) > len(haystack):
        return False
    for i in range(len(haystack) - len(needle) + 1):
        if haystack[i:i + len(needle)] == needle:
            return True
    return False

MATCH_TIERS = ("verified_exact", "synthetic_exact_match", "high_confidence",
               "possible_match", "unverified")

TIER_RANK = {name: i for i, name in enumerate(MATCH_TIERS)}


def match_type(score, identifier_hit=False, source_trusted=True):
    """Map a numeric score to the identity tiers.

    A name can never prove identity: even an identical normalised name is only
    `high_confidence`. An identifier that matches the number but comes from a
    synthetic or unverified source is `synthetic_exact_match`: the digits match,
    the identity does not. Only a verified identifier from a trusted source is
    `verified_exact`, and the caller must check the source before asking for it.
    """
    if identifier_hit:
        return "verified_exact" if source_trusted else "synthetic_exact_match"
    if score >= 0.97:
        return "high_confidence"
    if score >= 0.62:
        return "possible_match"
    return "unverified"


def identifier_kind(value, patterns):
    """Return the identifier code whose regex matches the value, else None.

    `patterns` maps identifier code -> regex string, optionally wrapped as
    {"pattern": ..., "country": ...}. The country is returned to callers via
    `identifier_match` so a cross-country collision cannot pass as a match.
    """
    value = (value or "").strip().upper().replace(" ", "")
    for code, spec in patterns.items():
        pattern = spec.get("pattern") if isinstance(spec, dict) else spec
        if pattern and re.match(pattern, value):
            return code
    return None


def identifier_match(value, patterns):
    """Every (code, country_code) whose pattern matches, most specific first.

    A bare number can satisfy more than one country's identifier format, so this
    returns a list rather than guessing: callers verify each candidate against
    the identifier table (type + value + issuing country + status) and only a
    verified row can produce `verified_exact`.
    """
    value = (value or "").strip().upper().replace(" ", "")
    hits = []
    for code, spec in patterns.items():
        if isinstance(spec, dict):
            pattern, country = spec.get("pattern"), spec.get("country")
        else:
            pattern, country = spec, None
        if pattern and re.match(pattern, value):
            hits.append((code, country))
    # an anchored, longer pattern is the more specific reading of the value
    hits.sort(key=lambda item: -len(patterns.get(item[0], {}).get("pattern", "")
                                    if isinstance(patterns.get(item[0]), dict) else ""))
    return hits
