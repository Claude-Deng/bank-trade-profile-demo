"""GEI 6.3.2 - canonical industry dictionary.

The demo mixes Chinese and Vietnamese raw industry strings.  This module maps
them onto one stable key and gives zh/en/vi labels, so every page can render
the same industry in the active language instead of echoing raw values.
"""
from __future__ import annotations

LABELS = {
    "machinery":          {"zh": "机械", "en": "Machinery", "vi": "Cơ khí"},
    "electronics":        {"zh": "电子", "en": "Electronics", "vi": "Điện tử"},
    "apparel":            {"zh": "服装", "en": "Apparel", "vi": "May mặc"},
    "textiles":           {"zh": "纺织", "en": "Textiles", "vi": "Dệt may"},
    "furniture":          {"zh": "家具", "en": "Furniture", "vi": "Nội thất"},
    "plastics":           {"zh": "塑料", "en": "Plastics", "vi": "Nhựa"},
    "hardware":           {"zh": "五金", "en": "Hardware", "vi": "Kim khí"},
    "steel":              {"zh": "钢铁", "en": "Steel", "vi": "Thép"},
    "rubber":             {"zh": "橡胶", "en": "Rubber", "vi": "Cao su"},
    "coffee":             {"zh": "咖啡", "en": "Coffee", "vi": "Cà phê"},
    "rice":               {"zh": "大米", "en": "Rice", "vi": "Gạo"},
    "cashew":             {"zh": "腰果", "en": "Cashew", "vi": "Hạt điều"},
    "seafood":            {"zh": "水产", "en": "Seafood", "vi": "Thủy sản"},
    "food_processed":     {"zh": "食品加工", "en": "Processed food", "vi": "Thực phẩm chế biến"},
    "agriculture":        {"zh": "农产品", "en": "Agriculture", "vi": "Nông sản"},
    "pharma":             {"zh": "医药", "en": "Pharmaceuticals", "vi": "Dược phẩm"},
    "building_materials": {"zh": "建材", "en": "Building materials", "vi": "Vật liệu xây dựng"},
    "trade":              {"zh": "综合贸易", "en": "General trading", "vi": "Thương mại tổng hợp"},
}

RAW_TO_KEY = {
    "机械": "machinery", "电子": "electronics", "服饰": "apparel", "家具": "furniture",
    "五金": "hardware", "塑料": "plastics", "综合贸易": "trade",
    "Cơ khí": "machinery", "Điện tử": "electronics", "May mặc": "apparel",
    "Dệt may": "textiles", "Nội thất": "furniture", "Gỗ và nội thất": "furniture",
    "Nhựa": "plastics", "Thép": "steel", "Cao su": "rubber", "Cà phê": "coffee",
    "Gạo": "rice", "Hạt điều": "cashew", "Thủy sản": "seafood",
    "Thực phẩm chế biến": "food_processed", "Nông sản": "agriculture",
    "Dược phẩm": "pharma", "Vật liệu xây dựng": "building_materials", "Trade": "trade",
}


import unicodedata

_NORM = {unicodedata.normalize("NFC", raw): key for raw, key in RAW_TO_KEY.items()}


def key(raw: str | None) -> str | None:
    if not raw:
        return None
    return _NORM.get(unicodedata.normalize("NFC", raw))


def labels(raw: str | None) -> dict:
    k = key(raw)
    if k:
        return {"key": k, **LABELS[k]}
    if not raw:
        return {"key": None, "zh": "—", "en": "—", "vi": "—"}
    return {"key": None, "zh": raw, "en": raw, "vi": raw}
