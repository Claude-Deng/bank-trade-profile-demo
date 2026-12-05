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
_NON_WORD = re.compile(r"[^0-9a-z\u00c0-\u024f\u1ea0-\u1ef9 ]+")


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
    return " ".join(kept) if kept else normalize(text)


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


def _window_in(needle, haystack):
    """True when the token list `needle` appears contiguously in `haystack`."""
    if not needle or len(needle) > len(haystack):
        return False
    for i in range(len(haystack) - len(needle) + 1):
        if haystack[i:i + len(needle)] == needle:
            return True
    return False

def match_type(score, identifier_hit=False):
    if identifier_hit:
        return "exact"
    if score >= 0.97:
        return "exact"
    if score >= 0.88:
        return "high"
    if score >= 0.62:
        return "possible"
    return "unverified"


def identifier_kind(value, patterns):
    """Return the identifier code whose regex matches the value, else None."""
    value = (value or "").strip().upper().replace(" ", "")
    for code, pattern in patterns.items():
        if pattern and re.match(pattern, value):
            return code
    return None
