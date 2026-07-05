# BigQuery Data Engineering Testing Agent

A metadata-driven automated testing framework for Google BigQuery data validation and quality assurance. This tool enables data engineering teams to define comprehensive test suites using configuration files and validate data pipelines at scale.

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Configuration Guide](#configuration-guide)
- [Capabilities](#capabilities)
- [Example Usage](#example-usage)

## Overview

This testing agent automates the validation of BigQuery tables by:
- Comparing actual data against expected specifications
- Detecting schema drift and data quality issues
- Validating source-to-target transformations in ETL pipelines
- Generating synthetic test scenarios for edge case coverage
- Producing structured test reports for CI/CD integration

### Why Use This Tool?

**Manual Testing Challenges:**
- Error-prone and time-consuming
- Difficult to maintain across multiple environments
- Hard to repeat consistently

**Solution:**
- **Configuration-Driven**: Define tests once in YAML/JSON, run anytime
- **Comprehensive**: Validates volumes, schemas, mappings, patterns, and data freshness
- **Scalable**: Works with tables of any size using efficient BigQuery queries
- **CI/CD Ready**: Generates structured JSON reports for automation pipelines

## Key Features

### Data Quality Checks

| Check | Purpose | Configuration |
|-------|---------|---|
| **Row Volume** | Validate exact row counts or thresholds | `expected_row_count`, `min_rows`, `max_rows` |
| **Schema** | Verify column names, types, and order | `schema.columns` with name, type, position |
| **Mapping** | Ensure source-to-target alignment | `mapping.keys` for join conditions, `mapping.columns` |
| **Uniqueness** | Detect duplicate key violations | `uniqueness.columns` |
| **Nullability** | Check for unexpected NULL values | `nullability.columns` |
| **Freshness** | Validate data recency | `freshness.timestamp_column`, `max_age_days` |
| **Pattern** | Verify column values match regex | `patterns[].column`, `patterns[].regex` |
| **Hash Compare** | Detect row-level data mismatches | Automatic when mapping defined |
| **Synthetic Scenarios** | Generate missing edge cases | `synthetic_scenarios` with filter and values |

### LLM Config Generation
- Generate a valid test configuration from source/target metadata and optional user intent
- Use `--generate-config`, `--source`, `--target`, and optional `--intent`
- The generated config is validated with the existing config parser before being saved

### Interactive LLM Config Generation
- **VS Code Copilot Chat Integration**: Use the BigQuery Testing Agent directly in VS Code Copilot Chat
- **Conversational Refinement**: Generate initial configs and refine them through natural language feedback
- **Multiple LLM Providers**: Support for OpenAI and GitHub Copilot Business
- **Agent File**: `.agent.md` defines the interactive capabilities for Copilot Chat

#### Using Interactive Mode

1. **Start VS Code** and open Copilot Chat
2. **Select the BigQuery Testing Agent** from available agents
3. **Generate Initial Config**:
   ```
   Generate a config for source: my_dataset.source_table, target: my_dataset.target_table
   ```
4. **Refine Configuration**:
   ```
   Add uniqueness checks for customer_id and email validation
   ```
5. **Save Final Config**:
   ```
   Save this configuration to config.yml
   ```

#### CLI Interactive Mode

```bash
# Start interactive config generation
python -m src.main --interactive-config --source dataset.source_table --target dataset.target_table

# With specific LLM provider
python -m src.main --interactive-config --source dataset.source_table --target dataset.target_table --llm-provider copilot --llm-api-key YOUR_KEY --llm-api-endpoint YOUR_ENDPOINT
```

### Output Formats

- **JSON Report**: Machine-readable results for automation
- **Text Summary**: Human-readable console output
- **Detailed Results**: Check-level pass/fail with diagnostic details

## Project Structure

```
Testing/
├── README.md                    # This file
├── RUNBOOK.md                   # Detailed operation guide
├── requirements.txt             # Python dependencies
├── .agent.md                    # VS Code Copilot Chat agent definition
├── prime_generator.py           # Utility: multiprocessing prime number generator
├── src/
│   ├── __init__.py             # Package initialization
│   ├── main.py                 # CLI entry point
│   ├── agent.py                # Test orchestration engine
│   ├── config.py               # Configuration parsing and schema
│   ├── bq_client.py            # BigQuery API wrapper
│   ├── checks.py               # Data quality check implementations
│   ├── reports.py              # Result aggregation and reporting
│   ├── synthetic_data.py       # Synthetic data generation
│   ├── llm_generator.py        # LLM-based test config generation
│   ├── interactive_config.py   # Interactive config conversation engine
│   └── agent_handler.py        # VS Code Copilot Chat bridge functions
└── tests/
    ├── test_checks.py          # Unit tests for validation logic
    ├── test_config.py          # Configuration parser tests
    ├── test_llm_generator.py   # LLM config generation tests
    ├── test_interactive_config.py # Interactive config tests
    ├── test_agent_handler.py   # Agent handler tests
    └── test_integration.py      # End-to-end integration tests
```

### Module Responsibilities

- **agent.py**: Orchestrates the complete test suite, coordinates all checks and report generation
- **config.py**: Parses YAML/JSON configs into typed Python objects with validation
- **bq_client.py**: Wrapper around Google Cloud BigQuery client for common operations
- **checks.py**: Implements all 9 data quality check functions
- **reports.py**: Aggregates check results into JSON and text reports
- **synthetic_data.py**: Generates synthetic test data for missing edge case scenarios
- **llm_generator.py**: LLM provider implementations for config generation
- **interactive_config.py**: Multi-turn conversation engine for config refinement
- **agent_handler.py**: Bridge functions for VS Code Copilot Chat integration

## Installation

### Prerequisites

- Python 3.8 or higher
- Google Cloud credentials with BigQuery access
- pip or similar package manager
- LLM API access for config generation:
  - `OPENAI_API_KEY` for OpenAI provider
  - `AZURE_OPENAI_API_KEY` and `AZURE_OPENAI_ENDPOINT` for GitHub Copilot Business

### Step-by-Step Setup

1. **Clone or download the repository**
   ```bash
   cd Sky_Initiatives/Testing
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```
   
   Required packages:
   - `google-cloud-bigquery>=3.0.0` - BigQuery client library
   - `pyyaml>=6.0` - YAML configuration parsing
   - `faker>=18.0` - Synthetic data generation (optional)
   - `pytest>=8.0` - Testing framework
   - `openai>=0.28.0` - OpenAI LLM provider support
   - `azure-openai>=1.0.0` - GitHub Copilot Business support

3. **Configure Google Cloud credentials**
   ```bash
   # Option A: Service account (recommended for automation)
   export GOOGLE_APPLICATION_CREDENTIALS="/path/to/service-account-key.json"

   # Option B: User credentials (interactive)
   gcloud auth application-default login
   ```

   The workspace also supports explicit service account JSON path in CLI mode:
   ```bash
   python -m src.main --project my-project --credentials-path /path/to/service-account-key.json --config config.yml
   ```

4. **Verify installation**
   ```bash
   python -m src.main --help
   ```

## Quick Start

### 1. Create a Configuration File

Save as `config.yml`:

```yaml
source:
  dataset: raw_data
  table: customers_raw

target:
  dataset: processed_data
  table: customers

schema:
  columns:
    - name: customer_id
      type: INT64
      position: 0
    - name: email
      type: STRING
      position: 1
    - name: created_at
      type: TIMESTAMP
      position: 2

volume:
  expected_row_count: 50000

uniqueness:
  columns: [customer_id]

nullability:
  columns: [customer_id, email]

freshness:
  timestamp_column: created_at
  max_age_days: 1

patterns:
  - column: email
    regex: '^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
```

### 2. Run the Tests

```bash
# Basic test run with console output
python -m src.main --config config.yml

# Generate JSON report for processing
python -m src.main --config config.yml --report report.json

# Override project ID if needed
python -m src.main --config config.yml --project my-project --report report.json
```

### 3. Generate a Config with LLM
```bash
python -m src.main \
  --generate-config generated_config.yml \
  --source raw_data.customers_raw \
  --target processed_data.customers \
  --intent "Create a validation config for ETL data quality checks"
```

### 4. Run Generated Config
```bash
python -m src.main \
  --generate-config generated_config.yml \
  --run-generated \
  --source raw_data.customers_raw \
  --target processed_data.customers \
  --intent "Create a validation config for ETL data quality checks" \
  --report report.json
```

### 5. Review Results

**Console Output:**
```
Overall status: PASS
-
Row volume: PASS
  Row count is 50000.
-
Schema definition: PASS
  Schema matches expected definition.
-
Uniqueness: PASS
  Uniqueness expectation passed.
```

**JSON Report (`report.json`):**
```json
{
  "status": "PASS",
  "results": [
    {
      "name": "Row volume",
      "status": "PASS",
      "message": "Row count is 50000.",
      "details": {
        "row_count": 50000
      }
    }
  ]
}
```

## Configuration Guide

### Required Fields

```yaml
source: <table_ref>  # Source table for comparison
target: <table_ref>  # Target table for validation
```

### Table Reference Formats

```yaml
# Option 1: String format (project is inferred or required)
source: "my_dataset.my_table"
source: "my-project.my_dataset.my_table"

# Option 2: Dictionary format
source:
  project: my-project
  dataset: my_dataset
  table: my_table

# Option 3: Without project (uses client default)
source:
  dataset: my_dataset
  table: my_table
```

### Optional Check Configurations

#### Schema Validation
```yaml
schema:
  columns:
    - name: id
      type: INT64
      mode: REQUIRED        # or NULLABLE, REPEATED
      position: 0           # 0-indexed column order
    - name: status
      type: STRING
```

#### Row Volume
```yaml
volume:
  expected_row_count: 1000000    # Exact match
  min_rows: 500000               # Minimum threshold
  max_rows: 2000000              # Maximum threshold
```

#### Source-to-Target Mapping
```yaml
mapping:
  keys:                    # Join/match conditions
    - source: src_id
      target: tgt_id
  columns:                 # Data column mappings
    - source: src_name
      target: tgt_name
      transform: "UPPER({source})"    # Optional SQL transformation
    - source: src_amount
      target: tgt_amount
```

#### Data Quality Checks
```yaml
uniqueness:
  columns: [user_id]                    # Duplicate detection

nullability:
  columns: [user_id, email]             # Required fields

freshness:
  timestamp_column: loaded_at
  max_age_days: 1                       # Must be within 1 day

patterns:
  - column: email
    regex: '^[a-zA-Z0-9._%+-]+@'        # Email pattern
  - column: phone
    regex: '^[0-9]{10}$'                 # 10-digit phone
```

#### Synthetic Scenarios
```yaml
synthetic_scenarios:
  - name: "Error status record"
    filter: "status = 'ERROR'"           # Check condition
    values:                               # Row to insert if missing
      id: 9999
      status: 'ERROR'
      created_at: CURRENT_TIMESTAMP()
    count: 1                              # Number of copies

  - name: "NULL email edge case"
    filter: "email IS NULL"
    values:
      id: 9998
      email: null
```

## Capabilities

### 1. Automated Data Quality Checks
Validate 9 different data quality aspects simultaneously:
- Volume consistency
- Schema matching
- Data mapping integrity
- Uniqueness constraints
- Required field completeness
- Data recency
- Format compliance
- Row-level correctness
- Edge case coverage

### 2. Configuration-Driven Testing
Define all tests in human-readable YAML/JSON files:
- No code changes needed to modify tests
- Version control friendly for audit trails
- Environment-specific configs (dev, staging, prod)
- Easy to understand for non-technical stakeholders

### 3. CI/CD Integration
Output structured reports for automation:
- JSON reports for machine parsing
- Exit codes (0 for success, 1 for failure)
- Detailed diagnostic information for troubleshooting
- Compatible with Jenkins, GitHub Actions, Cloud Build, etc.

### 4. Synthetic Data Generation
Automatically create missing edge cases:
- Filters define when scenarios are missing
- Insert synthetic data automatically
- Track what was generated vs. skipped
- Support multiple rows per scenario

### 5. Row-Level Validation
Detect transformation issues with cryptographic hashing:
- Compare source and target row content
- Identify data corruption or incorrect mappings
- Works on fully transformed datasets

## Example Usage

### Example 1: Simple Volume Check

**Scenario**: Validate that a daily snapshot has at least some data

```yaml
source:
  dataset: staging
  table: customer_snapshot

target:
  dataset: analytics
  table: customer_dashboard

volume:
  min_rows: 100        # Must have at least 100 rows
  max_rows: 1000000    # Sanity check: not more than 1M
```

**Run**:
```bash
python -m src.main --config customer_volume.yml --report output.json
```

### Example 2: ETL Pipeline Validation

**Scenario**: Validate data transformation pipeline from raw to processed

```yaml
source:
  project: raw-data-project
  dataset: raw_layer
  table: transactions

target:
  project: analytics-project
  dataset: processed_layer
  table: transactions_processed

schema:
  columns:
    - name: transaction_id
      type: INT64
    - name: amount
      type: FLOAT64
    - name: currency
      type: STRING
    - name: processed_at
      type: TIMESTAMP

mapping:
  keys:
    - source: transaction_id
      target: transaction_id
  columns:
    - source: amount
      target: amount
    - source: currency
      target: currency

uniqueness:
  columns: [transaction_id]

nullability:
  columns: [transaction_id, amount]

freshness:
  timestamp_column: processed_at
  max_age_days: 0       # Must be loaded today

patterns:
  - column: currency
    regex: '^[A-Z]{3}$'  # ISO currency codes
```

### Example 3: Edge Case Coverage

**Scenario**: Ensure synthetic test data exists for validation

```yaml
target:
  dataset: test_data
  table: orders

synthetic_scenarios:
  - name: "Cancelled order"
    filter: "status = 'CANCELLED'"
    values:
      order_id: 999001
      customer_id: 1
      status: "CANCELLED"
      amount: 100.00
    count: 1

  - name: "High-value order"
    filter: "amount > 50000"
    values:
      order_id: 999002
      customer_id: 2
      status: "PENDING"
      amount: 75000.00
    count: 1
```

## See Also

- [RUNBOOK.md](RUNBOOK.md) - Detailed operation guide with step-by-step examples
- [tests/](tests/) - Test suite for validating the framework itself
- [requirements.txt](requirements.txt) - Complete dependency list
- [Google Cloud BigQuery Docs](https://cloud.google.com/bigquery/docs)

```yaml
source:
  project: my-gcp-project
  dataset: raw_data
  table: source_table

target:
  project: my-gcp-project
  dataset: analytics
  table: target_table

schema:
  columns:
    - name: id
      type: STRING
      mode: REQUIRED
    - name: email
      type: STRING
      mode: NULLABLE
    - name: created_at
      type: TIMESTAMP
      mode: NULLABLE

mapping:
  keys:
    - source: id
      target: id
  columns:
    - source: email
      target: email
    - source: created_at
      target: created_at

volume:
  min_rows: 1000
  max_rows: 100000

uniqueness:
  columns:
    - id

nullability:
  columns:
    - id

freshness:
  timestamp_column: created_at
  max_age_days: 7

patterns:
  - column: email
    regex: '^[^@\s]+@[^@\s]+\.[^@\s]+$'

synthetic_scenarios:
  - name: missing_email_example
    filter: "email IS NULL"
    values:
      id: "SYNTH-0001"
      email: "unknown@example.com"
      created_at: "2025-01-01 00:00:00"
    count: 1
```

## Supported tests

- Row volume checks (exact, min/max)
- Schema validation (names, types, order)
- Source-to-target mapping validation
- Hash-based row-level data comparison
- Uniqueness checks
- Nullability checks
- Freshness checks
- Pattern/format checks
- Synthetic scenario generation

## Notes

- Synthetic generation currently uses BigQuery JSON row insert APIs. Ensure the service account has insert permissions on the target.
- Integration tests require a live BigQuery environment and are skipped unless explicitly enabled.
