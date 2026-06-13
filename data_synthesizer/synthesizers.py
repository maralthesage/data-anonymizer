from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

import numpy as np
import pandas as pd

from .config import Config
from .detectors import NUMBER_RE


@dataclass
class ColumnStats:
    count: int
    mean: float
    median: float
    std: float
    min: float
    max: float
    max_abs: float
    sign: int
    precision: int


@dataclass
class ColumnSynthesisState:
    semantic_type: str
    stats: ColumnStats | None
    value_map: dict[str, float] = field(default_factory=dict)


class NumericSynthesizer:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.rng = random.Random(config.seed)
        self.id_map: dict[Any, str] = {}

    def _safe_float(self, value: Any) -> float | None:
        if value is None:
            return None
        if isinstance(value, bool):
            return None
        if isinstance(value, (int, float, np.integer, np.floating)):
            number = float(value)
            if math.isnan(number) or math.isinf(number):
                return None
            return number
        text = str(value).strip()
        if text == "":
            return None
        try:
            number = float(text.replace(",", ""))
            if math.isnan(number) or math.isinf(number):
                return None
            return number
        except ValueError:
            return None

    def _get_precision(self, value: Any) -> int:
        text = str(value).strip()
        if text.startswith(("+", "-")):
            text = text[1:]
        text = text.replace(",", "")
        if "." in text:
            parts = text.split(".")
            return len(parts[-1])
        return 0

    def _numeric_key(self, value: Any, numeric: float) -> str:
        text = str(value).strip().replace(",", "")
        try:
            decimal_value = Decimal(text)
        except InvalidOperation:
            decimal_value = Decimal(str(numeric))
        if decimal_value == 0:
            return "0"
        return format(decimal_value.normalize(), "f")

    def _stats_from_numbers(self, numbers: list[float], precisions: list[int]) -> ColumnStats | None:
        if not numbers:
            return None
        values = pd.Series(numbers, dtype=float)
        mean = float(values.mean())
        median = float(values.median())
        std = float(values.std(ddof=0))
        min_value = float(values.min())
        max_value = float(values.max())
        max_abs = max(abs(min_value), abs(max_value), 1.0)
        sign = 0
        if min_value >= 0:
            sign = 1
        elif max_value <= 0:
            sign = -1
        precision = max(precisions) if precisions else 0
        return ColumnStats(
            count=len(values),
            mean=mean,
            median=median,
            std=std,
            min=min_value,
            max=max_value,
            max_abs=max_abs,
            sign=sign,
            precision=precision,
        )

    def _compute_stats(self, series: pd.Series) -> ColumnStats | None:
        numbers: list[float] = []
        precisions: list[int] = []
        for value in series:
            numeric = self._safe_float(value)
            if numeric is None:
                continue
            numbers.append(numeric)
            precisions.append(self._get_precision(value))
        return self._stats_from_numbers(numbers, precisions)

    def _clip_range(self, value: float, stats: ColumnStats, semantic_type: str) -> float:
        if semantic_type == "percentage":
            return max(0.0, min(100.0, value))
        if semantic_type in {"amount", "quantity", "generic_numeric"}:
            low = stats.min * 0.5 if stats.min >= 0 else stats.min * 1.5
            high = stats.max * 1.5 if stats.max >= 0 else stats.max * 0.5
            if low == high:
                low -= 1
                high += 1
            return max(min(value, high), low)
        return value

    def _round_value(self, value: float, original: Any, semantic_type: str) -> Any:
        precision = self._get_precision(original)
        if semantic_type == "year":
            return int(round(value))
        if isinstance(original, (int, np.integer)) and not isinstance(original, bool):
            return int(round(value))
        if isinstance(original, (float, np.floating)):
            rounded = float(round(value, precision))
            if precision > 0 and rounded.is_integer():
                step = 10 ** -precision
                if semantic_type == "percentage" and rounded >= 100:
                    rounded = float(round(rounded - step, precision))
                else:
                    direction = -1.0 if rounded < 0 or value < 0 else 1.0
                    rounded = float(round(rounded + (step * direction), precision))
            return rounded
        if precision > 0:
            return round(value, precision)
        return int(round(value))

    def _format_numeric_string(self, original: str, synthetic: float) -> str:
        prefix_length = len(original) - len(original.lstrip())
        suffix_length = len(original) - len(original.rstrip())
        prefix = original[:prefix_length]
        suffix = original[len(original) - suffix_length:] if suffix_length else ""
        core = original.strip()
        precision = self._get_precision(core)
        has_grouping = "," in core.split(".")[0]
        explicit_plus = core.startswith("+")
        unsigned_core = core.lstrip("+-")
        is_negative = synthetic < 0
        absolute_value = abs(synthetic)

        if precision > 0:
            rounded_abs = round(absolute_value, precision)
            number = f"{rounded_abs:,.{precision}f}" if has_grouping else f"{rounded_abs:.{precision}f}"
        else:
            rounded_abs = int(round(absolute_value))
            number = f"{rounded_abs:,}" if has_grouping else str(rounded_abs)
            if not has_grouping and unsigned_core.startswith("0") and len(unsigned_core) > len(number):
                number = number.zfill(len(unsigned_core))

        if is_negative and rounded_abs != 0:
            number = f"-{number}"
        elif explicit_plus:
            number = f"+{number}"
        return f"{prefix}{number}{suffix}"

    def _format_embedded(self, original: str, synthetic: float) -> str:
        return self._format_numeric_string(original, synthetic)

    def _uniform(self, low: float, high: float) -> float:
        return self.rng.random() * (high - low) + low

    def _gaussian(self, mean: float, std: float) -> float:
        return self.rng.gauss(mean, max(std, abs(mean) * 0.2, 1.0))

    def _generate_value(self, original: float, stats: ColumnStats, semantic_type: str) -> float:
        original_abs = abs(original)
        sign = math.copysign(1.0, original) if original != 0 else 1.0
        if semantic_type == "percentage":
            low = max(0.0, stats.min)
            high = min(100.0, stats.max if stats.max > 0 else 100.0)
            if self.config.privacy_level == "low":
                result = self._gaussian(original, stats.std * 0.2)
            elif self.config.privacy_level == "medium":
                result = self._uniform(low, high)
            else:
                result = self._uniform(max(0.0, low * 0.8), min(100.0, high * 1.1))
            return self._clip_range(result, stats, semantic_type)

        if semantic_type == "year":
            shift = int(self.rng.uniform(-5, 5)) if self.config.privacy_level != "low" else int(self.rng.uniform(-3, 3))
            return original + shift

        if semantic_type == "id":
            return original_abs if original_abs else 1.0

        if semantic_type == "quantity":
            if self.config.privacy_level == "low":
                value = original + self.rng.randint(-max(1, int(original_abs * 0.2)), max(1, int(original_abs * 0.2)))
            elif self.config.privacy_level == "medium":
                value = self._gaussian(stats.mean, max(stats.std, 1.0))
            else:
                value = self._uniform(max(0.0, stats.min * 0.5), stats.max * 1.5)
            return max(0.0, value)

        if semantic_type == "amount":
            if self.config.privacy_level == "low":
                value = original * (1 + self.rng.uniform(-0.25, 0.25))
            elif self.config.privacy_level == "medium":
                value = self._gaussian(abs(stats.mean) or stats.max_abs / 2, max(stats.std, abs(stats.mean) * 0.3))
            else:
                value = self._uniform(max(0.01, stats.min * 0.5), stats.max * 1.5 if stats.max > 0 else stats.max * 0.5)
            value *= sign if stats.sign == 0 else math.copysign(1.0, original)
            return self._clip_range(value, stats, semantic_type)

        result = self._uniform(stats.min * 0.8, stats.max * 1.2)
        if stats.sign == -1:
            result = -abs(result)
        if stats.sign == 1:
            result = abs(result)
        return result

    def synthesize_scalar(self, original: Any, stats: ColumnStats | None, semantic_type: str) -> Any:
        return self.synthesize_scalar_with_state(original, ColumnSynthesisState(semantic_type=semantic_type, stats=stats))

    def synthesize_scalar_with_state(self, original: Any, state: ColumnSynthesisState) -> Any:
        if original is None or original == "":
            return original
        semantic_type = state.semantic_type
        if semantic_type == "id":
            return self._synthesize_id(original)
        numeric = self._safe_float(original)
        if numeric is None:
            if isinstance(original, str) and self.config.anonymize_embedded_numbers:
                return self.synthesize_embedded_text(original, semantic_type, state)
            return original
        if state.stats is None:
            return original
        key = self._numeric_key(original, numeric)
        if key not in state.value_map:
            state.value_map[key] = self._generate_value(numeric, state.stats, semantic_type)
        synthetic = state.value_map[key]
        if isinstance(original, str):
            return self._format_numeric_string(original, synthetic)
        return self._round_value(synthetic, original, semantic_type)

    def synthesize_embedded_text(
        self,
        text: str,
        semantic_type: str,
        state: ColumnSynthesisState | None = None,
    ) -> str:
        if not isinstance(text, str):
            return text

        def replace(match: re.Match[str]) -> str:
            original_number = match.group(1)
            numeric = self._safe_float(original_number)
            if numeric is None:
                return original_number
            stats = state.stats if state and state.stats is not None else ColumnStats(
                count=1,
                mean=numeric,
                median=numeric,
                std=max(abs(numeric) * 0.2, 1.0),
                min=numeric,
                max=numeric,
                max_abs=max(abs(numeric), 1.0),
                sign=1 if numeric >= 0 else -1,
                precision=self._get_precision(original_number),
            )
            key = self._numeric_key(original_number, numeric)
            if state is not None:
                if key not in state.value_map:
                    state.value_map[key] = self._generate_value(numeric, stats, semantic_type)
                synthetic_value = state.value_map[key]
            else:
                synthetic_value = self._generate_value(numeric, stats, semantic_type)
            return self._format_embedded(original_number, synthetic_value)

        return NUMBER_RE.sub(replace, text)

    def _synthesize_id(self, original: Any) -> str:
        if original in self.id_map:
            return self.id_map[original]
        text = str(original)
        digits = re.sub(r"\D", "", text)
        length = max(len(digits), 4)
        candidate = ""
        while True:
            candidate = "".join(str(self.rng.randint(0, 9)) for _ in range(length))
            if candidate not in self.id_map.values():
                break
        if text.startswith("0") and len(digits) == length:
            candidate = candidate.zfill(length)
        self.id_map[original] = candidate
        return candidate

    def synthesize_series(self, series: pd.Series, semantic_type: str) -> pd.Series:
        state = self.create_column_state(series, semantic_type)
        return series.map(lambda value: self.synthesize_scalar_with_state(value, state))

    def create_column_state(self, series: pd.Series, semantic_type: str) -> ColumnSynthesisState:
        return ColumnSynthesisState(semantic_type=semantic_type, stats=self._compute_stats(series))
