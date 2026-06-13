from __future__ import annotations

import re
from datetime import datetime
from typing import Any

import pandas as pd

NUMBER_RE = re.compile(
    r"(?<!\w)([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?!\w)"
)
PERCENT_RE = re.compile(r"(?<!\w)([+-]?[\d,.]+)%")
YEAR_RE = re.compile(r"^(19|20)\d{2}$")
CURRENCY_KEYWORDS = ["amount", "price", "cost", "revenue", "sales", "profit", "budget", "expense"]
QUANTITY_KEYWORDS = ["qty", "quantity", "count", "units", "volume"]
PERCENT_KEYWORDS = ["percent", "pct", "rate", "margin"]
ID_KEYWORDS = ["id", "code", "account", "order", "invoice", "sku", "customer", "member"]
DATE_KEYWORDS = ["date", "day", "month", "year", "timestamp"]


def normalize_name(name: str | None) -> str:
    if not name:
        return ""
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower())


def is_number_like(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return True
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            return False
        if YEAR_RE.match(text) and len(text) == 4:
            return False
        try:
            _ = float(text.replace(",", ""))
            return True
        except ValueError:
            return False
    return False


def extract_numbers_in_text(text: str) -> list[str]:
    return [match.group(1) for match in NUMBER_RE.finditer(text)]


def infer_semantic_type(column_name: str, values: pd.Series | None = None, config_overrides: dict[str, str] | None = None) -> str:
    name = normalize_name(column_name)
    if config_overrides and column_name in config_overrides:
        return config_overrides[column_name]
    if any(keyword in name for keyword in DATE_KEYWORDS):
        return "date"
    if any(keyword in name for keyword in PERCENT_KEYWORDS):
        return "percentage"
    if any(keyword in name for keyword in CURRENCY_KEYWORDS):
        return "amount"
    if any(keyword in name for keyword in QUANTITY_KEYWORDS):
        return "quantity"
    if any(keyword == name or name.endswith(f"_{keyword}") for keyword in ID_KEYWORDS):
        return "id"
    if values is not None:
        sample = values.dropna().astype(str)
        if not sample.empty:
            if sample.map(lambda x: bool(PERCENT_RE.search(x))).all():
                return "percentage"
            if sample.map(lambda x: bool(YEAR_RE.match(x))).all():
                return "year"
    return "generic_numeric"


def safe_header_name(candidate: Any) -> str:
    if candidate is None:
        return ""
    return str(candidate).strip()
