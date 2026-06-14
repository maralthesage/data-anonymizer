from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from .config import Config
from .detectors import EMAIL_RE, PHONE_RE

PII_SEMANTIC_TYPES = {"name", "email", "phone", "address", "organization", "text"}

STREET_ADDRESS_RE = re.compile(
    r"\b\d{1,6}\s+(?:[A-Z][A-Za-z'.-]*\s+){0,4}"
    r"(?:Street|St\.?|Avenue|Ave\.?|Road|Rd\.?|Boulevard|Blvd\.?|Lane|Ln\.?|Drive|Dr\.?|Court|Ct\.?)\b"
)


@dataclass
class PiiSynthesisState:
    semantic_type: str
    value_map: dict[str, str] = field(default_factory=dict)


def should_anonymize_pii_type(semantic_type: str, config: Config) -> bool:
    if not config.anonymize_pii:
        return False
    pii_types = {item.strip().lower() for item in config.pii_types if item}
    excluded = {item.strip().lower() for item in config.exclude_pii_types if item}
    normalized = semantic_type.strip().lower()
    return normalized in PII_SEMANTIC_TYPES and normalized in pii_types and normalized not in excluded


class PiiSynthesizer:
    """Deterministic local pseudonymizer for direct identifiers and free text."""

    FIRST_NAMES = [
        "Alex",
        "Casey",
        "Jordan",
        "Morgan",
        "Taylor",
        "Riley",
        "Jamie",
        "Avery",
        "Quinn",
        "Sam",
    ]
    LAST_NAMES = [
        "Morgan",
        "Reed",
        "Hayes",
        "Parker",
        "Brooks",
        "Foster",
        "Bennett",
        "Cole",
        "Ward",
        "Ellis",
    ]
    ORGANIZATIONS = [
        "Northstar Analytics",
        "Cedar Systems",
        "Blue Ridge Trading",
        "Harbor Operations",
        "Summit Manufacturing",
        "Clearwater Services",
    ]
    STREET_NAMES = ["Maple", "Cedar", "Oak", "Pine", "Lake", "Hill", "River", "Market", "Union", "Park"]
    STREET_TYPES = ["Street", "Avenue", "Road", "Lane", "Drive"]
    CITIES = ["Riverton", "Fairview", "Ashford", "Brookfield", "Lakeside", "Georgetown"]
    TEXT_WORDS = [
        "synthetic",
        "record",
        "reviewed",
        "status",
        "updated",
        "planning",
        "analysis",
        "sample",
        "workflow",
        "reference",
        "internal",
        "summary",
    ]

    def __init__(self, config: Config) -> None:
        self.config = config
        self.rng = random.Random((config.seed or 0) + 1_000_003)
        self.global_maps: dict[str, dict[str, str]] = {semantic_type: {} for semantic_type in PII_SEMANTIC_TYPES}

    def create_state(self, semantic_type: str) -> PiiSynthesisState:
        normalized = semantic_type.strip().lower()
        return PiiSynthesisState(semantic_type=normalized, value_map=self.global_maps.setdefault(normalized, {}))

    def synthesize_series(self, series: pd.Series, semantic_type: str) -> pd.Series:
        state = self.create_state(semantic_type)
        return series.map(lambda value: self.synthesize_scalar(value, state))

    def synthesize_scalar(self, value: Any, state: PiiSynthesisState) -> Any:
        if value is None or value == "":
            return value
        text = str(value)
        key = text.strip()
        if key == "":
            return value
        if key not in state.value_map:
            state.value_map[key] = self._generate_value(text, state.semantic_type)
        return self._match_basic_case(text, state.value_map[key])

    def anonymize_text(self, text: str) -> str:
        if self.config.pii_text_mode == "synthesize":
            return self._generate_text(text)
        result = text
        if should_anonymize_pii_type("email", self.config):
            result = EMAIL_RE.sub(lambda match: self._map_inline(match.group(1), "email"), result)
        if should_anonymize_pii_type("phone", self.config):
            result = PHONE_RE.sub(lambda match: self._map_inline(match.group(1), "phone"), result)
        if should_anonymize_pii_type("address", self.config):
            result = STREET_ADDRESS_RE.sub(lambda match: self._map_inline(match.group(0), "address"), result)
        return result

    def _map_inline(self, text: str, semantic_type: str) -> str:
        state = self.create_state(semantic_type)
        return self.synthesize_scalar(text, state)

    def _generate_value(self, original: str, semantic_type: str) -> str:
        if semantic_type == "name":
            return self._generate_name(original)
        if semantic_type == "email":
            return self._generate_email(original)
        if semantic_type == "phone":
            return self._generate_phone(original)
        if semantic_type == "address":
            return self._generate_address(original)
        if semantic_type == "organization":
            return self.rng.choice(self.ORGANIZATIONS)
        if semantic_type == "text":
            return self.anonymize_text(original)
        return original

    def _generate_name(self, original: str) -> str:
        parts = [part for part in re.split(r"\s+", original.strip()) if part]
        if len(parts) <= 1:
            return self.rng.choice(self.FIRST_NAMES)
        first = self.rng.choice(self.FIRST_NAMES)
        last = self.rng.choice(self.LAST_NAMES)
        middle_count = max(0, len(parts) - 2)
        middles = [self.rng.choice(self.FIRST_NAMES)[0] + "." for _ in range(middle_count)]
        return " ".join([first, *middles, last])

    def _generate_email(self, original: str) -> str:
        _, _, original_domain = original.strip().partition("@")
        domain = original_domain.lower() if self.config.preserve_email_domain and original_domain else "example.invalid"
        local = f"user{self.rng.randint(100000, 999999)}"
        return f"{local}@{domain}"

    def _generate_phone(self, original: str) -> str:
        digit_count = sum(char.isdigit() for char in original)
        if digit_count == 0:
            return original
        if digit_count == 10:
            replacement_digits = f"555{self.rng.randint(1000000, 9999999)}"
        else:
            first = "1" if original.strip().startswith("+") else str(self.rng.randint(2, 9))
            replacement_digits = first + "".join(str(self.rng.randint(0, 9)) for _ in range(digit_count - 1))
        iterator = iter(replacement_digits)
        return "".join(next(iterator) if char.isdigit() else char for char in original)

    def _generate_address(self, original: str) -> str:
        line_count = max(1, original.count("\n") + 1)
        street = (
            f"{self.rng.randint(100, 9999)} "
            f"{self.rng.choice(self.STREET_NAMES)} {self.rng.choice(self.STREET_TYPES)}"
        )
        city_line = f"{self.rng.choice(self.CITIES)}, {self.rng.randint(10000, 99999)}"
        if line_count == 1:
            return f"{street}, {city_line}"
        return "\n".join([street, city_line, *["Synthetic Address Line" for _ in range(line_count - 2)]])

    def _generate_text(self, original: str) -> str:
        words = [word for word in re.split(r"\s+", original.strip()) if word]
        count = min(max(len(words), 3), 60)
        generated = " ".join(self.rng.choice(self.TEXT_WORDS) for _ in range(count))
        if original.strip().endswith((".", "!", "?")):
            return generated + original.strip()[-1]
        return generated

    def _match_basic_case(self, original: str, synthetic: str) -> str:
        if original.isupper():
            return synthetic.upper()
        if original.islower():
            return synthetic.lower()
        return synthetic
