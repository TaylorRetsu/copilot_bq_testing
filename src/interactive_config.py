"""Interactive configuration builder for BigQuery test configs.

This module provides an interactive conversation interface for refining BigQuery
test configurations through multi-turn LLM interaction with prompt suggestions.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import yaml

from .bq_client import BigQueryClient
from .config import ExpectedColumn, TableRef, load_config_data
from .llm_generator import LLMGenerator, LLMProvider


class SuggestionGenerator:
    """Generate suggestions based on table metadata."""

    @staticmethod
    def generate_suggestions(
        source_schema: List[ExpectedColumn],
        target_schema: List[ExpectedColumn],
        source_rows: List[Dict[str, Any]],
        target_rows: List[Dict[str, Any]],
    ) -> List[str]:
        """Generate 3-5 smart suggestions based on detected table characteristics.

        Args:
            source_schema: Source table schema
            target_schema: Target table schema
            source_rows: Sample rows from source table
            target_rows: Sample rows from target table

        Returns:
            List of suggestion strings (max 5)
        """
        suggestions = []

        # Detect ID-like columns (names ending in _id, id, key, etc.)
        id_columns = SuggestionGenerator._detect_id_columns(source_schema)
        if id_columns:
            suggestions.append(f"Validate uniqueness on {', '.join(id_columns)}")

        # Detect required/non-nullable columns
        required_columns = SuggestionGenerator._detect_required_columns(source_schema)
        if required_columns:
            suggestions.append(f"Check for NULL values in {', '.join(required_columns)}")

        # Detect timestamp/date columns
        timestamp_columns = SuggestionGenerator._detect_timestamp_columns(source_schema)
        if timestamp_columns:
            suggestions.append(f"Verify data freshness using {timestamp_columns[0]}")

        # Detect email-like or string pattern columns
        pattern_columns = SuggestionGenerator._detect_pattern_columns(source_rows)
        if pattern_columns:
            suggestions.append(f"Validate formats in {', '.join(pattern_columns)}")

        # Suggest source-to-target mapping if both tables are provided
        if source_schema and target_schema:
            suggestions.append("Verify all source rows map to target table")

        return suggestions[:5]

    @staticmethod
    def _detect_id_columns(schema: List[ExpectedColumn]) -> List[str]:
        """Detect columns that look like IDs."""
        id_keywords = {"_id", "_key", "_code", "id", "key", "code"}
        detected = []
        for col in schema:
            col_name = getattr(col, "name", "").lower()
            if any(kw in col_name for kw in id_keywords):
                detected.append(col_name)
        return detected

    @staticmethod
    def _detect_required_columns(schema: List[ExpectedColumn]) -> List[str]:
        """Detect columns marked as REQUIRED or not nullable."""
        required = []
        for col in schema:
            col_mode = getattr(col, "mode", None) or getattr(col, "field_mode", None) or "NULLABLE"
            col_name = getattr(col, "name", "")
            if col_mode.upper() == "REQUIRED":
                required.append(col_name)
        return required

    @staticmethod
    def _detect_timestamp_columns(schema: List[ExpectedColumn]) -> List[str]:
        """Detect timestamp/date columns."""
        timestamps = []
        for col in schema:
            col_type = getattr(col, "type", None) or getattr(col, "field_type", None) or ""
            col_name = getattr(col, "name", "")
            if col_type.upper() in ("TIMESTAMP", "DATE", "DATETIME", "TIME"):
                timestamps.append(col_name)
        return timestamps

    @staticmethod
    def _detect_pattern_columns(rows: List[Dict[str, Any]]) -> List[str]:
        """Detect columns that might benefit from pattern validation (e.g., email)."""
        if not rows:
            return []

        pattern_columns = []
        sample_row = rows[0] if rows else {}

        for key, value in sample_row.items():
            if isinstance(value, str):
                if "@" in value and "." in value:  # email-like
                    pattern_columns.append(key)
                elif value.startswith("+") or (len(value) > 9 and value.replace("-", "").isdigit()):  # phone-like
                    pattern_columns.append(key)

        return pattern_columns


class InteractiveConfigBuilder:
    """Build and refine BigQuery test configs through multi-turn conversation.

    Manages conversation history, generates initial drafts, accepts user feedback,
    refines configs through the LLM, and provides smart suggestions.
    """

    def __init__(
        self,
        source_ref: TableRef,
        target_ref: TableRef,
        llm_provider: LLMProvider,
        bigquery_client: BigQueryClient,
        sample_rows: int = 5,
    ) -> None:
        """Initialize the interactive config builder.

        Args:
            source_ref: Source BigQuery table reference
            target_ref: Target BigQuery table reference
            llm_provider: LLM provider instance for generation and refinement
            bigquery_client: BigQuery client for metadata extraction
            sample_rows: Number of sample rows to fetch per table
        """
        self.source_ref = source_ref
        self.target_ref = target_ref
        self.provider = llm_provider
        self.client = bigquery_client
        self.sample_rows = sample_rows

        # Fetch metadata once during initialization
        self.source_schema = bigquery_client.get_table_schema(source_ref)
        self.target_schema = bigquery_client.get_table_schema(target_ref)
        self.source_rows = bigquery_client.get_table_sample(source_ref, limit=sample_rows)
        self.target_rows = bigquery_client.get_table_sample(target_ref, limit=sample_rows)

        # Conversation state
        self.messages: List[Dict[str, str]] = []
        self.current_config: Optional[str] = None
        self.suggestions: List[str] = []

    def generate_initial_draft(self, user_intent: Optional[str] = None) -> Dict[str, Any]:
        """Generate an initial config draft.

        Args:
            user_intent: Optional user intent text to guide generation

        Returns:
            Dictionary with keys: 'yaml', 'summary', 'suggestions'
        """
        generator = LLMGenerator(self.provider)

        # Build prompt
        config_yaml = generator.generate_config(
            source=self.source_ref,
            target=self.target_ref,
            source_schema=self.source_schema,
            target_schema=self.target_schema,
            source_sample_rows=self.source_rows,
            target_sample_rows=self.target_rows,
            intent=user_intent,
        )

        # Store in conversation history
        self.current_config = config_yaml
        self.messages.append(
            {
                "role": "system",
                "content": f"Generated initial config from user intent: {user_intent or 'data quality checks'}",
            }
        )

        # Generate suggestions
        self.suggestions = SuggestionGenerator.generate_suggestions(
            self.source_schema,
            self.target_schema,
            self.source_rows,
            self.target_rows,
        )

        # Parse YAML to create summary
        config_dict = yaml.safe_load(config_yaml)
        summary = self._create_summary(config_dict)

        return {
            "yaml": config_yaml,
            "summary": summary,
            "suggestions": self.suggestions,
        }

    def refine_config(self, user_feedback: str) -> Dict[str, Any]:
        """Refine the current config based on user feedback.

        Args:
            user_feedback: User's refinement request or feedback

        Returns:
            Dictionary with keys: 'yaml', 'summary', 'suggestions'

        Raises:
            ValueError: If no current config exists or YAML validation fails
        """
        if not self.current_config:
            raise ValueError("No current config to refine. Call generate_initial_draft first.")

        # Add user feedback to conversation
        self.messages.append({"role": "user", "content": user_feedback})

        # Build refinement prompt
        refinement_prompt = self._build_refinement_prompt(user_feedback)
        generator = LLMGenerator(self.provider)

        refined_yaml = self.provider.generate_text(refinement_prompt)
        refined_yaml = generator._clean_response(refined_yaml)

        # Validate the refined config
        try:
            generator._validate_config(refined_yaml)
        except Exception as e:
            raise ValueError(f"Refined config validation failed: {e}")

        # Update state
        self.current_config = refined_yaml
        self.messages.append({"role": "assistant", "content": refined_yaml})

        # Update suggestions
        config_dict = yaml.safe_load(refined_yaml)
        summary = self._create_summary(config_dict)

        return {
            "yaml": refined_yaml,
            "summary": summary,
            "suggestions": self.suggestions,
        }

    def _build_refinement_prompt(self, user_feedback: str) -> str:
        """Build a prompt for refining the current config."""
        prompt_parts = [
            "You are a BigQuery test configuration expert.",
            "The user provided feedback on the current configuration.",
            "Based on their feedback, refine and improve the YAML configuration.",
            "Return only valid YAML, no explanation.",
            "",
            "Current configuration:",
            self.current_config or "",
            "",
            "User feedback:",
            user_feedback,
            "",
            "Refined configuration (valid YAML only):",
        ]
        return "\n".join(prompt_parts)

    def _create_summary(self, config_dict: Dict[str, Any]) -> str:
        """Create a human-readable summary of the config."""
        checks = []

        if "schema" in config_dict:
            num_cols = len(config_dict["schema"].get("columns", []))
            checks.append(f"Schema validation ({num_cols} columns)")

        if "volume" in config_dict:
            checks.append("Row volume check")

        if "uniqueness" in config_dict:
            cols = config_dict["uniqueness"].get("columns", [])
            checks.append(f"Uniqueness on {', '.join(cols)}")

        if "nullability" in config_dict:
            cols = config_dict["nullability"].get("columns", [])
            checks.append(f"Nullability check on {', '.join(cols)}")

        if "freshness" in config_dict:
            checks.append("Data freshness validation")

        if "patterns" in config_dict:
            checks.append("Pattern validation")

        if "mapping" in config_dict:
            checks.append("Source-to-target mapping")

        if "hash_compare" in config_dict:
            checks.append("Hash comparison")

        summary = f"Config includes: {', '.join(checks)}"
        return summary

    def get_conversation_state(self) -> Dict[str, Any]:
        """Get the current conversation state for serialization."""
        return {
            "source": self.source_ref.fully_qualified(),
            "target": self.target_ref.fully_qualified(),
            "messages": self.messages,
            "current_config": self.current_config,
            "suggestions": self.suggestions,
        }
