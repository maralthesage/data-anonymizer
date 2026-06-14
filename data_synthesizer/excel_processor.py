from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import load_workbook
from openpyxl.cell.cell import MergedCell

from .config import Config
from .detectors import infer_semantic_type, safe_header_name
from .pii_synthesizer import PiiSynthesizer, PiiSynthesisState, should_anonymize_pii_type
from .reporting import Report
from .synthesizers import ColumnSynthesisState, NumericSynthesizer
from .utils import matches_pattern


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


def _detect_header_row(sheet) -> tuple[int, list[str]]:
    header_names: list[str] = []
    row_idx = 1
    rows = sheet.iter_rows(min_row=1, max_row=10, values_only=True)
    for row in rows:
        cells = [str(cell).strip() for cell in row if cell is not None and str(cell).strip()]
        if len(cells) >= 2:
            header_names = [safe_header_name(cell) for cell in row]
            return row_idx, header_names
        row_idx += 1
    header_names = [f"column_{idx}" for idx in range(1, sheet.max_column + 1)]
    return 1, header_names


def _collect_column_values(sheet, header_row: int) -> dict[int, list[Any]]:
    values: dict[int, list[Any]] = {}
    for row in sheet.iter_rows(min_row=header_row + 1, max_row=sheet.max_row, values_only=True):
        for col_idx, cell in enumerate(row, start=1):
            if col_idx not in values:
                values[col_idx] = []
            values[col_idx].append(cell)
    return values


def inspect_excel(path: Path, config: Config | None = None) -> dict[str, Any]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    sheets = []
    for name in workbook.sheetnames:
        if not config or config.include_hidden_sheets or workbook[name].sheet_state == "visible":
            sheet = workbook[name]
            header_row, header_names = _detect_header_row(sheet)
            columns = []
            column_values = _collect_column_values(sheet, header_row)
            for idx, header in enumerate(header_names, start=1):
                semantic_type = infer_semantic_type(header, pd.Series(column_values.get(idx, [])))
                columns.append({"name": header or f"column_{idx}", "inferred_type": semantic_type})
            sheets.append({"name": name, "header_row": header_row, "columns": columns})
    return {"path": str(path), "sheets": sheets}


def anonymize_excel(input_path: Path, output_path: Path, config: Config) -> Report:
    wb = load_workbook(input_path, data_only=False)
    wb_values = None
    if config.formula_behavior != "preserve":
        wb_values = load_workbook(input_path, data_only=True)
    report = Report(source=str(input_path), output=str(output_path), file_type="excel")
    synthesizer = NumericSynthesizer(config)
    pii_synthesizer = PiiSynthesizer(config)

    for sheet_name in wb.sheetnames:
        sheet = wb[sheet_name]
        if sheet_name in config.skip_sheets:
            continue
        if sheet.sheet_state != "visible" and not config.include_hidden_sheets:
            continue
        report.sheet_names.append(sheet_name)
        header_row, header_names = _detect_header_row(sheet)
        stats_sheet = wb_values[sheet_name] if wb_values is not None else sheet
        column_values = _collect_column_values(stats_sheet, header_row)
        semantic_types: dict[int, str] = {}
        column_states: dict[int, ColumnSynthesisState] = {}
        pii_states: dict[int, PiiSynthesisState] = {}
        preserved_columns: set[int] = set()
        for idx, header in enumerate(header_names, start=1):
            semantic_type = infer_semantic_type(header, pd.Series(column_values.get(idx, [])), config.type_overrides)
            if header in config.id_columns:
                semantic_type = "id"
            semantic_types[idx] = semantic_type
            if should_preserve_column(header, semantic_type, config):
                preserved_columns.add(idx)
                report.preserved_columns.append(f"{sheet_name}.{header or f'column_{idx}'}")
            column_states[idx] = synthesizer.create_column_state(pd.Series(column_values.get(idx, [])), semantic_type)
            pii_states[idx] = pii_synthesizer.create_state(semantic_type)

        for row in sheet.iter_rows(min_row=header_row + 1, max_row=sheet.max_row):
            for cell in row:
                if isinstance(cell, MergedCell):
                    continue
                col_idx = cell.column
                semantic_type = semantic_types.get(col_idx, "generic_numeric")
                if col_idx in preserved_columns:
                    continue
                if cell.data_type == "f":
                    if config.formula_behavior == "preserve":
                        continue
                    if config.formula_behavior == "remove":
                        cell.value = None
                        continue
                    if wb_values is not None:
                        cell_value = wb_values[sheet_name][cell.coordinate].value
                    else:
                        cell.value = None
                        continue
                    if cell_value is None:
                        cell.value = None
                        continue
                    numeric_state = column_states.get(col_idx, ColumnSynthesisState(semantic_type=semantic_type, stats=None))
                    pii_state = pii_states.get(col_idx, pii_synthesizer.create_state(semantic_type))
                    cell.value = _synthesize_cell_value(
                        cell_value,
                        semantic_type,
                        config,
                        synthesizer,
                        numeric_state,
                        pii_synthesizer,
                        pii_state,
                    )
                    continue
                if cell.value is None:
                    continue
                cell_value = cell.value
                numeric_state = column_states.get(col_idx, ColumnSynthesisState(semantic_type=semantic_type, stats=None))
                pii_state = pii_states.get(col_idx, pii_synthesizer.create_state(semantic_type))
                cell.value = _synthesize_cell_value(
                    cell_value,
                    semantic_type,
                    config,
                    synthesizer,
                    numeric_state,
                    pii_synthesizer,
                    pii_state,
                )
        for idx, header in enumerate(header_names, start=1):
            report.add_column_summary(header or f"column_{idx}", semantic_types.get(idx, "generic_numeric"), len(column_values.get(idx, [])))
    wb.save(output_path)
    report.status = "completed"
    return report


def _synthesize_cell_value(
    value: Any,
    semantic_type: str,
    config: Config,
    numeric_synthesizer: NumericSynthesizer,
    numeric_state: ColumnSynthesisState,
    pii_synthesizer: PiiSynthesizer,
    pii_state: PiiSynthesisState,
) -> Any:
    if should_anonymize_pii_type(semantic_type, config):
        synthesized = pii_synthesizer.synthesize_scalar(value, pii_state)
        if semantic_type == "text" and config.anonymize_embedded_numbers:
            return numeric_synthesizer.synthesize_scalar_with_state(synthesized, numeric_state)
        return synthesized
    return numeric_synthesizer.synthesize_scalar_with_state(value, numeric_state)
