from data_synthesizer.config import Config
from data_synthesizer.pii_synthesizer import PiiSynthesizer, should_anonymize_pii_type


def test_pii_anonymization_is_optional_by_default():
    config = Config()
    assert not should_anonymize_pii_type("name", config)


def test_name_and_address_replacements_are_deterministic_for_seed():
    config = Config(seed=5, anonymize_pii=True)
    synthesizer = PiiSynthesizer(config)
    name_state = synthesizer.create_state("name")
    address_state = synthesizer.create_state("address")

    first = synthesizer.synthesize_scalar("Ada Lovelace", name_state)
    second = synthesizer.synthesize_scalar("Ada Lovelace", name_state)
    address = synthesizer.synthesize_scalar("1 Secret Street", address_state)

    assert first == second
    assert first != "Ada Lovelace"
    assert address != "1 Secret Street"
    assert any(street_type in address for street_type in ["Street", "Avenue", "Road", "Lane", "Drive"])


def test_email_domain_is_not_preserved_by_default():
    config = Config(seed=9, anonymize_pii=True)
    synthesizer = PiiSynthesizer(config)
    state = synthesizer.create_state("email")

    result = synthesizer.synthesize_scalar("ada@company.example", state)

    assert result.endswith("@example.invalid")
    assert result != "ada@company.example"


def test_email_domain_can_be_preserved_when_configured():
    config = Config(seed=9, anonymize_pii=True, preserve_email_domain=True)
    synthesizer = PiiSynthesizer(config)
    state = synthesizer.create_state("email")

    result = synthesizer.synthesize_scalar("ada@company.example", state)

    assert result.endswith("@company.example")
    assert result != "ada@company.example"


def test_phone_replacement_preserves_shape():
    config = Config(seed=12, anonymize_pii=True)
    synthesizer = PiiSynthesizer(config)
    state = synthesizer.create_state("phone")

    result = synthesizer.synthesize_scalar("(212) 555-1212", state)

    assert result != "(212) 555-1212"
    assert result[0] == "("
    assert result[4:6] == ") "
    assert result[9] == "-"
    assert len(result) == len("(212) 555-1212")


def test_text_redaction_replaces_direct_identifiers_only():
    config = Config(seed=3, anonymize_pii=True, pii_text_mode="redact")
    synthesizer = PiiSynthesizer(config)
    state = synthesizer.create_state("text")

    result = synthesizer.synthesize_scalar("Call Ada at ada@example.com or +1 212 555 1212.", state)

    assert "ada@example.com" not in result
    assert "+1 212 555 1212" not in result
    assert "Call Ada at" in result


def test_excluded_pii_type_is_not_anonymized():
    config = Config(anonymize_pii=True, exclude_pii_types=["email"])
    assert not should_anonymize_pii_type("email", config)
    assert should_anonymize_pii_type("name", config)
