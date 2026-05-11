"""Tests for interactive config generation."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock, patch

import pytest

from src.config import ExpectedColumn, TableRef
from src.interactive_config import InteractiveConfigBuilder, SuggestionGenerator
from src.llm_generator import LLMProvider


class MockLLMProvider:
    """Mock LLM provider for testing."""

    def __init__(self, responses: Optional[List[str]] = None) -> None:
        self.responses = responses or ["source:\n  dataset: test\n  table: src\n"]
        self.call_count = 0

    def generate_text(self, prompt: str) -> str:
        response = self.responses[self.call_count % len(self.responses)]
        self.call_count += 1
        return response


class TestSuggestionGenerator:
    """Test suggestion generation based on table metadata."""

    def test_detect_id_columns(self) -> None:
        """Test detection of ID-like columns."""
        schema = [
            ExpectedColumn(name="customer_id", type="INT64", position=0),
            ExpectedColumn(name="order_key", type="INT64", position=1),
            ExpectedColumn(name="email", type="STRING", position=2),
        ]
        detected = SuggestionGenerator._detect_id_columns(schema)
        assert "customer_id" in detected
        assert "order_key" in detected
        assert "email" not in detected

    def test_detect_required_columns(self) -> None:
        """Test detection of REQUIRED columns."""
        schema = [
            ExpectedColumn(name="id", type="INT64", position=0, mode="REQUIRED"),
            ExpectedColumn(name="name", type="STRING", position=1, mode="NULLABLE"),
        ]
        detected = SuggestionGenerator._detect_required_columns(schema)
        assert "id" in detected
        assert "name" not in detected

    def test_detect_timestamp_columns(self) -> None:
        """Test detection of timestamp/date columns."""
        schema = [
            ExpectedColumn(name="created_at", type="TIMESTAMP", position=0),
            ExpectedColumn(name="updated_date", type="DATE", position=1),
            ExpectedColumn(name="name", type="STRING", position=2),
        ]
        detected = SuggestionGenerator._detect_timestamp_columns(schema)
        assert "created_at" in detected
        assert "updated_date" in detected
        assert "name" not in detected

    def test_generate_suggestions(self) -> None:
        """Test full suggestion generation."""
        source_schema = [
            ExpectedColumn(name="user_id", type="INT64", position=0, mode="REQUIRED"),
            ExpectedColumn(name="created_at", type="TIMESTAMP", position=1),
        ]
        target_schema = [
            ExpectedColumn(name="user_id", type="INT64", position=0),
            ExpectedColumn(name="created_at", type="TIMESTAMP", position=1),
        ]
        source_rows = [{"user_id": 123, "created_at": "2024-01-01"}]
        target_rows = [{"user_id": 123, "created_at": "2024-01-01"}]

        suggestions = SuggestionGenerator.generate_suggestions(
            source_schema, target_schema, source_rows, target_rows
        )

        assert len(suggestions) > 0
        assert len(suggestions) <= 5
        assert any("unique" in s.lower() for s in suggestions)


class TestInteractiveConfigBuilder:
    """Test the interactive config builder."""

    @pytest.fixture
    def mock_bigquery_client(self) -> MagicMock:
        """Create a mock BigQuery client."""
        client = MagicMock()
        client.get_table_schema.return_value = [
            ExpectedColumn(name="id", type="INT64", position=0, mode="REQUIRED"),
            ExpectedColumn(name="name", type="STRING", position=1),
        ]
        client.get_table_sample.return_value = [
            {"id": 1, "name": "test"},
            {"id": 2, "name": "test2"},
        ]
        return client

    @pytest.fixture
    def builder(self, mock_bigquery_client: MagicMock) -> InteractiveConfigBuilder:
        """Create an InteractiveConfigBuilder with mocks."""
        llm_provider = MockLLMProvider(
            responses=[
                "source:\n  dataset: raw\n  table: customers\ntarget:\n  dataset: prod\n  table: customers\n"
            ]
        )
        source_ref = TableRef(project=None, dataset="raw", table="customers")
        target_ref = TableRef(project=None, dataset="prod", table="customers")

        return InteractiveConfigBuilder(
            source_ref=source_ref,
            target_ref=target_ref,
            llm_provider=llm_provider,
            bigquery_client=mock_bigquery_client,
            sample_rows=5,
        )

    def test_initialization(self, builder: InteractiveConfigBuilder) -> None:
        """Test builder initialization."""
        assert builder.source_ref.table == "customers"
        assert builder.target_ref.table == "customers"
        assert builder.current_config is None
        assert len(builder.messages) == 0

    def test_generate_initial_draft(self, builder: InteractiveConfigBuilder) -> None:
        """Test initial config generation."""
        draft = builder.generate_initial_draft(user_intent=None)

        assert "yaml" in draft
        assert "summary" in draft
        assert "suggestions" in draft
        assert len(draft["suggestions"]) > 0
        assert builder.current_config is not None

    def test_create_summary(self, builder: InteractiveConfigBuilder) -> None:
        """Test config summary creation."""
        config = {
            "schema": {"columns": [{"name": "id"}, {"name": "name"}]},
            "volume": {"expected_row_count": 1000},
            "uniqueness": {"columns": ["id"]},
        }
        summary = builder._create_summary(config)

        assert "Schema validation" in summary
        assert "Row volume check" in summary
        assert "Uniqueness" in summary

    def test_refine_config_without_initial_draft(
        self, builder: InteractiveConfigBuilder
    ) -> None:
        """Test that refining without initial draft raises error."""
        with pytest.raises(ValueError):
            builder.refine_config("Make it better")

    def test_get_conversation_state(self, builder: InteractiveConfigBuilder) -> None:
        """Test conversation state retrieval."""
        builder.generate_initial_draft()
        state = builder.get_conversation_state()

        assert "source" in state
        assert "target" in state
        assert "messages" in state
        assert "current_config" in state
        assert "suggestions" in state
