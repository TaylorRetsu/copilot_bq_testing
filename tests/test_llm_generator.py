from __future__ import annotations

import pytest

from src.config import TableRef
from src.llm_generator import LLMGenerator, LLMProvider


class FakeProvider(LLMProvider):
    def __init__(self, response: str) -> None:
        self.response = response

    def generate_text(self, prompt: str) -> str:
        return self.response


def test_llm_generator_accepts_valid_yaml_config() -> None:
    provider = FakeProvider(
        """
source:
  dataset: raw
  table: source_table

target:
  dataset: analytics
  table: target_table

volume:
  min_rows: 100
"""
    )
    generator = LLMGenerator(provider)
    config_text = generator.generate_config(
        source=TableRef(project=None, dataset="raw", table="source_table"),
        target=TableRef(project=None, dataset="analytics", table="target_table"),
        source_schema=[],
        target_schema=[],
        source_sample_rows=[],
        target_sample_rows=[],
        intent="Generate validation config for a simple ETL pipeline.",
    )

    assert "source:" in config_text
    assert "target:" in config_text
    assert "volume:" in config_text


def test_llm_generator_rejects_invalid_yaml() -> None:
    provider = FakeProvider("not valid yaml: [")
    generator = LLMGenerator(provider)

    with pytest.raises(ValueError, match="Generated config is not valid YAML"):
        generator.generate_config(
            source=TableRef(project=None, dataset="raw", table="source_table"),
            target=TableRef(project=None, dataset="analytics", table="target_table"),
            source_schema=[],
            target_schema=[],
            source_sample_rows=[],
            target_sample_rows=[],
            intent="Test invalid yaml handling.",
        )
