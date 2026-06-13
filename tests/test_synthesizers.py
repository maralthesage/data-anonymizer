import re

import pandas as pd

from data_synthesizer.config import Config
from data_synthesizer.synthesizers import NumericSynthesizer


def test_synthesize_series_preserves_missing_values():
    config = Config(seed=123, privacy_level="medium")
    synthesizer = NumericSynthesizer(config)
    series = pd.Series([100, None, 200, "", 300])
    result = synthesizer.synthesize_series(series, "amount")
    assert result.isna().sum() == 1
    assert result.iloc[0] != 100
    assert result.iloc[2] != 200
    assert result.iloc[4] != 300


def test_synthesize_percentage_ranges():
    config = Config(seed=42, privacy_level="medium")
    synthesizer = NumericSynthesizer(config)
    series = pd.Series([10, 20, 30])
    result = synthesizer.synthesize_series(series, "percentage")
    assert all(0 <= float(x) <= 100 for x in result)


def test_synthesize_id_values_are_deterministic_for_seed():
    config = Config(seed=7, privacy_level="medium")
    synthesizer = NumericSynthesizer(config)
    first = synthesizer.synthesize_scalar("12345", None, "id")
    second = synthesizer.synthesize_scalar("12345", None, "id")
    assert first == second
    assert first != "12345"


def test_repeated_values_share_synthetic_value_and_preserve_numeric_format():
    config = Config(seed=21, privacy_level="medium")
    synthesizer = NumericSynthesizer(config)
    series = pd.Series(["100", "100", "100.00", "1,000", "1,000", "$1,234.50", "$1,234.50"])

    result = synthesizer.synthesize_series(series, "amount")

    assert result.iloc[0] == result.iloc[1]
    assert "." not in result.iloc[0]
    assert re.fullmatch(r"\d+\.\d{2}", result.iloc[2])
    assert result.iloc[3] == result.iloc[4]
    assert "," in result.iloc[3]
    assert "." not in result.iloc[3]
    assert result.iloc[5] == result.iloc[6]
    assert re.fullmatch(r"\$\d{1,3}(?:,\d{3})*\.\d{2}", result.iloc[5])
