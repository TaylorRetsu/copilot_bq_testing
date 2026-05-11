"""Agent handler for VS Code Copilot Chat integration.

This module provides handler functions that bridge VS Code Copilot Chat
with the backend config generation logic.
"""

from __future__ import annotations

import json
import logging
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

from .bq_client import BigQueryClient
from .interactive_config import InteractiveConfigBuilder
from .llm_generator import OpenAIProvider, CopilotBusinessProvider, LLMProvider
from .config import TableRef

LOGGER = logging.getLogger(__name__)


def _build_llm_provider(
    provider_name: str,
    model: str,
    api_key: Optional[str] = None,
    api_endpoint: Optional[str] = None,
) -> LLMProvider:
    """Build an LLM provider instance (mirrors agent.py implementation)."""
    provider_lower = provider_name.lower()

    if provider_lower == "openai":
        return OpenAIProvider(model=model, api_key=api_key)
    elif provider_lower == "copilot":
        if not api_endpoint:
            raise ValueError("api_endpoint is required for Copilot Business provider")
        if not api_key:
            raise ValueError("api_key is required for Copilot Business provider")
        return CopilotBusinessProvider(
            api_endpoint=api_endpoint,
            api_key=api_key,
            model=model,
        )
    else:
        raise ValueError(f"Unsupported LLM provider: {provider_name}")


def generate_initial_config(
    source: str,
    target: str,
    project: Optional[str] = None,
    llm_provider: str = "openai",
    llm_model: str = "gpt-4.1-mini",
    llm_api_key: Optional[str] = None,
    llm_endpoint: Optional[str] = None,
    sample_rows: int = 5,
) -> Dict[str, Any]:
    """Generate an initial config draft.

    Args:
        source: Source BigQuery table (dataset.table or project.dataset.table)
        target: Target BigQuery table (dataset.table or project.dataset.table)
        project: Optional Google Cloud project override
        llm_provider: LLM provider name
        llm_model: Model name
        llm_api_key: API key override
        llm_endpoint: Azure endpoint URL (required for copilot)
        sample_rows: Number of sample rows to fetch

    Returns:
        Dictionary with keys: status, config_id, yaml, summary, suggestions, error (if failed)
    """
    try:
        source_ref = TableRef.from_string(source)
        target_ref = TableRef.from_string(target)
        client_project = project or source_ref.project or target_ref.project
        client = BigQueryClient(project=client_project)

        provider = _build_llm_provider(llm_provider, llm_model, llm_api_key, llm_endpoint)
        builder = InteractiveConfigBuilder(
            source_ref=source_ref,
            target_ref=target_ref,
            llm_provider=provider,
            bigquery_client=client,
            sample_rows=sample_rows,
        )

        draft = builder.generate_initial_draft(user_intent=None)

        # Generate a unique config ID for this conversation
        config_id = f"{source_ref.dataset}_{target_ref.table}"

        return {
            "status": "success",
            "config_id": config_id,
            "yaml": draft["yaml"],
            "summary": draft["summary"],
            "suggestions": draft["suggestions"],
        }
    except Exception as e:
        LOGGER.error("Error generating initial config: %s", e)
        return {
            "status": "error",
            "error": str(e),
        }


def refine_config(
    yaml_content: str,
    feedback: str,
    llm_provider: str = "openai",
    llm_model: str = "gpt-4.1-mini",
    llm_api_key: Optional[str] = None,
    llm_endpoint: Optional[str] = None,
) -> Dict[str, Any]:
    """Refine an existing config based on user feedback.

    Args:
        yaml_content: Current YAML config content
        feedback: User feedback for refinement
        llm_provider: LLM provider name
        llm_model: Model name
        llm_api_key: API key override
        llm_endpoint: Azure endpoint URL (required for copilot)

    Returns:
        Dictionary with keys: status, yaml, summary, suggestions, error (if failed)
    """
    try:
        provider = _build_llm_provider(llm_provider, llm_model, llm_api_key, llm_endpoint)

        # For now, we'll use a simplified refinement approach
        # In production, this would use the full InteractiveConfigBuilder with conversation history
        refinement_prompt = (
            f"You are a BigQuery test configuration expert. "
            f"The user provided feedback on the current configuration. "
            f"Based on their feedback, refine and improve the YAML configuration. "
            f"Return only valid YAML, no explanation.\n\n"
            f"Current configuration:\n{yaml_content}\n\n"
            f"User feedback:\n{feedback}\n\n"
            f"Refined configuration (valid YAML only):"
        )

        refined_yaml = provider.generate_text(refinement_prompt)

        return {
            "status": "success",
            "yaml": refined_yaml,
            "summary": f"Config refined based on: {feedback}",
            "suggestions": ["Accept this configuration", "Provide more feedback"],
        }
    except Exception as e:
        LOGGER.error("Error refining config: %s", e)
        return {
            "status": "error",
            "error": str(e),
        }


def save_and_validate_config(
    yaml_content: str,
    output_path: str,
) -> Dict[str, Any]:
    """Save a config to file.

    Args:
        yaml_content: YAML config content to save
        output_path: Path where to write the config

    Returns:
        Dictionary with keys: status, path, error (if failed)
    """
    try:
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(yaml_content, encoding="utf-8")

        return {
            "status": "success",
            "path": str(output_file),
        }
    except Exception as e:
        LOGGER.error("Error saving config: %s", e)
        return {
            "status": "error",
            "error": str(e),
        }
