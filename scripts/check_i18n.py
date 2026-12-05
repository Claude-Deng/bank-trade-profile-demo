"""Validate that every UI key exists in en / vi / zh dictionaries."""
import io
import re
import sys

PATH = "web/v2/i18n.js"
src = io.open(PATH, encoding="utf-8").read()


def block(name):
    m = re.search(r"\b%s\s*:\s*\{" % name, src)
    if not m:
        raise SystemExit("missing language block: " + name)
    i = src.index("{", m.end() - 1)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
    raise SystemExit("unbalanced block: " + name)


def keys(text):
    return set(re.findall(r'"([A-Za-z0-9_.]+)"\s*:', text))


langs = {n: keys(block(n)) for n in ("en", "vi", "zh")}
base = langs["en"]
bad = False
for name, ks in langs.items():
    missing = sorted(base - ks)
    extra = sorted(ks - base)
    print("%s: %d keys, missing=%d extra=%d" % (name, len(ks), len(missing), len(extra)))
    if missing:
        print("  missing:", ", ".join(missing[:20]))
        bad = True
    if extra:
        print("  extra:", ", ".join(extra[:20]))

sys.exit(1 if bad else 0)