from pathlib import Path

import pandas as pd

from data_synthesizer.detectors import extract_numbers_in_text, infer_semantic_type, is_number_like


def test_is_number_like_with_numeric_strings():
    assert is_number_like("123")
    assert is_number_like("-45.67")
    assert is_number_like("1,234")


def test_is_number_like_rejects_text():
    assert not is_number_like("abc")
    assert not is_number_like("")
    assert not is_number_like(None)


def test_extract_numbers_in_text_detects_embedded_values():
    text = "Revenue 2024: 123,456 EUR and 78.9% growth"
    extracted = extract_numbers_in_text(text)
    assert "123,456" in extracted
    assert "78.9" in extracted


def test_infer_semantic_type_from_column_name():
    assert infer_semantic_type("OrderDate", pd.Series([])) == "date"
    assert infer_semantic_type("Revenue", pd.Series([100, 200])) == "amount"
    assert infer_semantic_type("Qty", pd.Series([1, 2, 3])) == "quantity"
    assert infer_semantic_type("ProfitMargin", pd.Series([10, 20])) == "percentage"
