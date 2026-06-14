from pathlib import Path

from data_synthesizer.cli import build_config
from data_synthesizer.config import create_default_config, load_config


def test_build_config_does_not_override_yaml_with_unspecified_optional_flags(tmp_path: Path):
    config_path = tmp_path / "config.yaml"
    create_default_config(config_path)
    config_text = config_path.read_text()
    config_text = config_text.replace("anonymize_pii: false", "anonymize_pii: true")
    config_text = config_text.replace("pii_text_mode: redact", "pii_text_mode: synthesize")
    config_path.write_text(config_text)

    config = build_config(
        config_path=config_path,
        privacy=None,
        seed=None,
        formula_behavior=None,
        include_hidden_sheets=None,
        preserve_dates=None,
        anonymize_embedded_numbers=None,
        anonymize_pii=None,
        pii_types=[],
        exclude_pii_types=[],
        pii_text_mode=None,
        preserve_email_domain=None,
        preserve_numeric_ids=None,
        preserve_columns=[],
        preserve_types=[],
    )

    assert config.anonymize_pii is True
    assert config.pii_text_mode == "synthesize"


def test_build_config_allows_cli_to_override_yaml(tmp_path: Path):
    config_path = tmp_path / "config.yaml"
    create_default_config(config_path)
    loaded = load_config(config_path)
    assert loaded.anonymize_pii is False

    config = build_config(
        config_path=config_path,
        privacy="high",
        seed=123,
        formula_behavior=None,
        include_hidden_sheets=None,
        preserve_dates=None,
        anonymize_embedded_numbers=None,
        anonymize_pii=True,
        pii_types=["email"],
        exclude_pii_types=["phone"],
        pii_text_mode=None,
        preserve_email_domain=None,
        preserve_numeric_ids=None,
        preserve_columns=[],
        preserve_types=[],
    )

    assert config.privacy_level == "high"
    assert config.seed == 123
    assert config.anonymize_pii is True
    assert config.pii_types == ["email"]
    assert config.exclude_pii_types == ["phone"]
