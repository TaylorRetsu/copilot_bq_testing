"""
BigQuery Data Engineering Testing Agent package.

This package provides a metadata-driven framework for validating BigQuery tables and datasets
through configurable data quality checks including volume validation, schema verification,
data mapping validation, and synthetic scenario generation.

Key modules:
- agent: Orchestration engine and CLI entry point for running test suites
- config: Configuration model and YAML/JSON parser for test specifications
- bq_client: BigQuery client wrapper for common operations
- checks: Data quality check implementations for all validation types
- reports: Test result reporting and JSON/text output generation
- synthetic_data: Synthetic test data generation for edge case coverage

Usage:
    python -m src.main --config config.yml --report output.json
"""

__all__ = ["agent", "bq_client", "config", "checks", "reports", "synthetic_data"]
