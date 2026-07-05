"""
Orchestration module for the BigQuery data engineering test agent.

This module serves as the main entry point for running the complete test suite.
It coordinates loading configurations, establishing BigQuery connections, executing
all configured data quality checks, optionally generating synthetic test scenarios,
and producing a final test report.

Key responsibilities:
- Parse command-line arguments
- Load and parse test configurations from YAML/JSON files
- Instantiate BigQuery client and data generators
- Execute all configured data validation checks
- Generate and export test reports in JSON or text format
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Optional

from .bq_client import BigQueryClient
from .checks import (
    check_freshness,
    check_hash_compare,
    check_nullability,
    check_patterns,
    check_row_volume,
    check_schema,
    check_source_target_mapping,
    check_uniqueness,
)
from .config import TableRef, load_config
from .llm_generator import LLMGenerator, LLMProvider, OpenAIProvider, CopilotBusinessProvider
from .interactive_config import InteractiveConfigBuilder
from .reports import CheckResult, Report
from .synthetic_data import SyntheticDataGenerator


LOGGER = logging.getLogger(__name__)


def run_test_suite(
    config_path: str,
    report_path: Optional[str] = None,
    project: Optional[str] = None,
    enable_synthetic: bool = False,
) -> Report:
    """
    Main orchestration function that executes the complete BigQuery data testing suite.
    
    This function:
    1. Loads the test configuration from the provided YAML/JSON file
    2. Initializes a BigQuery client (using override project if provided)
    3. Executes all configured data quality checks (volume, schema, mapping, etc.)
    4. Optionally generates synthetic test data if scenarios are defined and enabled
    5. Writes the report to JSON if a report path is provided
    6. Returns a Report object with all check results
    
    Args:
        config_path: Path to YAML or JSON configuration file defining tests and expectations
        report_path: Optional path where a JSON report should be written
        project: Optional Google Cloud project ID to override config defaults
        enable_synthetic: Boolean flag to enable synthetic scenario generation
    
    Returns:
        A Report object containing all check results and overall status
    """
    config = load_config(config_path)
    client_project = project or config.source.project or config.target.project
    client = BigQueryClient(project=client_project)
    generator = SyntheticDataGenerator(client)
    report = Report()

    # Execute volume checks on both source and target tables to ensure data counts are within expectations
    report.add(check_row_volume(client, config.source, config.volume))
    report.add(check_row_volume(client, config.target, config.volume))
    
    # Validate schema definitions: column names, data types, and order must match expected spec
    report.add(check_schema(client, config.source, config.schema))
    report.add(check_schema(client, config.target, config.schema))
    
    # Check for uniqueness violations in candidate key columns
    report.add(check_uniqueness(client, config.target, config.uniqueness))
    
    # Verify required fields contain no NULL values
    report.add(check_nullability(client, config.target, config.nullability))
    
    # Validate data freshness by checking timestamp column recency
    report.add(check_freshness(client, config.target, config.freshness))
    
    # Verify column values match expected regex patterns (emails, IDs, dates, etc.)
    report.add(check_patterns(client, config.target, config.patterns))
    
    # Validate that source columns are correctly mapped to target columns
    report.add(check_source_target_mapping(client, config.source, config.target, config.mapping))
    
    # Row-level hash comparison: detect data transformations or mapping issues
    report.add(check_hash_compare(client, config.source, config.target, config.mapping))

    # If synthetic scenario generation is enabled, ensure all required test scenarios exist
    # If configured but not enabled, report as SKIPPED
    if enable_synthetic and config.synthetic_scenarios:
        report.add(generator.ensure_scenarios(config.target, config.synthetic_scenarios))
    elif config.synthetic_scenarios:
        report.add(
            CheckResult(
                name="Synthetic scenario generation",
                status="SKIPPED",
                message="Synthetic generation configured but not enabled.",
                details={"scenario_count": len(config.synthetic_scenarios)},
            )
        )

    # If a report output path was specified, write results as JSON for downstream processing
    if report_path:
        report.write_json(report_path)
        LOGGER.info("Wrote report to %s", report_path)

    return report


def _build_llm_provider(
    provider_name: str,
    model: str,
    api_key: Optional[str] = None,
    api_endpoint: Optional[str] = None,
) -> LLMProvider:
    """Build an LLM provider instance.
    
    Args:
        provider_name: Name of the provider ("openai" or "copilot")
        model: Model name to use
        api_key: API key for authentication
        api_endpoint: Azure endpoint URL (required for "copilot" provider)
    
    Returns:
        Configured LLMProvider instance
    
    Raises:
        ValueError: If provider is unsupported or required args are missing
    """
    provider_lower = provider_name.lower()
    
    if provider_lower == "openai":
        return OpenAIProvider(model=model, api_key=api_key)
    elif provider_lower == "copilot":
        if not api_endpoint:
            raise ValueError(
                "api_endpoint is required for Copilot Business provider. "
                "Pass --llm-endpoint with your Azure OpenAI endpoint URL."
            )
        if not api_key:
            raise ValueError(
                "api_key is required for Copilot Business provider. "
                "Set OPENAI_API_KEY environment variable or pass --llm-api-key."
            )
        return CopilotBusinessProvider(
            api_endpoint=api_endpoint,
            api_key=api_key,
            model=model,
        )
    else:
        raise ValueError(f"Unsupported LLM provider: {provider_name}")


def generate_config_from_tables(
    source_ref: str,
    target_ref: str,
    output_path: str,
    intent: Optional[str] = None,
    project: Optional[str] = None,
    llm_provider: str = "openai",
    llm_model: str = "gpt-4.1-mini",
    llm_api_key: Optional[str] = None,
    llm_endpoint: Optional[str] = None,
    sample_rows: int = 5,
) -> str:
    source = TableRef.from_string(source_ref)
    target = TableRef.from_string(target_ref)
    client_project = project or source.project or target.project
    client = BigQueryClient(project=client_project)

    source_schema = client.get_table_schema(source)
    target_schema = client.get_table_schema(target)
    source_sample = client.get_table_sample(source, limit=sample_rows)
    target_sample = client.get_table_sample(target, limit=sample_rows)

    provider = _build_llm_provider(llm_provider, llm_model, llm_api_key, llm_endpoint)
    generator = LLMGenerator(provider)
    config_text = generator.generate_config(
        source=source,
        target=target,
        source_schema=source_schema,
        target_schema=target_schema,
        source_sample_rows=source_sample,
        target_sample_rows=target_sample,
        intent=intent,
    )

    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(config_text, encoding="utf-8")
    return str(output_file)


def parse_args() -> argparse.Namespace:
    """
    Parse and validate command-line arguments for the test agent.
    
    Accepted arguments:
        --config: Path to YAML or JSON config file
        --generate-config: Path to write an LLM-generated config file
        --run-generated: Run validation after generating a config file
        --interactive-config: Enter interactive mode for iterative config refinement
        --source / --target: Required when generating a config with --generate-config
        --intent: Optional user intent text to guide one-shot config generation (incompatible with --interactive-config)
        --llm-provider: LLM provider ("openai" or "copilot")
        --llm-model: Model name for the provider
        --llm-endpoint: Azure endpoint URL (required for "copilot" provider)
        --llm-api-key: Optional API key override (defaults to OPENAI_API_KEY env var)
        --sample-rows: Number of sample rows to fetch for prompt
        --report: Optional path to write JSON report output
        --project: Override Google Cloud project ID for BigQuery
        --enable-synthetic: Enable synthetic scenario generation when configured
    
    Returns:
        argparse.Namespace with parsed arguments
    """
    parser = argparse.ArgumentParser(
        description="Run BigQuery data engineering test checks from a config file."
    )
    parser.add_argument("--config", required=False, help="Path to YAML or JSON config file")
    parser.add_argument("--generate-config", required=False, help="Generate a test config via LLM and write it to the specified path")
    parser.add_argument("--run-generated", action="store_true", help="Run validation after generating a config file")
    parser.add_argument("--interactive-config", action="store_true", help="Enter interactive mode for iterative config refinement (requires --source and --target)")
    parser.add_argument("--source", required=False, help="Source BigQuery table for config generation, in dataset.table or project.dataset.table format")
    parser.add_argument("--target", required=False, help="Target BigQuery table for config generation, in dataset.table or project.dataset.table format")
    parser.add_argument("--intent", required=False, help="Optional user intent text to guide one-shot config generation (incompatible with --interactive-config)")
    parser.add_argument("--llm-provider", default="openai", help="LLM provider: 'openai' (default) or 'copilot' for GitHub Copilot Business")
    parser.add_argument("--llm-model", default="gpt-4.1-mini", help="LLM model name (e.g., gpt-4.1-mini for OpenAI, gpt-4 for Copilot)")
    parser.add_argument("--llm-endpoint", required=False, help="Azure OpenAI endpoint URL (required for 'copilot' provider, e.g., https://<resource>.openai.azure.com/)")
    parser.add_argument("--llm-api-key", required=False, help="Optional API key override (defaults to OPENAI_API_KEY environment variable)")
    parser.add_argument("--sample-rows", type=int, default=5, help="Number of sample rows to fetch for prompt generation")
    parser.add_argument("--report", required=False, help="Optional path to write JSON report output")
    parser.add_argument("--project", required=False, help="Override Google Cloud project for BigQuery client")
    parser.add_argument(
        "--credentials-path",
        required=False,
        help="Path to a Google Cloud service account JSON file for BigQuery authentication",
    )
    parser.add_argument(
        "--enable-synthetic",
        action="store_true",
        help="Enable synthetic scenario generation when configured.",
    )
    return parser.parse_args()


def interactive_config_loop(
    source_ref: str,
    target_ref: str,
    output_path: str,
    project: Optional[str] = None,
    credentials_path: Optional[str] = None,
    llm_provider: str = "openai",
    llm_model: str = "gpt-4.1-mini",
    llm_api_key: Optional[str] = None,
    llm_endpoint: Optional[str] = None,
    sample_rows: int = 5,
) -> str:
    """Run an interactive config generation loop via terminal.

    Args:
        source_ref: Source BigQuery table reference
        target_ref: Target BigQuery table reference
        output_path: Path where to write the final config YAML
        project: Optional Google Cloud project override
        llm_provider: LLM provider name ("openai" or "copilot")
        llm_model: Model name for the provider
        llm_api_key: API key override
        llm_endpoint: Azure endpoint URL (required for copilot)
        sample_rows: Number of sample rows to fetch

    Returns:
        Path to the written config file
    """
    source = TableRef.from_string(source_ref)
    target = TableRef.from_string(target_ref)
    client_project = project or source.project or target.project
    client = BigQueryClient(project=client_project, credentials_path=credentials_path)

    provider = _build_llm_provider(llm_provider, llm_model, llm_api_key, llm_endpoint)
    builder = InteractiveConfigBuilder(
        source_ref=source,
        target_ref=target,
        llm_provider=provider,
        bigquery_client=client,
        sample_rows=sample_rows,
    )

    print("\n" + "=" * 70)
    print("BigQuery Test Config Generator - Interactive Mode")
    print("=" * 70)
    print(f"Source table: {source.fully_qualified()}")
    print(f"Target table: {target.fully_qualified()}")
    print()

    # Generate initial draft
    print("Generating initial config draft...")
    draft = builder.generate_initial_draft(user_intent=None)
    print(f"\n✓ {draft['summary']}")

    # Main conversation loop
    while True:
        print("\n" + "-" * 70)
        print("Suggested refinements:")
        for i, suggestion in enumerate(draft["suggestions"], 1):
            print(f"  {i}. {suggestion}")

        print("\nOptions:")
        print("  - Type a suggestion number (1-5) to apply it")
        print("  - Type custom feedback to refine the config")
        print("  - Type 'accept' to save and finish")
        print("  - Type 'show' to display current YAML")
        print("  - Type 'quit' to exit without saving")

        user_input = input("\n> ").strip()

        if user_input.lower() == "quit":
            print("Exiting without saving.")
            raise SystemExit(0)

        if user_input.lower() == "accept":
            print("\nSaving config...")
            break

        if user_input.lower() == "show":
            print("\nCurrent config:")
            print(draft["yaml"])
            continue

        # Handle suggestion number input
        if user_input.isdigit():
            suggestion_idx = int(user_input) - 1
            if 0 <= suggestion_idx < len(draft["suggestions"]):
                feedback = f"Apply this refinement: {draft['suggestions'][suggestion_idx]}"
            else:
                print("Invalid suggestion number. Please try again.")
                continue
        else:
            feedback = user_input

        # Refine the config
        try:
            print("\nRefining config based on your feedback...")
            draft = builder.refine_config(feedback)
            print(f"✓ {draft['summary']}")
        except Exception as e:
            print(f"❌ Error refining config: {e}")
            print("Please try again with different feedback.")
            continue

    # Write the final config
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(draft["yaml"], encoding="utf-8")
    print(f"✓ Config saved to {output_file}")

    return str(output_file)


def main() -> None:
    """
    Entry point for the BigQuery test agent CLI.
    
    This function:
    1. Sets up logging to display INFO level messages with timestamps
    2. Parses command-line arguments
    3. Routes to either interactive mode, one-shot generation, or normal validation
    4. Prints the text summary of results to console
    5. Exits with status code 1 if any check failed, 0 on success
    
    Raises:
        SystemExit: With code 1 if report status is FAIL
    """
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args()

    # Handle interactive config generation
    if args.interactive_config:
        if not args.source or not args.target:
            raise SystemExit("error: --source and --target are required when --interactive-config is used")
        if not args.generate_config:
            raise SystemExit("error: --generate-config is required when --interactive-config is used")

        generated_path = interactive_config_loop(
            source_ref=args.source,
            target_ref=args.target,
            output_path=args.generate_config,
            project=args.project,
            credentials_path=args.credentials_path,
            llm_provider=args.llm_provider,
            llm_model=args.llm_model,
            llm_api_key=args.llm_api_key,
            llm_endpoint=args.llm_endpoint,
            sample_rows=args.sample_rows,
        )

        if args.run_generated:
            print("\nRunning validation on generated config...")
            report = run_test_suite(
                config_path=generated_path,
                report_path=args.report,
                project=args.project,
                enable_synthetic=args.enable_synthetic,
            )
            print(report.to_text())
            if report.status == "FAIL":
                raise SystemExit(1)
        return

    # Handle one-shot config generation
    if args.generate_config:
        if not args.source or not args.target:
            raise SystemExit("error: --source and --target are required when --generate-config is used")

        generated_path = generate_config_from_tables(
            source_ref=args.source,
            target_ref=args.target,
            output_path=args.generate_config,
            intent=args.intent,
            project=args.project,
            llm_provider=args.llm_provider,
            llm_model=args.llm_model,
            llm_api_key=args.llm_api_key,
            llm_endpoint=args.llm_endpoint,
            sample_rows=args.sample_rows,
        )
        print(f"Generated config at {generated_path}")

        if args.run_generated:
            report = run_test_suite(
                config_path=generated_path,
                report_path=args.report,
                project=args.project,
                enable_synthetic=args.enable_synthetic,
            )
        else:
            return
    else:
        if not args.config:
            raise SystemExit("error: either --config or --generate-config or --interactive-config must be provided")
        report = run_test_suite(
            config_path=args.config,
            report_path=args.report,
            project=args.project,
            enable_synthetic=args.enable_synthetic,
        )

    print(report.to_text())
    if report.status == "FAIL":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
