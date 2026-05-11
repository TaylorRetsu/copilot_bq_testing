"""Tests for agent handler functions."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src import agent_handler


class TestAgentHandler:
    """Test agent handler functions."""

    @patch("src.agent_handler.OpenAIProvider")
    @patch("src.agent_handler.BigQueryClient")
    @patch("src.agent_handler.InteractiveConfigBuilder")
    def test_generate_initial_config_success(
        self, mock_builder_class: MagicMock, mock_client_class: MagicMock, mock_openai_class: MagicMock
    ) -> None:
        """Test successful initial config generation."""
        # Setup mocks
        mock_provider = MagicMock()
        mock_openai_class.return_value = mock_provider

        mock_builder = MagicMock()
        mock_builder_class.return_value = mock_builder
        mock_builder.generate_initial_draft.return_value = {
            "yaml": "source:\n  dataset: test\n",
            "summary": "Config includes: Schema validation",
            "suggestions": ["Test suggestion 1", "Test suggestion 2"],
        }

        result = agent_handler.generate_initial_config(
            source="test_dataset.test_table",
            target="test_dataset.test_table_out",
            llm_api_key="test_key",  # Provide API key to avoid error
        )

        assert result["status"] == "success"
        assert "config_id" in result
        assert "yaml" in result
        assert "summary" in result
        assert "suggestions" in result
        assert len(result["suggestions"]) == 2

    @patch("src.agent_handler.BigQueryClient")
    def test_generate_initial_config_failure(self, mock_client_class: MagicMock) -> None:
        """Test initial config generation with error."""
        mock_client_class.side_effect = Exception("BigQuery error")

        result = agent_handler.generate_initial_config(
            source="test_dataset.test_table",
            target="test_dataset.test_table_out",
        )

        assert result["status"] == "error"
        assert "error" in result

    @patch("src.agent_handler._build_llm_provider")
    def test_refine_config_success(self, mock_build_provider: MagicMock) -> None:
        """Test successful config refinement."""
        mock_provider = MagicMock()
        mock_provider.generate_text.return_value = "refined:\n  yaml: true\n"
        mock_build_provider.return_value = mock_provider

        result = agent_handler.refine_config(
            yaml_content="original:\n  yaml: true\n",
            feedback="Make it better",
        )

        assert result["status"] == "success"
        assert "yaml" in result
        assert "summary" in result

    @patch("src.agent_handler.Path")
    def test_save_and_validate_config_success(self, mock_path_class: MagicMock) -> None:
        """Test successful config save."""
        mock_file = MagicMock()
        mock_path_class.return_value = mock_file
        mock_file.parent.mkdir = MagicMock()
        mock_file.write_text = MagicMock()

        result = agent_handler.save_and_validate_config(
            yaml_content="test: yaml",
            output_path="/tmp/test_config.yaml",
        )

        assert result["status"] == "success"
        assert "path" in result
        mock_file.write_text.assert_called_once()

    @patch("src.agent_handler.Path")
    def test_save_and_validate_config_failure(self, mock_path_class: MagicMock) -> None:
        """Test config save with invalid path."""
        mock_file = MagicMock()
        mock_path_class.return_value = mock_file
        mock_file.parent.mkdir = MagicMock()
        mock_file.write_text = MagicMock(side_effect=Exception("Permission denied"))

        result = agent_handler.save_and_validate_config(
            yaml_content="test: yaml",
            output_path="/invalid/path/that/does/not/exist/config.yaml",
        )

        assert result["status"] == "error"
        assert "error" in result
