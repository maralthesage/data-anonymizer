import re
from pathlib import Path

from openpyxl import Workbook, load_workbook

from data_synthesizer.config import Config
from data_synthesizer.excel_processor import anonymize_excel


def test_excel_anonymize_multisheet(tmp_path: Path):
    workbook_path = tmp_path / "sample.xlsx"
    wb = Workbook()
    sheet1 = wb.active
    sheet1.title = "Sales"
    sheet1.append(["OrderID", "Revenue", "Quantity"])
    sheet1.append([123, 1000, 5])
    sheet1.append([124, 2000, 10])
    sheet2 = wb.create_sheet("Notes")
    sheet2.append(["Comment"])
    sheet2.append(["Revenue 2024: 1500 EUR"])
    wb.save(workbook_path)

    config = Config(seed=42, privacy_level="medium")
    output_path = tmp_path / "synthetic.xlsx"
    report = anonymize_excel(workbook_path, output_path, config)

    out_wb = load_workbook(output_path, data_only=True)
    assert "Sales" in out_wb.sheetnames
    assert "Notes" in out_wb.sheetnames
    sales = out_wb["Sales"]
    assert sales[2][1].value != 1000
    assert sales[3][1].value != 2000
    notes = out_wb["Notes"]
    assert "Revenue" in str(notes[2][0].value)
    assert "EUR" in str(notes[2][0].value)
    assert report.status == "completed"


def test_excel_missing_values_preserved(tmp_path: Path):
    workbook_path = tmp_path / "missing.xlsx"
    wb = Workbook()
    sheet = wb.active
    sheet.append(["Amount", "Quantity"])
    sheet.append([None, 3])
    sheet.append([200, None])
    wb.save(workbook_path)

    output_path = tmp_path / "missing_out.xlsx"
    config = Config(seed=99, privacy_level="medium")
    anonymize_excel(workbook_path, output_path, config)

    out_wb = load_workbook(output_path, data_only=True)
    assert out_wb.active[2][0].value is None
    assert out_wb.active[3][1].value is None


def test_excel_handles_merged_cells(tmp_path: Path):
    workbook_path = tmp_path / "merged.xlsx"
    wb = Workbook()
    sheet = wb.active
    sheet.append(["Amount", "Quantity"])
    sheet.append([100, 5])
    sheet.append([200, 10])
    sheet.merge_cells("A2:B2")
    wb.save(workbook_path)

    output_path = tmp_path / "merged_out.xlsx"
    config = Config(seed=42, privacy_level="medium")
    report = anonymize_excel(workbook_path, output_path, config)

    out_wb = load_workbook(output_path, data_only=True)
    assert out_wb.active[2][0].value is not None
    assert out_wb.active[3][0].value != 200
    assert report.status == "completed"


def test_excel_preserves_repeated_values_types_and_number_formats(tmp_path: Path):
    workbook_path = tmp_path / "formats.xlsx"
    wb = Workbook()
    sheet = wb.active
    sheet.append(["Amount", "Price", "Note"])
    sheet.append([100, 12.5, "Cost $1,234.50"])
    sheet.append([100, 12.5, "Cost $1,234.50"])
    sheet["B2"].number_format = "$#,##0.00"
    sheet["B3"].number_format = "$#,##0.00"
    wb.save(workbook_path)

    output_path = tmp_path / "formats_out.xlsx"
    anonymize_excel(workbook_path, output_path, Config(seed=88, privacy_level="medium"))

    out_wb = load_workbook(output_path, data_only=True)
    out_sheet = out_wb.active
    assert out_sheet["A2"].value == out_sheet["A3"].value
    assert isinstance(out_sheet["A2"].value, int)
    assert out_sheet["B2"].value == out_sheet["B3"].value
    assert isinstance(out_sheet["B2"].value, float)
    assert out_sheet["B2"].number_format == "$#,##0.00"
    assert out_sheet["B3"].number_format == "$#,##0.00"
    assert out_sheet["C2"].value == out_sheet["C3"].value
    assert re.search(r"\$\d{1,3}(?:,\d{3})*\.\d{2}", out_sheet["C2"].value)


def test_excel_optional_pii_anonymization(tmp_path: Path):
    workbook_path = tmp_path / "people.xlsx"
    wb = Workbook()
    sheet = wb.active
    sheet.append(["FullName", "Email", "Address", "Notes"])
    sheet.append(["Ada Lovelace", "ada@example.com", "1 Secret Street", "Call ada@example.com about 100"])
    sheet.append(["Ada Lovelace", "ada@example.com", "1 Secret Street", "Call ada@example.com about 100"])
    wb.save(workbook_path)

    unchanged_path = tmp_path / "people_unchanged.xlsx"
    anonymize_excel(workbook_path, unchanged_path, Config(seed=14))
    unchanged = load_workbook(unchanged_path, data_only=True).active
    assert unchanged["A2"].value == "Ada Lovelace"
    assert unchanged["B2"].value == "ada@example.com"

    output_path = tmp_path / "people_out.xlsx"
    anonymize_excel(workbook_path, output_path, Config(seed=14, anonymize_pii=True))
    out_sheet = load_workbook(output_path, data_only=True).active
    assert out_sheet["A2"].value == out_sheet["A3"].value
    assert out_sheet["A2"].value != "Ada Lovelace"
    assert out_sheet["B2"].value != "ada@example.com"
    assert out_sheet["C2"].value != "1 Secret Street"
    assert "ada@example.com" not in out_sheet["D2"].value
    assert "100" not in out_sheet["D2"].value
