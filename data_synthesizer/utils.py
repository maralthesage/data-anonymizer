from __future__ import annotations

import csv
import fnmatch
from pathlib import Path
from typing import Optional

import pandas as pd

SUPPORTED_EXCEL = {"xlsx", "xls"}
SUPPORTED_CSV = {"csv"}
SUPPORTED_INPUT = SUPPORTED_CSV | SUPPORTED_EXCEL


def detect_delimiter(path: Path) -> str:
    text = path.read_text(errors="ignore")
    sniffer = csv.Sniffer()
    try:
        dialect = sniffer.sniff(text, delimiters=[",", "\t", ";", "|"])
        return dialect.delimiter
    except csv.Error:
        return ","


def format_range_category(value: float) -> str:
    if value == 0:
        return "zero"
    if abs(value) < 1:
        return "small"
    if abs(value) < 1000:
        return "medium"
    return "large"


def path_is_excel(path: Path) -> bool:
    return path.suffix.lower().lstrip(".") in SUPPORTED_EXCEL


def path_is_csv(path: Path) -> bool:
    return path.suffix.lower().lstrip(".") in SUPPORTED_CSV


def matches_pattern(name: str, patterns: list[str]) -> bool:
    for pattern in patterns:
        if fnmatch.fnmatch(name, pattern):
            return True
    return False


def load_dataframe(path: Path, delimiter: Optional[str] = None) -> pd.DataFrame:
    if delimiter is None:
        delimiter = detect_delimiter(path)
    return pd.read_csv(path, delimiter=delimiter, dtype=str, keep_default_na=False, na_values=[""])
