from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class Config:
    privacy_level: str = "medium"
    seed: int = 0
    formula_behavior: str = "preserve"
    include_hidden_sheets: bool = False
    preserve_dates: bool = True
    anonymize_embedded_numbers: bool = True
    anonymize_pii: bool = False
    pii_types: list[str] = field(default_factory=lambda: ["name", "email", "phone", "address", "organization", "text"])
    exclude_pii_types: list[str] = field(default_factory=list)
    pii_text_mode: str = "redact"
    preserve_email_domain: bool = False
    recalculate_totals: bool = False
    preserve_columns: list[str] = field(default_factory=list)
    exclude_patterns: list[str] = field(default_factory=list)
    preserve_detected_types: list[str] = field(default_factory=list)
    id_columns: list[str] = field(default_factory=list)
    type_overrides: dict[str, str] = field(default_factory=dict)
    skip_sheets: list[str] = field(default_factory=list)
    skip_ranges: list[str] = field(default_factory=list)
    preserve_numeric_ids: bool = False
    preserve_columns_cli: list[str] = field(default_factory=list)
    preserve_types_cli: list[str] = field(default_factory=list)

    def merged_preserve_columns(self) -> list[str]:
        return list({*self.preserve_columns, *self.preserve_columns_cli})

    def merged_preserve_types(self) -> list[str]:
        return list({*self.preserve_detected_types, *self.preserve_types_cli})


DEFAULT_CONFIG = Config()


def load_config(path: Path) -> Config:
    if not path.exists():
        raise FileNotFoundError(f"Config path not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    return config_from_dict(data)


def config_from_dict(data: dict[str, Any]) -> Config:
    kwargs: dict[str, Any] = {}
    for field_name in Config.__dataclass_fields__:
        if field_name in data:
            kwargs[field_name] = data[field_name]
    return Config(**kwargs)


def create_default_config(path: Path) -> None:
    data = {
        "privacy_level": DEFAULT_CONFIG.privacy_level,
        "seed": DEFAULT_CONFIG.seed,
        "formula_behavior": DEFAULT_CONFIG.formula_behavior,
        "include_hidden_sheets": DEFAULT_CONFIG.include_hidden_sheets,
        "preserve_dates": DEFAULT_CONFIG.preserve_dates,
        "anonymize_embedded_numbers": DEFAULT_CONFIG.anonymize_embedded_numbers,
        "anonymize_pii": DEFAULT_CONFIG.anonymize_pii,
        "pii_types": DEFAULT_CONFIG.pii_types,
        "exclude_pii_types": DEFAULT_CONFIG.exclude_pii_types,
        "pii_text_mode": DEFAULT_CONFIG.pii_text_mode,
        "preserve_email_domain": DEFAULT_CONFIG.preserve_email_domain,
        "recalculate_totals": DEFAULT_CONFIG.recalculate_totals,
        "preserve_columns": DEFAULT_CONFIG.preserve_columns,
        "exclude_patterns": DEFAULT_CONFIG.exclude_patterns,
        "preserve_detected_types": DEFAULT_CONFIG.preserve_detected_types,
        "id_columns": DEFAULT_CONFIG.id_columns,
        "type_overrides": DEFAULT_CONFIG.type_overrides,
        "skip_sheets": DEFAULT_CONFIG.skip_sheets,
        "skip_ranges": DEFAULT_CONFIG.skip_ranges,
        "preserve_numeric_ids": DEFAULT_CONFIG.preserve_numeric_ids,
    }
    with path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(data, handle)
