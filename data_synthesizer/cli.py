from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

import typer

from .config import Config, DEFAULT_CONFIG, create_default_config, load_config
from .csv_processor import anonymize_csv, inspect_csv
from .excel_processor import anonymize_excel, inspect_excel
from .reporting import Report
from .utils import path_is_csv, path_is_excel

app = typer.Typer()
logger = logging.getLogger("data_synthesizer")


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format="%(levelname)s: %(message)s")


def build_config(
    config_path: Optional[Path],
    privacy: Optional[str],
    seed: Optional[int],
    formula_behavior: Optional[str],
    include_hidden_sheets: Optional[bool],
    preserve_dates: Optional[bool],
    anonymize_embedded_numbers: Optional[bool],
    anonymize_pii: Optional[bool],
    pii_types: list[str],
    exclude_pii_types: list[str],
    pii_text_mode: Optional[str],
    preserve_email_domain: Optional[bool],
    preserve_numeric_ids: Optional[bool],
    preserve_columns: list[str],
    preserve_types: list[str],
) -> Config:
    config = Config(**{field: getattr(DEFAULT_CONFIG, field) for field in DEFAULT_CONFIG.__dataclass_fields__})
    if config_path:
        config = load_config(config_path)
    if privacy:
        config.privacy_level = privacy
    if seed is not None:
        config.seed = seed
    if formula_behavior is not None:
        config.formula_behavior = formula_behavior
    if include_hidden_sheets is not None:
        config.include_hidden_sheets = include_hidden_sheets
    if preserve_dates is not None:
        config.preserve_dates = preserve_dates
    if anonymize_embedded_numbers is not None:
        config.anonymize_embedded_numbers = anonymize_embedded_numbers
    if anonymize_pii is not None:
        config.anonymize_pii = anonymize_pii
    if pii_types:
        config.pii_types = pii_types
    if exclude_pii_types:
        config.exclude_pii_types = exclude_pii_types
    if pii_text_mode is not None:
        config.pii_text_mode = pii_text_mode
    if preserve_email_domain is not None:
        config.preserve_email_domain = preserve_email_domain
    if preserve_numeric_ids is not None:
        config.preserve_numeric_ids = preserve_numeric_ids
    config.preserve_columns_cli = preserve_columns
    config.preserve_types_cli = preserve_types
    return config


@app.command()
def anonymize(
    input_path: Path = typer.Argument(..., exists=True, readable=True),
    output: Optional[Path] = typer.Option(None, "-o", "--output", help="Path to write the anonymized file."),
    privacy: Optional[str] = typer.Option(None, "--privacy", help="Privacy strength: low, medium, high."),
    seed: Optional[int] = typer.Option(None, "--seed", help="Random seed for reproducible synthesis."),
    config: Optional[Path] = typer.Option(None, "--config", exists=True, readable=True, help="YAML config file."),
    report: Optional[Path] = typer.Option(None, "--report", help="Path to write JSON report."),
    include_hidden_sheets: Optional[bool] = typer.Option(None, "--include-hidden-sheets/--no-include-hidden-sheets", help="Process hidden Excel sheets."),
    formula_behavior: Optional[str] = typer.Option(None, "--formula-behavior", help="Formula handling: preserve, replace_values, remove."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Do not write output file."),
    verbose: bool = typer.Option(False, "--verbose", help="Verbose logging."),
    preserve_dates: Optional[bool] = typer.Option(None, "--preserve-dates/--no-preserve-dates", help="Preserve date fields by default."),
    anonymize_embedded_numbers: Optional[bool] = typer.Option(None, "--anonymize-embedded-numbers/--no-anonymize-embedded-numbers", help="Anonymize numeric substrings inside text."),
    anonymize_pii: Optional[bool] = typer.Option(None, "--anonymize-pii/--no-anonymize-pii", help="Enable optional name, email, phone, address, organization, and text PII anonymization."),
    pii_type: list[str] = typer.Option([], "--pii-type", help="PII semantic type to anonymize when --anonymize-pii is enabled. Repeatable."),
    exclude_pii_type: list[str] = typer.Option([], "--exclude-pii-type", help="PII semantic type to leave unchanged even when --anonymize-pii is enabled. Repeatable."),
    pii_text_mode: Optional[str] = typer.Option(None, "--pii-text-mode", help="Free-text handling: redact or synthesize."),
    preserve_email_domain: Optional[bool] = typer.Option(None, "--preserve-email-domain/--no-preserve-email-domain", help="Preserve original email domains while anonymizing local parts."),
    preserve_numeric_ids: Optional[bool] = typer.Option(None, "--preserve-numeric-ids/--no-preserve-numeric-ids", help="Preserve numeric ID values unchanged."),
    preserve_column: list[str] = typer.Option([], "--preserve-column", help="Explicit column name to preserve."),
    preserve_type: list[str] = typer.Option([], "--preserve-type", help="Explicit semantic type to preserve."),
):
    _configure_logging(verbose)
    config_obj = build_config(
        config_path=config,
        privacy=privacy,
        seed=seed,
        formula_behavior=formula_behavior,
        include_hidden_sheets=include_hidden_sheets,
        preserve_dates=preserve_dates,
        anonymize_embedded_numbers=anonymize_embedded_numbers,
        anonymize_pii=anonymize_pii,
        pii_types=pii_type,
        exclude_pii_types=exclude_pii_type,
        pii_text_mode=pii_text_mode,
        preserve_email_domain=preserve_email_domain,
        preserve_numeric_ids=preserve_numeric_ids,
        preserve_columns=preserve_column,
        preserve_types=preserve_type,
    )
    if output is None:
        output = input_path.with_name(f"{input_path.stem}_synthetic{input_path.suffix}")
    if path_is_csv(input_path):
        report_obj = anonymize_csv(input_path, output, config_obj) if not dry_run else Report(source=str(input_path), output=str(output), file_type="csv", status="dry_run")
    elif path_is_excel(input_path):
        report_obj = anonymize_excel(input_path, output, config_obj) if not dry_run else Report(source=str(input_path), output=str(output), file_type="excel", status="dry_run")
    else:
        raise typer.BadParameter("Unsupported input format. Use CSV or Excel files.")
    if report:
        report_obj.save(report)
        logger.info(f"Report written to {report}")
    if dry_run:
        logger.info("Dry run complete. No output file was written.")
    else:
        logger.info(f"Output written to {output}")
    typer.echo(json.dumps(report_obj.as_dict(), indent=2))


@app.command()
def inspect(
    input_path: Path = typer.Argument(..., exists=True, readable=True),
    config: Optional[Path] = typer.Option(None, "--config", exists=True, readable=True, help="Optional YAML config for hidden sheet handling."),
    verbose: bool = typer.Option(False, "--verbose", help="Verbose logging."),
):
    _configure_logging(verbose)
    config_obj = load_config(config) if config else None
    if path_is_csv(input_path):
        summary = inspect_csv(input_path)
    elif path_is_excel(input_path):
        summary = inspect_excel(input_path, config_obj)
    else:
        raise typer.BadParameter("Unsupported input format. Use CSV or Excel files.")
    typer.echo(json.dumps(summary, indent=2))


@app.command()
def create_config(
    output: Path = typer.Argument(..., writable=True),
    verbose: bool = typer.Option(False, "--verbose", help="Verbose logging."),
):
    _configure_logging(verbose)
    create_default_config(output)
    logger.info(f"Created default config at {output}")


if __name__ == "__main__":
    app()
