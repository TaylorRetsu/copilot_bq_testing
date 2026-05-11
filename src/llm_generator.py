from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional, Protocol

import yaml

from .config import ExpectedColumn, TableRef, load_config_data


class LLMProvider(Protocol):
    """Provider interface for language model text generation."""

    def generate_text(self, prompt: str) -> str:
        """Generate text from the given prompt."""


class OpenAIProvider:
    """OpenAI-based LLM provider.

    The import is lazy so the repo remains installable without an OpenAI client.
    """

    def __init__(self, model: str = "gpt-4.1-mini", api_key: Optional[str] = None) -> None:
        try:
            import openai
        except ImportError as exc:
            raise ImportError(
                "openai is required for OpenAIProvider. Install it with `pip install openai`."
            ) from exc

        self._client = openai
        if api_key:
            self._client.api_key = api_key
        self._model = model

    def generate_text(self, prompt: str) -> str:
        response = self._client.ChatCompletion.create(
            model=self._model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a highly reliable assistant that generates BigQuery test configuration "
                        "in valid YAML format. Return only the YAML text, with no explanation."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.0,
            max_tokens=1500,
        )
        return response.choices[0].message.content.strip()


class CopilotBusinessProvider:
    """GitHub Copilot Business LLM provider via Azure OpenAI.

    The import is lazy so the repo remains installable without the Azure OpenAI client.
    Uses Azure OpenAI SDK for Copilot Business endpoints.
    """

    def __init__(
        self,
        api_endpoint: str,
        api_key: str,
        model: str = "gpt-4",
    ) -> None:
        """Initialize Copilot Business provider.

        Args:
            api_endpoint: Azure OpenAI endpoint URL (e.g., https://<resource>.openai.azure.com/)
            api_key: Azure OpenAI API key
            model: Model name (e.g., gpt-4, gpt-4-turbo)
        """
        try:
            from azure.ai.openai import AzureOpenAI
        except ImportError as exc:
            raise ImportError(
                "azure-openai is required for CopilotBusinessProvider. Install it with `pip install azure-openai`."
            ) from exc

        self._client = AzureOpenAI(
            api_key=api_key,
            api_version="2024-02-15-preview",
            azure_endpoint=api_endpoint,
        )
        self._model = model

    def generate_text(self, prompt: str) -> str:
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a highly reliable assistant that generates BigQuery test configuration "
                        "in valid YAML format. Return only the YAML text, with no explanation."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.0,
            max_tokens=1500,
        )
        return response.choices[0].message.content.strip()


class LLMGenerator:
    """Generate BigQuery test configs from table metadata and user intent."""

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    def generate_config(
        self,
        source: TableRef,
        target: TableRef,
        source_schema: List[ExpectedColumn],
        target_schema: List[ExpectedColumn],
        source_sample_rows: List[Dict[str, Any]],
        target_sample_rows: List[Dict[str, Any]],
        intent: Optional[str] = None,
    ) -> str:
        prompt = self._build_prompt(
            source=source,
            target=target,
            source_schema=source_schema,
            target_schema=target_schema,
            source_sample_rows=source_sample_rows,
            target_sample_rows=target_sample_rows,
            intent=intent,
        )
        raw_text = self.provider.generate_text(prompt)
        config_text = self._clean_response(raw_text)
        self._validate_config(config_text)
        return config_text

    def _build_prompt(
        self,
        source: TableRef,
        target: TableRef,
        source_schema: List[ExpectedColumn],
        target_schema: List[ExpectedColumn],
        source_sample_rows: List[Dict[str, Any]],
        target_sample_rows: List[Dict[str, Any]],
        intent: Optional[str] = None,
    ) -> str:
        def pretty_schema(columns: List[ExpectedColumn]) -> str:
            if not columns:
                return "none"
            lines = []
            for index, column in enumerate(columns):
                position = getattr(column, "position", None)
                if position is None:
                    position = index
                col_name = getattr(column, "name", "<unknown>")
                col_type = getattr(column, "type", None) or getattr(column, "field_type", None)
                col_mode = getattr(column, "mode", None) or getattr(column, "field_mode", None) or "NULLABLE"
                lines.append(
                    f"- name: {col_name} | type: {col_type} | mode: {col_mode} | position: {position}"
                )
            return "\n".join(lines)

        def pretty_samples(rows: List[Dict[str, Any]]) -> str:
            if not rows:
                return "none"
            return "\n".join([yaml.safe_dump(row, sort_keys=False).strip() for row in rows])

        prompt_parts = [
            "Generate a valid BigQuery test configuration in YAML format for the repository's existing config schema.",
            "The configuration must include the source and target table references, and may include schema, mapping, volume, freshness, uniqueness, nullability, and pattern checks based on the observed table metadata.",
            "Do not include prose or markdown fences. Return only valid YAML.",
            "",
            f"Source table: {source.fully_qualified()}",
            f"Target table: {target.fully_qualified()}",
            "",
            "Source schema:",
            pretty_schema(source_schema),
            "",
            "Target schema:",
            pretty_schema(target_schema),
            "",
            "Source sample rows:",
            pretty_samples(source_sample_rows),
            "",
            "Target sample rows:",
            pretty_samples(target_sample_rows),
        ]

        if intent:
            prompt_parts.extend(["", f"User intent: {intent}"])

        prompt_parts.extend(
            [
                "",
                "Use the following config schema keys where appropriate:",
                "- source",
                "- target",
                "- schema: columns",
                "- mapping: keys, columns",
                "- volume: expected_row_count, min_rows, max_rows",
                "- freshness: timestamp_column, max_age_days",
                "- uniqueness: columns",
                "- nullability: columns",
                "- patterns: column, regex",
                "- synthetic_scenarios: name, filter, values, count",
            ]
        )

        return "\n".join(prompt_parts)

    def _clean_response(self, content: str) -> str:
        # Remove markdown code fences and leading/trailing whitespace
        cleaned = re.sub(r"^```(?:yaml)?\n", "", content.strip(), flags=re.IGNORECASE)
        cleaned = re.sub(r"\n```$", "", cleaned.strip(), flags=re.IGNORECASE)
        return cleaned.strip()

    def _validate_config(self, config_text: str) -> None:
        try:
            raw_config = yaml.safe_load(config_text)
        except yaml.YAMLError as exc:
            raise ValueError("Generated config is not valid YAML") from exc

        if raw_config is None:
            raise ValueError("Generated config is empty")

        load_config_data(raw_config)
