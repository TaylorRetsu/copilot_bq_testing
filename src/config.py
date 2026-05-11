"""
Configuration model and parsing utilities for BigQuery data engineering tests.

This module defines all dataclasses used to specify test expectations, table references,
schema definitions, mapping rules, and synthetic scenarios. It also provides functions
to load and validate configurations from YAML or JSON files.

Key responsibilities:
- Define table reference structures (project.dataset.table)
- Define test expectations (volume, schema, uniqueness, nullability, freshness, patterns)
- Define source-to-target column mapping with optional transformations
- Define synthetic test scenarios for missing edge cases
- Load, parse, and validate configuration files
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


@dataclass
class TableRef:
    """
    BigQuery table reference with optional project specification.
    
    Attributes:
        project: Optional Google Cloud project ID (inferred from client if not specified)
        dataset: BigQuery dataset name (required)
        table: BigQuery table name (required)
    """
    project: Optional[str]
    dataset: str
    table: str

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "TableRef":
        """Parse a table reference from a dictionary."""
        if not isinstance(raw, dict):
            raise ValueError("Table reference must be a mapping with project, dataset, and table")

        project = raw.get("project")
        dataset = raw.get("dataset")
        table = raw.get("table")

        if not dataset or not table:
            raise ValueError("Both dataset and table are required for table references")

        return cls(project=project, dataset=dataset, table=table)

    @classmethod
    def from_string(cls, raw: str) -> "TableRef":
        """Parse a table reference from a dot-separated string (project.dataset.table or dataset.table)."""
        parts = raw.strip().split(".")
        if len(parts) == 3:
            return cls(project=parts[0], dataset=parts[1], table=parts[2])
        if len(parts) == 2:
            return cls(project=None, dataset=parts[0], table=parts[1])
        raise ValueError("Table specification must be either project.dataset.table or dataset.table")

    def fully_qualified(self) -> str:
        """Return the fully qualified table name for use in BigQuery queries."""
        if self.project:
            return f"{self.project}.{self.dataset}.{self.table}"
        return f"{self.dataset}.{self.table}"


@dataclass
class ExpectedColumn:
    """Schema column specification for validation."""
    name: str
    type: str
    mode: str = "NULLABLE"  # NULLABLE, REQUIRED, or REPEATED
    position: Optional[int] = None


@dataclass
class MappingColumn:
    """Source-to-target column mapping with optional transformation."""
    source: str
    target: str
    transform: Optional[str] = None  # e.g., "CAST(source AS INT64)", "UPPER(source)", etc.


@dataclass
class MappingSpec:
    """Complete source-to-target mapping specification."""
    keys: List[MappingColumn] = field(default_factory=list)  # Join/match keys
    columns: List[MappingColumn] = field(default_factory=list)  # Data column mappings


@dataclass
class VolumeExpectation:
    """Row count expectations for data volume validation."""
    expected_row_count: Optional[int] = None  # Exact match
    min_rows: Optional[int] = None  # Minimum threshold
    max_rows: Optional[int] = None  # Maximum threshold


@dataclass
class SyntheticScenario:
    """Definition for a synthetic test scenario to be generated if it doesn't exist."""
    name: str  # Scenario identifier
    filter: str  # WHERE clause to check existence (e.g., "status = 'ERROR'")
    values: Dict[str, Any] = field(default_factory=dict)  # Row values to insert
    count: int = 1  # Number of rows to insert


@dataclass
class FreshnessExpectation:
    """Data freshness check specification."""
    timestamp_column: str  # Column containing timestamps
    max_age_days: Optional[int] = None  # Maximum age allowed


@dataclass
class UniquenessExpectation:
    """Uniqueness check specification."""
    columns: List[str] = field(default_factory=list)  # Columns that should be unique


@dataclass
class NullExpectation:
    """Null value check specification."""
    columns: List[str] = field(default_factory=list)  # Required columns (must not be NULL)


@dataclass
class PatternExpectation:
    """Regex pattern validation specification."""
    column: str
    regex: str


@dataclass
class TestConfig:
    """
    Complete test configuration combining all check specifications.
    
    This is the root configuration object loaded from YAML/JSON files.
    """
    source: TableRef  # Source table for ETL/comparison
    target: TableRef  # Target table for validation
    schema: List[ExpectedColumn] = field(default_factory=list)
    mapping: MappingSpec = field(default_factory=MappingSpec)
    volume: VolumeExpectation = field(default_factory=VolumeExpectation)
    synthetic_scenarios: List[SyntheticScenario] = field(default_factory=list)
    freshness: Optional[FreshnessExpectation] = None
    uniqueness: Optional[UniquenessExpectation] = None
    nullability: Optional[NullExpectation] = None
    patterns: List[PatternExpectation] = field(default_factory=list)

    def validate(self) -> None:
        """Validate configuration consistency and required fields."""
        if not self.source:
            raise ValueError("Source table definition is required")
        if not self.target:
            raise ValueError("Target table definition is required")
        if self.volume.expected_row_count is not None and self.volume.expected_row_count < 0:
            raise ValueError("expected_row_count must be non-negative")
        for scenario in self.synthetic_scenarios:
            if not scenario.name or not scenario.filter:
                raise ValueError("Synthetic scenarios must provide a name and a filter")


def _parse_mapping(raw: Any) -> MappingSpec:
    """Parse source-to-target column mapping specification from config."""
    if raw is None:
        return MappingSpec()
    if not isinstance(raw, dict):
        raise ValueError("mapping section must be a mapping")

    def load_columns(items: Any) -> List[MappingColumn]:
        """Helper to parse a list of column mapping entries."""
        if not items:
            return []
        if not isinstance(items, list):
            raise ValueError("mapping columns must be a list")
        columns = []
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("mapping entry must be a mapping")
            columns.append(
                MappingColumn(
                    source=item["source"],
                    target=item["target"],
                    transform=item.get("transform"),
                )
            )
        return columns

    keys = load_columns(raw.get("keys"))
    columns = load_columns(raw.get("columns"))
    return MappingSpec(keys=keys, columns=columns)


def _parse_schema(raw: Any) -> List[ExpectedColumn]:
    """Parse expected schema definition from config."""
    if not raw:
        return []
    if not isinstance(raw, list):
        raise ValueError("schema.columns must be a list")
    result: List[ExpectedColumn] = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("Expected schema column entry to be a mapping")
        result.append(
            ExpectedColumn(
                name=item["name"],
                type=item["type"],
                mode=item.get("mode", "NULLABLE"),
                position=item.get("position"),
            )
        )
    return result


def _parse_synthetic_scenarios(raw: Any) -> List[SyntheticScenario]:
    """Parse synthetic test scenario definitions from config."""
    if not raw:
        return []
    if not isinstance(raw, list):
        raise ValueError("synthetic_scenarios must be a list")
    scenarios: List[SyntheticScenario] = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("Each synthetic scenario must be a mapping")
        scenarios.append(
            SyntheticScenario(
                name=item["name"],
                filter=item["filter"],
                values=item.get("values", {}),
                count=item.get("count", 1),
            )
        )
    return scenarios


def _parse_freshness(raw: Any) -> Optional[FreshnessExpectation]:
    """Parse freshness check specification from config."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("freshness must be a mapping")
    return FreshnessExpectation(
        timestamp_column=raw["timestamp_column"],
        max_age_days=raw.get("max_age_days"),
    )


def _parse_uniqueness(raw: Any) -> Optional[UniquenessExpectation]:
    """Parse uniqueness check specification from config."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("uniqueness must be a mapping")
    return UniquenessExpectation(columns=raw.get("columns", []))


def _parse_nullability(raw: Any) -> Optional[NullExpectation]:
    """Parse nullability check specification from config."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("nullability must be a mapping")
    return NullExpectation(columns=raw.get("columns", []))


def _parse_patterns(raw: Any) -> List[PatternExpectation]:
    """Parse pattern/regex validation specifications from config."""
    if not raw:
        return []
    if not isinstance(raw, list):
        raise ValueError("patterns must be a list")
    patterns: List[PatternExpectation] = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("Each pattern expectation must be a mapping")
        patterns.append(PatternExpectation(column=item["column"], regex=item["regex"]))
    return patterns


def load_config_data(raw_config: Dict[str, Any]) -> TestConfig:
    """Parse and validate a configuration dictionary loaded from YAML or JSON."""
    source_raw = raw_config.get("source")
    target_raw = raw_config.get("target")
    if source_raw is None or target_raw is None:
        raise ValueError("Config must include both source and target table definitions")

    source = TableRef.from_dict(source_raw) if isinstance(source_raw, dict) else TableRef.from_string(str(source_raw))
    target = TableRef.from_dict(target_raw) if isinstance(target_raw, dict) else TableRef.from_string(str(target_raw))

    schema_raw = raw_config.get("schema", {}).get("columns") if raw_config.get("schema") else []
    schema = _parse_schema(schema_raw)
    mapping = _parse_mapping(raw_config.get("mapping"))

    volume_raw = raw_config.get("volume", {})
    volume = VolumeExpectation(
        expected_row_count=volume_raw.get("expected_row_count"),
        min_rows=volume_raw.get("min_rows"),
        max_rows=volume_raw.get("max_rows"),
    )

    config = TestConfig(
        source=source,
        target=target,
        schema=schema,
        mapping=mapping,
        volume=volume,
        synthetic_scenarios=_parse_synthetic_scenarios(raw_config.get("synthetic_scenarios")),
        freshness=_parse_freshness(raw_config.get("freshness")),
        uniqueness=_parse_uniqueness(raw_config.get("uniqueness")),
        nullability=_parse_nullability(raw_config.get("nullability")),
        patterns=_parse_patterns(raw_config.get("patterns")),
    )
    config.validate()
    return config


def load_config(path: str) -> TestConfig:
    """
    Load and parse a test configuration from a YAML or JSON file.
    
    Supports both .yaml/.yml and .json file formats. The config file must contain:
    - source: Source table reference
    - target: Target table reference
    - And optional: schema, mapping, volume, freshness, uniqueness, nullability, patterns, synthetic_scenarios
    
    Args:
        path: File path to the configuration file
    
    Returns:
        Fully parsed and validated TestConfig object
    
    Raises:
        FileNotFoundError: If config file does not exist
        ValueError: If config format is unsupported or required fields are missing
        yaml.YAMLError or json.JSONDecodeError: If file cannot be parsed
    """
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    # Parse based on file extension
    raw_config: Dict[str, Any]
    if config_path.suffix.lower() in {".yaml", ".yml"}:
        with config_path.open("r", encoding="utf-8") as handle:
            raw_config = yaml.safe_load(handle) or {}
    elif config_path.suffix.lower() == ".json":
        with config_path.open("r", encoding="utf-8") as handle:
            raw_config = json.load(handle)
    else:
        raise ValueError("Unsupported config format. Use .yaml, .yml, or .json")

    return load_config_data(raw_config)
