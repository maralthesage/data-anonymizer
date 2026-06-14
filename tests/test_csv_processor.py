import csv
import re
from pathlib import Path

import pandas as pd

from data_synthesizer.config import Config
from data_synthesizer.csv_processor import anonymize_csv, inspect_csv


def test_csv_inspect_and_anonymize(tmp_path: Path):
    csv_path = tmp_path / "sample.csv"
    csv_path.write_text("OrderID,Amount,Description\n1,100,Revenue 100 EUR\n2,200,\n3,300,Profit 300\n")

    config = Config(seed=123, privacy_level="medium")
    report = anonymize_csv(csv_path, tmp_path / "output.csv", config)

    df = pd.read_csv(tmp_path / "output.csv", dtype=str)
    assert df.loc[0, "Amount"] != "100"
    assert df.loc[1, "Amount"] != "200"
    assert df.loc[2, "Description"] != "Profit 300"
    assert report.file_type == "csv"
    assert report.status == "completed"

    summary = inspect_csv(csv_path)
    assert summary["path"] == str(csv_path)
    assert any(col["name"] == "Amount" for col in summary["columns"])


def test_csv_preserves_delimiter(tmp_path: Path):
    csv_path = tmp_path / "sample_pipe.csv"
    csv_path.write_text("A|B\n1|2\n")
    config = Config(seed=0)
    anonymize_csv(csv_path, tmp_path / "output.csv", config)
    with open(tmp_path / "output.csv", newline="") as handle:
        dialect = csv.Sniffer().sniff(handle.read())
    assert dialect.delimiter == "|"


def test_csv_preserves_repeated_values_and_number_formats(tmp_path: Path):
    csv_path = tmp_path / "formats.csv"
    csv_path.write_text(
        "Item,Amount,Price,Note\n"
        'A,100,12.50,"Cost $1,234.50"\n'
        'B,100,12.50,"Cost $1,234.50"\n'
        'C,200,13.75,"Cost $2,000.00"\n'
    )

    output_path = tmp_path / "formats_out.csv"
    anonymize_csv(csv_path, output_path, Config(seed=77, privacy_level="medium"))
    df = pd.read_csv(output_path, dtype=str)

    assert df.loc[0, "Amount"] == df.loc[1, "Amount"]
    assert "." not in df.loc[0, "Amount"]
    assert df.loc[0, "Price"] == df.loc[1, "Price"]
    assert re.fullmatch(r"\d+\.\d{2}", df.loc[0, "Price"])
    assert df.loc[0, "Note"] == df.loc[1, "Note"]
    assert re.search(r"\$\d{1,3}(?:,\d{3})*\.\d{2}", df.loc[0, "Note"])


def test_csv_pii_anonymization_is_opt_in(tmp_path: Path):
    csv_path = tmp_path / "people.csv"
    csv_path.write_text("FullName,Email,Amount\nAda Lovelace,ada@example.com,100\n")

    output_path = tmp_path / "people_out.csv"
    anonymize_csv(csv_path, output_path, Config(seed=11))
    df = pd.read_csv(output_path, dtype=str)

    assert df.loc[0, "FullName"] == "Ada Lovelace"
    assert df.loc[0, "Email"] == "ada@example.com"
    assert df.loc[0, "Amount"] != "100"


def test_csv_anonymizes_enabled_pii_types_and_respects_exclusions(tmp_path: Path):
    csv_path = tmp_path / "people.csv"
    csv_path.write_text(
        "FullName,Email,Address,Notes\n"
        'Ada Lovelace,ada@example.com,"1 Secret Street","Email ada@example.com, revenue 100"\n'
        'Ada Lovelace,ada@example.com,"1 Secret Street","Email ada@example.com, revenue 100"\n'
    )

    output_path = tmp_path / "people_out.csv"
    config = Config(seed=11, anonymize_pii=True, exclude_pii_types=["email"])
    anonymize_csv(csv_path, output_path, config)
    df = pd.read_csv(output_path, dtype=str)

    assert df.loc[0, "FullName"] == df.loc[1, "FullName"]
    assert df.loc[0, "FullName"] != "Ada Lovelace"
    assert df.loc[0, "Email"] == "ada@example.com"
    assert df.loc[0, "Address"] != "1 Secret Street"
    assert "ada@example.com" in df.loc[0, "Notes"]
    assert "100" not in df.loc[0, "Notes"]
