# Data Synthesizer

`data-synthesizer` is a Python CLI package for anonymizing and synthesizing numeric values in messy tabular data. It works with CSV and Excel files including multi-sheet workbooks, messy headers, formulas, embedded text numbers, and irregular tables.

## Installation

```bash
python -m pip install -e .
```

## CLI Usage

```bash
python -m data_synthesizer anonymize input.xlsx --output output.xlsx --privacy medium --seed 42
python -m data_synthesizer inspect input.csv
python -m data_synthesizer create-config examples/config.example.yaml
```

## Features

- Supports CSV, XLSX, XLS and multi-sheet Excel
- Preserves sheet names, order, layout, and non-numeric text
- Detects numeric cells and numbers embedded in strings
- Synthesizes realistic numeric replacements by semantic type
- Keeps dates unchanged by default
- Configurable privacy levels: `low`, `medium`, `high`
- Writes a JSON report summarizing anonymization statistics
- Flexible config overrides for preserve/exclude rules, formula behavior, and ID handling

## Privacy Warning

This tool produces synthetic numeric data for prototyping and analysis planning. It is not a replacement for a full data privacy review. The output is intended to reduce disclosure risk, but users should still verify that generated data is appropriate for their security model.

## Limitations

- Date column inference is based on column names and value patterns; some date-like numeric columns may still be anonymized when configured.
- Excel formatting is preserved at the cell level, but advanced workbook metadata is not copied.
- Formula recalculation support is limited to stored cached values in the workbook.
- This tool does not guarantee compliance with any specific privacy standard.

## Configuration

Example config is available in `examples/config.example.yaml`.

### Example config snippet

```yaml
privacy_level: medium
seed: 42
formula_behavior: preserve
include_hidden_sheets: false
preserve_dates: true
anonymize_embedded_numbers: true
preserve_columns:
  - OrderDate
  - InvoiceDate
exclude_patterns:
  - "*_date"
  - "*_timestamp"
preserve_detected_types:
  - date
  - datetime
id_columns:
  - CustomerID
  - OrderID
```
