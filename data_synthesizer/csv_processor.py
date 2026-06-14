from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from .config import Config
from .detectors import infer_semantic_type
from .pii_synthesizer import PiiSynthesizer, should_anonymize_pii_type
from .reporting import Report
from .synthesizers import NumericSynthesizer
from .utils import detect_delimiter, matches_pattern


def should_preserve_column(column_name: str, semantic_type: str, config: Config) -> bool:
    preserved_names = {name.strip() for name in config.merged_preserve_columns() if name}
    preserved_types = {tp.strip() for tp in config.merged_preserve_types() if tp}
    if column_name in preserved_names:
        return True
    if any(matches_pattern(column_name, [pattern]) for pattern in config.exclude_patterns):
        return True
    if semantic_type in preserved_types:
        return True
    if semantic_type == "date" and config.preserve_dates:
        return True
    if semantic_type == "id" and config.preserve_numeric_ids:
        return True
    return False


def anonymize_csv(input_path: Path, output_path: Path, config: Config) -> Report:
    delimiter = detect_delimiter(input_path)
    df = pd.read_csv(input_path, delimiter=delimiter, dtype=str, keep_default_na=False, na_values=[""])
    synthesizer = NumericSynthesizer(config)
    pii_synthesizer = PiiSynthesizer(config)
    report = Report(source=str(input_path), output=str(output_path), file_type="csv")
    report.sheet_names = ["csv"]

    for column in df.columns:
        semantic_type = infer_semantic_type(column, df[column], config.type_overrides)
        if column in config.id_columns:
            semantic_type = "id"
        if should_preserve_column(column, semantic_type, config):
            report.preserved_columns.append(column)
            continue
        before_count = df[column].notna().sum()
        if should_anonymize_pii_type(semantic_type, config):
            df[column] = pii_synthesizer.synthesize_series(df[column], semantic_type)
            if semantic_type == "text" and config.anonymize_embedded_numbers:
                df[column] = synthesizer.synthesize_series(df[column], "generic_numeric")
        else:
            df[column] = synthesizer.synthesize_series(df[column], semantic_type)
        report.add_column_summary(column, semantic_type, before_count)

    df.to_csv(output_path, index=False, sep=delimiter)
    report.status = "completed"
    return report


def inspect_csv(input_path: Path) -> dict[str, Any]:
    delimiter = detect_delimiter(input_path)
    df = pd.read_csv(input_path, delimiter=delimiter, dtype=str, keep_default_na=False, na_values=[""])
    columns = []
    for column in df.columns:
        semantic_type = infer_semantic_type(column, df[column])
        values = df[column].dropna().astype(str)
        categories = {
            "count": int(values.size),
            "has_numbers": any(v.strip().isdigit() for v in values),
            "inferred_type": semantic_type,
        }
        columns.append({"name": column, **categories})
    return {"path": str(input_path), "delimiter": delimiter, "columns": columns}
