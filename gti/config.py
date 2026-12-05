import json
import os
from functools import lru_cache

COUNTRY_DIR = os.path.join(os.path.dirname(__file__), "countries")

REQUIRED_KEYS = (
    "country_code",
    "country_name",
    "native_country_name",
    "default_language",
    "supported_languages",
    "default_currency",
    "timezone",
    "date_format",
    "number_format",
    "company_identifier_types",
    "data_coverage",
    "enabled",
)


class CountryConfigError(ValueError):
    pass


def _load_one(path):
    with open(path, encoding="utf-8") as fh:
        cfg = json.load(fh)
    missing = [k for k in REQUIRED_KEYS if k not in cfg]
    if missing:
        raise CountryConfigError("%s missing keys: %s" % (os.path.basename(path), ", ".join(missing)))
    code = cfg["country_code"]
    if len(code) != 2 or not code.isalpha() or code != code.upper():
        raise CountryConfigError("%s: country_code must be ISO 3166-1 alpha-2" % os.path.basename(path))
    if cfg["default_language"] not in cfg["supported_languages"]:
        raise CountryConfigError("%s: default_language not in supported_languages" % code)
    if cfg["default_currency"] not in cfg.get("supported_currencies", [cfg["default_currency"]]):
        raise CountryConfigError("%s: default_currency not in supported_currencies" % code)
    for ident in cfg["company_identifier_types"]:
        for key in ("code", "label_en", "pattern"):
            if key not in ident:
                raise CountryConfigError("%s: identifier type missing %s" % (code, key))
    return cfg


@lru_cache(maxsize=1)
def all_countries():
    out = {}
    for name in sorted(os.listdir(COUNTRY_DIR)):
        if not name.endswith(".json"):
            continue
        cfg = _load_one(os.path.join(COUNTRY_DIR, name))
        out[cfg["country_code"]] = cfg
    return out


@lru_cache(maxsize=1)
def enabled_countries():
    return {k: v for k, v in all_countries().items() if v["enabled"]}


def get_country(code, require_enabled=True):
    code = (code or "").upper()
    cfg = all_countries().get(code)
    if cfg is None:
        raise CountryConfigError("unknown country: %s" % code)
    if require_enabled and not cfg["enabled"]:
        raise CountryConfigError("country not enabled: %s" % code)
    return cfg


def default_country():
    enabled = enabled_countries()
    for cfg in enabled.values():
        if cfg.get("is_default"):
            return cfg
    if "VN" in enabled:
        return enabled["VN"]
    if not enabled:
        raise CountryConfigError("no country is enabled")
    return next(iter(enabled.values()))


def identifier_types(code):
    return {i["code"]: i for i in get_country(code)["company_identifier_types"]}


def coverage_summary():
    rows = []
    for code, cfg in sorted(all_countries().items()):
        cov = cfg["data_coverage"]
        rows.append({
            "country_code": code,
            "country_name": cfg["country_name"],
            "enabled": cfg["enabled"],
            "company_registry": cov.get("company_registry", "none"),
            "customs_records": cov.get("customs_records", "none"),
            "bill_of_lading": cov.get("bill_of_lading", "none"),
            "from": cov.get("coverage_from"),
            "to": cov.get("coverage_to"),
            "note": cov.get("note"),
        })
    return rows
