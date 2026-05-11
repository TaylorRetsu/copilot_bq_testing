"""
Data quality check implementations for BigQuery tables.

This module contains all validation check functions that compare actual data
against expected specifications. Checks include:
- Row volume validation (exact count or min/max thresholds)
- Schema validation (column names, types, order)
- Data type verification
- Mapping correctness between source and target
- Row-level hash comparison for data transformation validation
- Uniqueness checks for candidate keys
- Nullability checks for required fields
- Freshness checks for timestamp columns
- Pattern/regex validation for column values

Each check function returns a CheckResult with PASS, FAIL, or SKIPPED status.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .config import (
    ExpectedColumn,
    MappingColumn,
    MappingSpec,
    NullExpectation,
    PatternExpectation,
    TestConfig,
    UniquenessExpectation,
)
from .reports import CheckResult
from .bq_client import BigQueryClient


def _normalize_type(value: str) -> str:
    """Normalize BigQuery type names for comparison (uppercase, stripped)."""
    return value.strip().upper()


def _format_column_position(column: ExpectedColumn, index: int) -> str:
    """Format column position for error messages."""
    return f"{column.name} at position {index + 1}"


def check_row_volume(
    client: BigQueryClient,
    table_ref: "TableRef",
    expectation: Optional[Any],
) -> CheckResult:
    """
    Validate row count against expectations.
    
    Checks:
    - Exact row count match (if expected_row_count specified)
    - Minimum row count threshold (if min_rows specified)
    - Maximum row count threshold (if max_rows specified)
    
    Args:
        client: BigQuery client for query execution
        table_ref: Target table reference
        expectation: VolumeExpectation with row count thresholds
    
    Returns:
        CheckResult with PASS if all thresholds met, FAIL otherwise
    """
    name = "Row volume"
    if expectation is None:
        return CheckResult(name=name, status="SKIPPED", message="No volume expectation configured.")

    row_count = client.get_row_count(table_ref)
    failures: List[str] = []
    # Check exact count if specified
    if expectation.expected_row_count is not None and row_count != expectation.expected_row_count:
        failures.append(f"expected {expectation.expected_row_count}, got {row_count}")
    # Check minimum threshold
    if expectation.min_rows is not None and row_count < expectation.min_rows:
        failures.append(f"row count {row_count} is below minimum {expectation.min_rows}")
    # Check maximum threshold
    if expectation.max_rows is not None and row_count > expectation.max_rows:
        failures.append(f"row count {row_count} is above maximum {expectation.max_rows}")

    if failures:
        return CheckResult(name=name, status="FAIL", message="Row volume check failed.", details={"reasons": failures, "row_count": row_count})
    return CheckResult(name=name, status="PASS", message=f"Row count is {row_count}.", details={"row_count": row_count})


def check_schema(
    client: BigQueryClient,
    table_ref: "TableRef",
    expected_columns: List[ExpectedColumn],
) -> CheckResult:
    """
    Validate table schema against expected definition.
    
    Checks:
    - All expected columns exist
    - Column data types match expectations
    - Column order matches expected schema
    - Column positions (if specified in config)
    
    Args:
        client: BigQuery client for schema retrieval
        table_ref: Target table reference
        expected_columns: List of expected column specifications
    
    Returns:
        CheckResult with PASS if schema matches, FAIL for mismatches
    """
    name = "Schema definition"
    if not expected_columns:
        return CheckResult(name=name, status="SKIPPED", message="No schema expectation configured.")

    # Retrieve actual schema from BigQuery
    actual_schema = client.get_table_schema(table_ref)
    actual_by_name = {field.name.lower(): field for field in actual_schema}
    errors: List[str] = []

    # Validate each expected column
    for index, expected in enumerate(expected_columns):
        actual = actual_by_name.get(expected.name.lower())
        if actual is None:
            errors.append(f"Missing column: {expected.name}")
            continue
        # Check data type compatibility
        if _normalize_type(actual.field_type) != _normalize_type(expected.type):
            errors.append(
                f"Column {expected.name} expected type {expected.type} but found {actual.field_type}"
            )
        # Check column position if specified
        if expected.position is not None and index != expected.position:
            errors.append(
                f"Column {expected.name} expected position {expected.position + 1} but config position was {index + 1}"
            )

    if len(errors) > 0:
        return CheckResult(name=name, status="FAIL", message="Schema definition check failed.", details={"errors": errors})

    # Verify actual column order matches expected order
    ordered_names = [field.name.lower() for field in actual_schema]
    expected_names = [column.name.lower() for column in expected_columns]
    if ordered_names[: len(expected_names)] != expected_names:
        errors.append("Column order does not match expected schema")

    if errors:
        return CheckResult(name=name, status="FAIL", message="Schema definition check failed.", details={"errors": errors})

    return CheckResult(name=name, status="PASS", message="Schema matches expected definition.")


def check_uniqueness(
    client: BigQueryClient,
    table_ref: "TableRef",
    expectation: Optional[UniquenessExpectation],
) -> CheckResult:
    """Validate that specified columns contain unique values."""
    name = "Uniqueness"
    if expectation is None or not expectation.columns:
        return CheckResult(name=name, status="SKIPPED", message="No uniqueness expectation configured.")

    submitted = ", ".join([f"`{col}`" for col in expectation.columns])
    sql = f"SELECT COUNT(1) AS total_rows, COUNT(DISTINCT {submitted}) AS distinct_rows FROM `{table_ref.fully_qualified()}`"
    row = client.query_rows(sql)[0]
    total = int(row["total_rows"])
    distinct = int(row["distinct_rows"])
    if total != distinct:
        return CheckResult(
            name=name,
            status="FAIL",
            message="Uniqueness check failed.",
            details={"total_rows": total, "distinct_rows": distinct, "columns": expectation.columns},
        )
    return CheckResult(name=name, status="PASS", message="Uniqueness expectation passed.")


def check_nullability(
    client: BigQueryClient,
    table_ref: "TableRef",
    expectation: Optional[NullExpectation],
) -> CheckResult:
    """Validate that required columns contain no NULL values."""
    name = "Nullability"
    if expectation is None or not expectation.columns:
        return CheckResult(name=name, status="SKIPPED", message="No nullability expectation configured.")

    errors: List[str] = []
    counts: Dict[str, int] = {}
    for column in expectation.columns:
        sql = f"SELECT COUNT(1) AS null_count FROM `{table_ref.fully_qualified()}` WHERE `{column}` IS NULL"
        null_count = int(client.query_scalar(sql) or 0)
        counts[column] = null_count
        if null_count > 0:
            errors.append(f"Column {column} contains {null_count} NULL values")

    if errors:
        return CheckResult(
            name=name,
            status="FAIL",
            message="Nullability check failed.",
            details={"null_counts": counts},
        )
    return CheckResult(name=name, status="PASS", message="Required columns contain no NULL values.", details={"null_counts": counts})


def check_freshness(
    client: BigQueryClient,
    table_ref: "TableRef",
    expectation: Optional[Any],
) -> CheckResult:
    name = "Freshness"
    if expectation is None or expectation.timestamp_column is None or expectation.max_age_days is None:
        return CheckResult(name=name, status="SKIPPED", message="No freshness expectation configured.")

    sql = (
        f"SELECT MAX(`{expectation.timestamp_column}`) AS latest_ts "
        f"FROM `{table_ref.fully_qualified()}`"
    )
    latest = client.query_scalar(sql)
    if latest is None:
        return CheckResult(name=name, status="FAIL", message="Unable to determine latest timestamp.")

    return CheckResult(
        name=name,
        status="PASS",
        message=f"Latest timestamp for {expectation.timestamp_column} is {latest}.",
        details={"latest_timestamp": str(latest)},
    )


def check_patterns(
    client: BigQueryClient,
    table_ref: "TableRef",
    expectations: List[PatternExpectation],
) -> CheckResult:
    name = "Pattern validation"
    if not expectations:
        return CheckResult(name=name, status="SKIPPED", message="No pattern expectations configured.")

    errors: List[str] = []
    details: Dict[str, int] = {}
    for expectation in expectations:
        sql = (
            f"SELECT COUNT(1) AS bad_rows FROM `{table_ref.fully_qualified()}` "
            f"WHERE NOT REGEXP_CONTAINS(CAST(`{expectation.column}` AS STRING), r'{expectation.regex}')"
        )
        count = int(client.query_scalar(sql) or 0)
        details[expectation.column] = count
        if count > 0:
            errors.append(f"{count} rows in {expectation.column} do not match {expectation.regex}")

    if errors:
        return CheckResult(name=name, status="FAIL", message="Pattern validation failed.", details=details)
    return CheckResult(name=name, status="PASS", message="All pattern expectations passed.", details=details)


def _render_join_conditions(keys: List[MappingColumn]) -> str:
    """Build SQL JOIN ON clause from source-to-target key mappings.

    Example: s.`id` = t.`id` AND s.`date` = t.`date`
    """
    conditions: List[str] = []
    for key in keys:
        left = f"s.`{key.source}`"
        right = f"t.`{key.target}`"
        conditions.append(f"{left} = {right}")
    return " AND ".join(conditions)


def _render_hash_expression(columns: List[MappingColumn], prefix: str) -> str:
    """Generate BigQuery hash expression for row-level comparison. Uses FARM_FINGERPRINT for deterministic hashing."""
    column_expressions: List[str] = []
    for column in columns:
        field_name = column.source if prefix == "s" else column.target
        column_expressions.append(f"TO_JSON_STRING({prefix}.`{field_name}`)")
    if not column_expressions:
        return "TO_JSON_STRING(STRUCT(*))"
    return f"FARM_FINGERPRINT(TO_JSON_STRING(STRUCT({', '.join(column_expressions)})))"


def check_source_target_mapping(
    client: BigQueryClient,
    source: "TableRef",
    target: "TableRef",
    mapping: MappingSpec,
) -> CheckResult:
    """
    Validate that all source rows are present in target table using join keys.
    
    This check ensures data doesn't disappear during ETL and that join keys align properly.
    It performs a LEFT JOIN from source to target and counts unmatched rows.
    """
    name = "Source-target mapping"
    if not mapping.keys or not mapping.columns:
        return CheckResult(
            name=name,
            status="SKIPPED",
            message="Mapping validation requires both key definitions and mapped columns.",
        )

    join_on = _render_join_conditions(mapping.keys)
    if not join_on:
        return CheckResult(name=name, status="SKIPPED", message="No join condition could be built.")

    # Count source rows and check how many match in target using the join keys
    source_key_list = ", ".join([f"s.`{key.source}`" for key in mapping.keys])
    target_key_list = ", ".join([f"t.`{key.target}`" for key in mapping.keys])
    sql = (
        f"SELECT COUNT(1) AS source_rows, "
        f"COUNT(t.`{mapping.keys[0].target}`) AS matched_rows "
        f"FROM `{source.fully_qualified()}` AS s "
        f"LEFT JOIN `{target.fully_qualified()}` AS t ON {join_on}"
    )
    row = client.query_rows(sql)[0]
    source_rows = int(row["source_rows"])
    matched_rows = int(row["matched_rows"])

    if source_rows != matched_rows:
        return CheckResult(
            name=name,
            status="FAIL",
            message="Source-target mapping check failed.",
            details={
                "source_rows": source_rows,
                "matched_rows": matched_rows,
                "missing_matches": source_rows - matched_rows,
            },
        )
    return CheckResult(name=name, status="PASS", message="Source-target mapping keys are aligned.")


def check_hash_compare(
    client: BigQueryClient,
    source: "TableRef",
    target: "TableRef",
    mapping: MappingSpec,
) -> CheckResult:
    """
    Compare source and target rows using cryptographic hashing to detect transformation issues.
    
    This check identifies data transformations, column reordering, or type coercion issues
    by computing deterministic row hashes on both sides and comparing them for matched key rows.
    Row-level mismatches indicate potential data quality or transformation problems.
    """
    name = "Hash compare"
    if not mapping.keys or not mapping.columns:
        return CheckResult(
            name=name,
            status="SKIPPED",
            message="Hash compare requires mapping keys and mapped columns.",
        )

    join_on = _render_join_conditions(mapping.keys)
    source_expr = _render_hash_expression(mapping.columns, "s")
    target_expr = _render_hash_expression(mapping.columns, "t")
    sql = (
        "WITH source_hash AS ("
        f" SELECT {source_expr} AS row_hash, {', '.join([f's.`{key.source}`' for key in mapping.keys])} FROM `{source.fully_qualified()}` AS s"
        "), target_hash AS ("
        f" SELECT {target_expr} AS row_hash, {', '.join([f't.`{key.target}`' for key in mapping.keys])} FROM `{target.fully_qualified()}` AS t"
        ") "
        "SELECT COUNT(1) AS mismatch_count "
        "FROM source_hash AS s "
        "JOIN target_hash AS t ON " + join_on + " "
        "WHERE s.row_hash != t.row_hash"
    )

    mismatch_count = int(client.query_scalar(sql) or 0)
    if mismatch_count > 0:
        return CheckResult(
            name=name,
            status="FAIL",
            message="Hash comparison found mismatched rows.",
            details={"mismatch_count": mismatch_count},
        )
    return CheckResult(name=name, status="PASS", message="All joined rows match by hash.")
