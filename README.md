# Data Synthesizer

`data-synthesizer` is a Python CLI package for anonymizing and synthesizing values in messy tabular data. It works with CSV and Excel files including multi-sheet workbooks, messy headers, formulas, embedded text numbers, optional direct identifier anonymization, and irregular tables.

## Installation

```bash
python -m pip install -e .
```

## CLI Usage

```bash
python -m data_synthesizer anonymize input.xlsx --output output.xlsx --privacy medium --seed 42
python -m data_synthesizer anonymize input.xlsx --output output.xlsx --anonymize-pii --pii-type name --pii-type email
python -m data_synthesizer inspect input.csv
python -m data_synthesizer create-config examples/config.example.yaml
```

## Features

- Supports CSV, XLSX, XLS and multi-sheet Excel
- Preserves sheet names, order, layout, and non-numeric text
- Detects numeric cells and numbers embedded in strings
- Synthesizes realistic numeric replacements by semantic type
- Optionally pseudonymizes direct identifiers such as names, emails, phone numbers, addresses, organizations, and free-text PII patterns
- Keeps dates unchanged by default
- Configurable privacy levels: `low`, `medium`, `high`
- Writes a JSON report summarizing anonymization statistics
- Flexible config overrides for preserve/exclude rules, formula behavior, and ID handling

## Privacy Warning

This tool produces synthetic and pseudonymized data for prototyping and analysis planning. It is not a replacement for a full data privacy review, DPIA, legal basis assessment, or controller/processor governance. The output is intended to reduce disclosure risk, but users must still verify that generated data is appropriate for their security model and regulatory obligations.

The implementation is designed around practical privacy controls: local-only processing, data minimization by preserving configured columns unchanged, pseudonymization of direct identifiers when enabled, no reverse mapping written to disk, and reports that avoid original sensitive values. These controls can support GDPR-oriented workflows, but they do not by themselves make a dataset GDPR-compliant or anonymous under GDPR.

## Limitations

- Date column inference is based on column names and value patterns; some date-like numeric columns may still be anonymized when configured.
- Excel formatting is preserved at the cell level, but advanced workbook metadata is not copied.
- Formula recalculation support is limited to stored cached values in the workbook.
- Name and free-text PII detection uses conservative local rules. For high-risk datasets, run a dedicated PII review and add explicit `type_overrides`, `preserve_columns`, or `pii_types`.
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
anonymize_pii: false
pii_types:
  - name
  - email
  - phone
  - address
  - organization
  - text
exclude_pii_types: []
pii_text_mode: redact
preserve_email_domain: false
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
type_overrides:
  ContactName: name
  ContactEmail: email
  ShippingAddress: address
```

### Optional PII anonymization

PII anonymization is disabled by default to avoid unexpectedly changing non-numeric business text. Enable it explicitly:

```bash
python -m data_synthesizer anonymize input.xlsx --output safe.xlsx --anonymize-pii
```

Limit it to selected types:

```bash
python -m data_synthesizer anonymize input.csv --anonymize-pii --pii-type name --pii-type email
```

Exclude a type even when PII anonymization is enabled:

```bash
python -m data_synthesizer anonymize input.csv --anonymize-pii --exclude-pii-type email
```
