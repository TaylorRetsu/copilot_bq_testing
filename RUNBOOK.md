# BigQuery Testing Agent - Comprehensive Runbook

This runbook provides detailed step-by-step instructions for using the BigQuery Data Engineering Testing Agent, including configuration examples, output samples, and troubleshooting guidance.

## Table of Contents

1. [What This Repository Is For](#what-this-repository-is-for)
2. [What Capabilities It Has](#what-capabilities-it-has)
3. [How to Run/Use Each Capability](#how-to-runuse-each-capability)
4. [Detailed Examples with Output](#detailed-examples-with-output)
5. [Troubleshooting Guide](#troubleshooting-guide)
6. [Advanced Topics](#advanced-topics)

---

## What This Repository Is For

### Purpose

This repository provides an **automated data quality and validation framework** for Google BigQuery tables. It's designed to:

1. **Prevent Data Quality Issues**: Catch schema changes, missing data, and quality regressions before they impact analytics
2. **Validate ETL Pipelines**: Verify that data transformations produce correct results consistently
3. **Automate Testing**: Replace manual validation scripts with configuration-based tests
4. **Enable CI/CD**: Integrate data validation into automated deployment pipelines
5. **Document Data Contracts**: Use test configs as documentation of data expectations

### Who Should Use This

- **Data Engineers**: Building ETL pipelines who need to validate transformations
- **Analytics Engineers**: Maintaining data warehouses and ensuring quality
- **Data Quality Analysts**: Automating repetitive validation tasks
- **DevOps/SRE**: Integrating data quality checks into production pipelines

### Key Problem It Solves

**Before:**
```
❌ Manual SQL queries to validate data (error-prone)
❌ Different validation approaches across teams
❌ Difficult to run tests repeatedly and consistently
❌ Hard to track what tests exist and their purpose
```

**After:**
```
✅ Configuration-driven tests (code and version control friendly)
✅ Standardized validation approach across organization
✅ Repeatable tests: run at any time, always the same
✅ Documented test specs visible in git history
```

---

## What Capabilities It Has

### Core Capabilities

The testing agent supports **9 different types of data validation checks**:

#### 1. **Row Volume Check**
Validates the number of rows in a table.

**Checks for:**
- Exact row count match
- Minimum row threshold
- Maximum row threshold

**Use case:** Verify daily snapshot has expected data volume

---

#### 2. **Schema Definition Check**
Validates table structure (columns, types, order).

**Checks for:**
- All expected columns exist
- Column data types match
- Column order is preserved
- Column modes (NULLABLE, REQUIRED, REPEATED)

**Use case:** Detect accidental column additions/removals/renames

---

#### 3. **Uniqueness Check**
Validates that specified columns contain unique values.

**Checks for:**
- No duplicate values in specified columns
- Primary key integrity

**Use case:** Ensure customer_id uniqueness in customer table

---

#### 4. **Nullability Check**
Validates that required columns contain no NULL values.

**Checks for:**
- No NULL values in specified columns
- Data completeness

**Use case:** Verify required fields are always populated

---

#### 5. **Freshness Check**
Validates that data is recent based on timestamp column.

**Checks for:**
- Most recent timestamp in table
- Data age within acceptable range

**Use case:** Ensure ETL pipeline ran successfully today

---

#### 6. **Pattern Validation Check**
Validates that column values match regex patterns.

**Checks for:**
- Column values matching regex patterns
- Format compliance

**Use case:** Verify email format, phone number format, currency codes

---

#### 7. **Source-to-Target Mapping Check**
Validates alignment between source and target tables.

**Checks for:**
- All source rows present in target (via join keys)
- No data loss during transformation

**Use case:** Verify ETL copied all rows correctly

---

#### 8. **Hash Comparison Check**
Detects row-level data mismatches using cryptographic hashes.

**Checks for:**
- Data transformations or corruption
- Column value changes

**Use case:** Ensure source data transformed correctly to target

---

#### 9. **Synthetic Scenario Check**
Ensures edge case scenarios exist in test data.

**Checks for:**
- Required test scenarios exist
- Generates missing scenarios automatically

**Use case:** Ensure error cases, NULL values, boundary conditions exist

---

### Output Capabilities

The agent can produce:

- **Console Output**: Human-readable text summary (PASS/FAIL for each check)
- **JSON Report**: Machine-readable structured report for automation
- **Exit Codes**: 0 for all PASS, 1 for any FAIL (for CI/CD)

---

## How to Run/Use Each Capability

### Setup (Required Once)

#### Step 1: Install Dependencies

```bash
cd Sky_Initiatives/Testing
pip install -r requirements.txt
```

**Output:**
```
Successfully installed google-cloud-bigquery-3.11.1 pyyaml-6.0 
faker-18.4.0 pytest-8.0.0 ...
```

#### Step 2: Configure Google Cloud Credentials

```bash
# Option A: Service account (recommended for automation)
export GOOGLE_APPLICATION_CREDENTIALS="/home/user/service-account-key.json"

# Option B: Interactive user credentials
gcloud auth application-default login

# Verify:
python -c "from google.cloud import bigquery; print('✓ Credentials valid')"
```

**Output:**
```
✓ Credentials valid
```

---

### Capability 1: Row Volume Validation

**What it does:** Checks that table has expected number of rows.

#### Configuration

Create `volume_check.yml`:

```yaml
source:
  dataset: analytics
  table: daily_snapshot

target:
  dataset: analytics
  table: daily_snapshot

volume:
  expected_row_count: 1000000     # Must be exactly 1M rows
```

#### Running

```bash
python -m src.main --config volume_check.yml
```

#### Output (Success Case)

```
Overall status: PASS
-
Row volume: PASS
  Row count is 1000000.
  details: {"row_count": 1000000}
-
Schema definition: SKIPPED
  No schema expectation configured.
```

#### Output (Failure Case)

```
Overall status: FAIL
-
Row volume: FAIL
  Row volume check failed.
  details: {"reasons": ["expected 1000000, got 950000"], "row_count": 950000}
```

#### Use Cases

```yaml
# Minimum row threshold (alerting if data drops below expected)
volume:
  min_rows: 500000
```

```yaml
# Range validation (sanity check)
volume:
  min_rows: 1000000
  max_rows: 2000000
```

---

### Capability 2: Schema Validation

**What it does:** Validates table columns, types, and order.

#### Configuration

Create `schema_check.yml`:

```yaml
source:
  dataset: processed
  table: customers

target:
  dataset: processed
  table: customers

schema:
  columns:
    - name: customer_id
      type: INT64
      position: 0
      mode: REQUIRED
    
    - name: email
      type: STRING
      position: 1
      mode: REQUIRED
    
    - name: phone
      type: STRING
      position: 2
      mode: NULLABLE
    
    - name: created_at
      type: TIMESTAMP
      position: 3
      mode: REQUIRED
```

#### Running

```bash
python -m src.main --config schema_check.yml
```

#### Output (Success Case)

```
Overall status: PASS
-
Schema definition: PASS
  Schema matches expected definition.
```

#### Output (Failure Case 1 - Missing Column)

```
Overall status: FAIL
-
Schema definition: FAIL
  Schema definition check failed.
  details: {"errors": ["Missing column: phone"]}
```

#### Output (Failure Case 2 - Type Mismatch)

```
Overall status: FAIL
-
Schema definition: FAIL
  Schema definition check failed.
  details: {"errors": ["Column email expected type STRING but found VARCHAR"]}
```

---

### Capability 3: Uniqueness Validation

**What it does:** Ensures specified columns contain unique values.

#### Configuration

Create `uniqueness_check.yml`:

```yaml
source:
  dataset: raw
  table: events

target:
  dataset: processed
  table: events

uniqueness:
  columns: [event_id]  # event_id must be unique
```

#### Running

```bash
python -m src.main --config uniqueness_check.yml
```

#### Output (Success Case)

```
Overall status: PASS
-
Uniqueness: PASS
  Uniqueness expectation passed.
```

#### Output (Failure Case)

```
Overall status: FAIL
-
Uniqueness: FAIL
  Uniqueness check failed.
  details: {
    "total_rows": 100000,
    "distinct_rows": 99995,
    "columns": ["event_id"]
  }
```

#### Notes

- Useful for validating primary keys
- Can check multiple columns for composite uniqueness

---

### Capability 4: Nullability Validation

**What it does:** Ensures required columns have no NULL values.

#### Configuration

Create `nullability_check.yml`:

```yaml
source:
  dataset: raw
  table: users

target:
  dataset: processed
  table: users

nullability:
  columns: [user_id, email, created_at]  # These must never be NULL
```

#### Running

```bash
python -m src.main --config nullability_check.yml
```

#### Output (Success Case)

```
Overall status: PASS
-
Nullability: PASS
  Required columns contain no NULL values.
  details: {"null_counts": {"user_id": 0, "email": 0, "created_at": 0}}
```

#### Output (Failure Case)

```
Overall status: FAIL
-
Nullability: FAIL
  Nullability check failed.
  details: {
    "null_counts": {
      "user_id": 0,
      "email": 42,
      "created_at": 0
    }
  }
```

---

### Capability 5: Freshness Validation

**What it does:** Checks that data is recent.

#### Configuration

Create `freshness_check.yml`:

```yaml
source:
  dataset: staging
  table: daily_load

target:
  dataset: staging
  table: daily_load

freshness:
  timestamp_column: loaded_at     # Column with load timestamp
  max_age_days: 1                 # Must be from last 24 hours
```

#### Running

```bash
python -m src.main --config freshness_check.yml
```

#### Output (Success Case)

```
Overall status: PASS
-
Freshness: PASS
  Latest timestamp for loaded_at is 2024-05-05 14:32:15.123456+00:00.
  details: {"latest_timestamp": "2024-05-05 14:32:15.123456+00:00"}
```

#### Output (Failure Case - Stale Data)

```
Overall status: FAIL
-
Freshness: FAIL
  Unable to determine latest timestamp.
```

---

### Capability 6: Pattern Validation

**What it does:** Validates column values match regex patterns.

#### Configuration

Create `pattern_check.yml`:

```yaml
source:
  dataset: processed
  table: accounts

target:
  dataset: processed
  table: accounts

patterns:
  - column: email
    regex: '^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
  
  - column: phone
    regex: '^[0-9]{10}$'  # 10-digit US phone
  
  - column: country_code
    regex: '^[A-Z]{2}$'   # 2-letter ISO country codes
```

#### Running

```bash
python -m src.main --config pattern_check.yml
```

#### Output (Success Case)

```
Overall status: PASS
-
Pattern validation: PASS
  All pattern expectations passed.
  details: {"email": 0, "phone": 0, "country_code": 0}
```

#### Output (Failure Case)

```
Overall status: FAIL
-
Pattern validation: FAIL
  Pattern validation failed.
  details: {
    "email": 15,
    "phone": 3,
    "country_code": 0
  }
```

**Interpretation:** 15 rows with invalid email, 3 rows with invalid phone

#### Common Regex Patterns

```yaml
# Email
regex: '^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'

# US Phone (10 digits)
regex: '^[0-9]{10}$'

# US Phone (formatted: 123-456-7890)
regex: '^[0-9]{3}-[0-9]{3}-[0-9]{4}$'

# ISO 3-letter currency codes
regex: '^[A-Z]{3}$'

# 2-letter ISO country codes
regex: '^[A-Z]{2}$'

# Date YYYY-MM-DD
regex: '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'

# Integer (positive, negative, zero)
regex: '^-?[0-9]+$'

# Float with 2 decimals
regex: '^-?[0-9]+\.[0-9]{2}$'

# Hex color code
regex: '^#[0-9A-F]{6}$'
```

---

### Capability 7: Source-to-Target Mapping

**What it does:** Validates that all source rows are present in target table.

#### Configuration

Create `mapping_check.yml`:

```yaml
source:
  dataset: raw
  table: transactions_raw

target:
  dataset: processed
  table: transactions

mapping:
  keys:                           # Define how to join source and target
    - source: transaction_id
      target: transaction_id
    - source: date
      target: transaction_date
  
  columns:                        # Column mappings for hash comparison
    - source: amount
      target: amount
    - source: currency
      target: currency
    - source: status
      target: status
```

#### Running

```bash
python -m src.main --config mapping_check.yml
```

#### Output (Success Case)

```
Overall status: PASS
-
Source-target mapping: PASS
  Source-target mapping keys are aligned.
  details: {
    "source_rows": 500000,
    "matched_rows": 500000,
    "missing_matches": 0
  }
```

#### Output (Failure Case)

```
Overall status: FAIL
-
Source-target mapping: FAIL
  Source-target mapping check failed.
  details: {
    "source_rows": 500000,
    "matched_rows": 499995,
    "missing_matches": 5
  }
```

**Interpretation:** 5 source rows didn't make it to target (missing rows)

#### Use Cases

- Verify ETL copied all data
- Detect data loss in transformations
- Validate join keys between source and target

---

### Capability 8: Hash Comparison (Row-Level Matching)

**What it does:** Detects if row content changed during transformation.

#### Configuration

Create `hash_compare.yml`:

```yaml
source:
  project: raw-data
  dataset: staging
  table: customer_raw

target:
  project: analytics
  dataset: processed
  table: customer

mapping:
  keys:
    - source: customer_id
      target: customer_id
  
  columns:
    - source: first_name
      target: first_name
    - source: last_name
      target: last_name
    - source: email
      target: email
    - source: created_at
      target: created_at
```

#### Running

```bash
python -m src.main --config hash_compare.yml
```

#### Output (Success Case - No Data Changes)

```
Overall status: PASS
-
Hash compare: PASS
  All joined rows match by hash.
  details: {"mismatch_count": 0}
```

#### Output (Failure Case - Data Mismatch)

```
Overall status: FAIL
-
Hash compare: FAIL
  Hash comparison found mismatched rows.
  details: {"mismatch_count": 147}
```

**Interpretation:** 147 rows have different data in source vs. target

#### How It Works

1. Computes cryptographic hash of source rows
2. Computes hash of target rows
3. Joins on keys and compares hashes
4. Reports mismatches (indicates data corruption or wrong transformation)

#### Use Cases

- Detect accidental data changes
- Verify transformation logic
- Identify data corruption
- Validate ETL column mappings

---

### Capability 9: Synthetic Scenario Generation

**What it does:** Ensures edge case test data exists.

#### Configuration

Create `synthetic_check.yml`:

```yaml
target:
  dataset: test_data
  table: orders

synthetic_scenarios:
  - name: "Cancelled Order"
    filter: "order_status = 'CANCELLED'"
    values:
      order_id: 999001
      customer_id: 1
      order_status: "CANCELLED"
      amount: 100.00
      order_date: "2024-01-01"
    count: 1

  - name: "High-Value Order"
    filter: "amount > 100000"
    values:
      order_id: 999002
      customer_id: 2
      order_status: "COMPLETED"
      amount: 250000.00
      order_date: "2024-01-02"
    count: 1

  - name: "NULL Amount"
    filter: "amount IS NULL"
    values:
      order_id: 999003
      customer_id: 3
      order_status: "PENDING"
      amount: null
      order_date: "2024-01-03"
    count: 1
```

#### Running (Check Only)

```bash
python -m src.main --config synthetic_check.yml
```

**Output (Scenarios Don't Exist):**

```
Overall status: FAIL
-
Synthetic scenario generation: FAIL
  One or more synthetic scenarios failed to generate.
  details: {
    "inserted": {},
    "skipped": [],
    "errors": ["Scenario 'Cancelled Order' insert failures: ..."]
  }
```

#### Running (Generate Missing Scenarios)

```bash
python -m src.main --config synthetic_check.yml --enable-synthetic
```

**Output (Scenarios Generated):**

```
Overall status: PASS
-
Synthetic scenario generation: PASS
  Synthetic scenarios verified or generated successfully.
  details: {
    "inserted": {
      "Cancelled Order": 1,
      "High-Value Order": 1,
      "NULL Amount": 1
    },
    "skipped": []
  }
```

#### Use Cases

- Ensure test coverage for edge cases
- Generate missing error scenarios
- Populate NULL value examples
- Create boundary condition data

---

### Running Multiple Checks Together

**What it does:** Execute all 9 checks in a single configuration.

#### Configuration

Create `comprehensive_check.yml`:

```yaml
source:
  dataset: raw_sales
  table: transactions

target:
  dataset: analytics
  table: transactions

schema:
  columns:
    - name: transaction_id
      type: INT64
      position: 0
    - name: amount
      type: FLOAT64
      position: 1
    - name: currency
      type: STRING
      position: 2

volume:
  expected_row_count: 100000

mapping:
  keys:
    - source: transaction_id
      target: transaction_id
  columns:
    - source: amount
      target: amount

uniqueness:
  columns: [transaction_id]

nullability:
  columns: [transaction_id, amount]

freshness:
  timestamp_column: created_at
  max_age_days: 1

patterns:
  - column: currency
    regex: '^[A-Z]{3}$'

synthetic_scenarios:
  - name: "Refund"
    filter: "amount < 0"
    values:
      transaction_id: 999999
      amount: -50.00
      currency: "USD"
```

#### Running

```bash
python -m src.main --config comprehensive_check.yml --report output.json
```

#### Output (Console)

```
Overall status: PASS
-
Row volume: PASS
  Row count is 100000.
  details: {"row_count": 100000}
-
Schema definition: PASS
  Schema matches expected definition.
-
Uniqueness: PASS
  Uniqueness expectation passed.
-
Nullability: PASS
  Required columns contain no NULL values.
  details: {"null_counts": {"transaction_id": 0, "amount": 0}}
-
Freshness: PASS
  Latest timestamp for created_at is 2024-05-05 23:45:00+00:00.
  details: {"latest_timestamp": "2024-05-05 23:45:00+00:00"}
-
Pattern validation: PASS
  All pattern expectations passed.
  details: {"currency": 0}
-
Source-target mapping: PASS
  Source-target mapping keys are aligned.
  details: {"source_rows": 100000, "matched_rows": 100000, "missing_matches": 0}
-
Hash compare: PASS
  All joined rows match by hash.
  details: {"mismatch_count": 0}
-
Synthetic scenario generation: SKIPPED
  Synthetic generation configured but not enabled.
  details: {"scenario_count": 1}
```

#### Output (JSON Report)

```json
{
  "status": "PASS",
  "results": [
    {
      "name": "Row volume",
      "status": "PASS",
      "message": "Row count is 100000.",
      "details": {
        "row_count": 100000
      }
    },
    {
      "name": "Schema definition",
      "status": "PASS",
      "message": "Schema matches expected definition.",
      "details": {}
    },
    {
      "name": "Uniqueness",
      "status": "PASS",
      "message": "Uniqueness expectation passed.",
      "details": {}
    },
    {
      "name": "Nullability",
      "status": "PASS",
      "message": "Required columns contain no NULL values.",
      "details": {
        "null_counts": {
          "transaction_id": 0,
          "amount": 0
        }
      }
    }
  ]
}
```

---

## Detailed Examples with Output

### Complete Real-World Example: E-Commerce Pipeline

#### Scenario

You have an e-commerce platform with:
- **Source:** Raw customer order data in BigQuery staging
- **Target:** Cleaned orders in production analytics dataset
- **Goal:** Validate the ETL pipeline

#### Full Configuration

Create `ecommerce_validation.yml`:

```yaml
source:
  project: ecommerce-raw
  dataset: staging
  table: orders_raw

target:
  project: ecommerce-analytics
  dataset: production
  table: orders_clean

# Validate structure
schema:
  columns:
    - name: order_id
      type: INT64
      mode: REQUIRED
      position: 0
    - name: customer_id
      type: INT64
      mode: REQUIRED
      position: 1
    - name: order_date
      type: TIMESTAMP
      mode: REQUIRED
      position: 2
    - name: amount
      type: FLOAT64
      mode: REQUIRED
      position: 3
    - name: currency
      type: STRING
      mode: REQUIRED
      position: 4
    - name: status
      type: STRING
      mode: REQUIRED
      position: 5
    - name: created_at
      type: TIMESTAMP
      mode: REQUIRED
      position: 6

# Validate row counts
volume:
  min_rows: 10000       # Must have at least 10K orders
  max_rows: 1000000     # Sanity check: not more than 1M

# Validate data quality
uniqueness:
  columns: [order_id]

nullability:
  columns: [order_id, customer_id, amount, status]

freshness:
  timestamp_column: created_at
  max_age_days: 0       # Must be today's data

# Validate data format
patterns:
  - column: currency
    regex: '^[A-Z]{3}$'    # ISO currency
  - column: status
    regex: '^(PENDING|COMPLETED|CANCELLED|REFUNDED)$'
  - column: amount
    regex: '^[0-9]+\.[0-9]{2}$'

# Validate mapping
mapping:
  keys:
    - source: order_id
      target: order_id
  columns:
    - source: customer_id
      target: customer_id
    - source: order_date
      target: order_date
    - source: amount
      target: amount
    - source: currency
      target: currency
    - source: status
      target: status

# Ensure test coverage
synthetic_scenarios:
  - name: "Cancelled order"
    filter: "status = 'CANCELLED' AND amount > 5000"
    values:
      order_id: 999001
      customer_id: 99999
      order_date: "2024-05-05 10:00:00"
      amount: 10000.00
      currency: "USD"
      status: "CANCELLED"
      created_at: CURRENT_TIMESTAMP()

  - name: "Refunded order"
    filter: "status = 'REFUNDED'"
    values:
      order_id: 999002
      customer_id: 99998
      order_date: "2024-05-04 15:30:00"
      amount: 250.50
      currency: "EUR"
      status: "REFUNDED"
      created_at: CURRENT_TIMESTAMP()
```

#### Running

```bash
# Full validation with report
python -m src.main \
  --config ecommerce_validation.yml \
  --report output/ecommerce_validation.json \
  --enable-synthetic
```

#### Full Output Example

**Console Output:**

```
Overall status: PASS
-
Row volume: PASS
  Row count is 487523.
  details: {"row_count": 487523}
-
Schema definition: PASS
  Schema matches expected definition.
-
Uniqueness: PASS
  Uniqueness expectation passed.
-
Nullability: PASS
  Required columns contain no NULL values.
  details: {
    "null_counts": {
      "order_id": 0,
      "customer_id": 0,
      "amount": 0,
      "status": 0
    }
  }
-
Freshness: PASS
  Latest timestamp for created_at is 2024-05-05 23:59:45.123456+00:00.
  details: {
    "latest_timestamp": "2024-05-05 23:59:45.123456+00:00"
  }
-
Pattern validation: PASS
  All pattern expectations passed.
  details: {
    "currency": 0,
    "status": 0,
    "amount": 0
  }
-
Source-target mapping: PASS
  Source-target mapping keys are aligned.
  details: {
    "source_rows": 487523,
    "matched_rows": 487523,
    "missing_matches": 0
  }
-
Hash compare: PASS
  All joined rows match by hash.
  details: {"mismatch_count": 0}
-
Synthetic scenario generation: PASS
  Synthetic scenarios verified or generated successfully.
  details: {
    "inserted": {
      "Cancelled order": 1,
      "Refunded order": 1
    },
    "skipped": []
  }
```

**JSON Report Output:**

```json
{
  "status": "PASS",
  "results": [
    {
      "name": "Row volume",
      "status": "PASS",
      "message": "Row count is 487523.",
      "details": {
        "row_count": 487523
      }
    },
    {
      "name": "Schema definition",
      "status": "PASS",
      "message": "Schema matches expected definition.",
      "details": {}
    },
    {
      "name": "Uniqueness",
      "status": "PASS",
      "message": "Uniqueness expectation passed.",
      "details": {}
    },
    {
      "name": "Nullability",
      "status": "PASS",
      "message": "Required columns contain no NULL values.",
      "details": {
        "null_counts": {
          "order_id": 0,
          "customer_id": 0,
          "amount": 0,
          "status": 0
        }
      }
    },
    {
      "name": "Freshness",
      "status": "PASS",
      "message": "Latest timestamp for created_at is 2024-05-05 23:59:45.123456+00:00.",
      "details": {
        "latest_timestamp": "2024-05-05 23:59:45.123456+00:00"
      }
    },
    {
      "name": "Pattern validation",
      "status": "PASS",
      "message": "All pattern expectations passed.",
      "details": {
        "currency": 0,
        "status": 0,
        "amount": 0
      }
    },
    {
      "name": "Source-target mapping",
      "status": "PASS",
      "message": "Source-target mapping keys are aligned.",
      "details": {
        "source_rows": 487523,
        "matched_rows": 487523,
        "missing_matches": 0
      }
    },
    {
      "name": "Hash compare",
      "status": "PASS",
      "message": "All joined rows match by hash.",
      "details": {
        "mismatch_count": 0
      }
    },
    {
      "name": "Synthetic scenario generation",
      "status": "PASS",
      "message": "Synthetic scenarios verified or generated successfully.",
      "details": {
        "inserted": {
          "Cancelled order": 1,
          "Refunded order": 1
        },
        "skipped": []
      }
    }
  ]
}
```

---

## Troubleshooting Guide

### Common Issues and Solutions

#### Issue 1: "No module named 'google.cloud.bigquery'"

**Problem:**
```
ModuleNotFoundError: No module named 'google.cloud.bigquery'
```

**Solution:**
```bash
# Install missing dependency
pip install -r requirements.txt

# Or install specifically:
pip install google-cloud-bigquery>=3.0.0
```

---

#### Issue 2: "Config file not found"

**Problem:**
```
FileNotFoundError: Config file not found: nonexistent.yml
```

**Solution:**
```bash
# Check file exists
ls -la config.yml

# Use absolute path if relative doesn't work
python -m src.main --config /full/path/to/config.yml
```

---

#### Issue 3: "Permission denied" / "403 Forbidden"

**Problem:**
```
google.api_core.exceptions.PermissionDenied: 403 Permission denied
```

**Solution:**
```bash
# Verify credentials are set
echo $GOOGLE_APPLICATION_CREDENTIALS

# Or login interactively
gcloud auth application-default login

# Verify permissions: BigQuery Editor role or:
# - bigquery.datasets.get
# - bigquery.tables.get
# - bigquery.tables.list
# - bigquery.jobs.create
```

---

#### Issue 4: "Table not found"

**Problem:**
```
NotFound: 404 Not found: Table my_project:my_dataset.my_table
```

**Solution:**
```bash
# Verify table exists in BigQuery
bq ls -t my_dataset

# Check project and dataset names in config
# Remember: YAML is case-sensitive and project IDs use hyphens
```

---

#### Issue 5: "Invalid YAML"

**Problem:**
```
yaml.scanner.ScannerError: mapping values are not allowed here
```

**Solution:**
```yaml
# ✗ WRONG (invalid YAML)
source: dataset: raw_data
  table: customers

# ✓ CORRECT
source:
  dataset: raw_data
  table: customers
```

**Remember:**
- Use consistent indentation (2 spaces recommended)
- Use colons followed by spaces in key-value pairs
- Quote strings with special characters

---

#### Issue 6: Configuration Validation Error

**Problem:**
```
ValueError: expected_row_count must be non-negative
```

**Solution:**
```yaml
# ✗ WRONG
volume:
  expected_row_count: -100  # Can't be negative

# ✓ CORRECT
volume:
  expected_row_count: 100   # Positive numbers only
```

---

### Testing Your Configuration

#### Pre-flight Check

```bash
# Verify config parses correctly
python -c "
from src.config import load_config
try:
    config = load_config('config.yml')
    config.validate()
    print('✓ Configuration valid')
except Exception as e:
    print(f'✗ Configuration error: {e}')
"
```

#### Test Credentials

```bash
# Verify BigQuery access
python -c "
from google.cloud import bigquery
client = bigquery.Client()
datasets = list(client.list_datasets(max_results=1))
print(f'✓ BigQuery access OK ({len(list(client.list_datasets()))} datasets)')
"
```

#### List Available Tables

```bash
bq ls --tables my_dataset
```

---

## Advanced Topics

### 1. LLM-Driven Config Generation

The agent can generate a YAML validation config from a natural language intent and a source/target table pair.

#### Use Cases
- Rapidly scaffold validation checks for source-to-target ETL tables
- Generate configs for new tables without manually authoring YAML
- Create data quality tests from a plain-English requirement

#### Command Example
```bash
python -m src.main \
  --generate-config generated_config.yml \
  --run-generated \
  --source raw_data.customers_raw \
  --target processed_data.customers \
  --intent "Create a validation config for ETL data quality checks" \
  --report report.json
```

#### What happens
- `--generate-config` writes `generated_config.yml`
- `--run-generated` loads the generated YAML instead of the regular `--config`
- `--source` and `--target` define the source and target BigQuery tables
- `--intent` tells the LLM what validation logic to generate

#### Notes
- The feature uses the `openai` provider via the `openai` Python package
- Make sure `OPENAI_API_KEY` is set in the environment when using this feature
- Generated configs should be reviewed and adjusted before using in production

---

### 2. CI/CD Integration

#### GitHub Actions Example

Create `.github/workflows/data-validation.yml`:

```yaml
name: Data Validation

on:
  schedule:
    - cron: '0 9 * * *'  # Run daily at 9 AM
  workflow_dispatch:

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.10'
      
      - name: Install dependencies
        run: |
          cd Testing
          pip install -r requirements.txt
      
      - name: Run data validation
        env:
          GOOGLE_APPLICATION_CREDENTIALS: ${{ secrets.GCP_CREDENTIALS }}
        run: |
          cd Testing
          python -m src.main \
            --config config.yml \
            --report /tmp/validation_report.json
      
      - name: Upload report
        if: always()
        uses: actions/upload-artifact@v3
        with:
          name: validation-report
          path: /tmp/validation_report.json
```

#### Cloud Build Example

Create `cloudbuild.yaml`:

```yaml
steps:
  - name: 'gcr.io/cloud-builders/python'
    entrypoint: pip
    args: ['install', '-r', 'Testing/requirements.txt']

  - name: 'gcr.io/cloud-builders/python'
    entrypoint: python
    args:
      - -m
      - src.main
      - --config
      - Testing/config.yml
      - --report
      - gs://$PROJECT_ID-data-reports/validation-$BUILD_ID.json
    dir: Testing
    env:
      - 'PYTHONPATH=/workspace/Testing'
```

---

### 2. Environment-Specific Configurations

Create separate config files for each environment:

```
Testing/
├── config.dev.yml
├── config.staging.yml
└── config.prod.yml
```

**Running with environment variable:**

```bash
ENV=${ENVIRONMENT:-dev}
python -m src.main --config config.$ENV.yml
```

---

### 3. Monitoring and Alerting

#### Parse report and send alerts:

```python
import json
import requests

with open('validation_report.json') as f:
    report = json.load(f)

if report['status'] == 'FAIL':
    # Send Slack notification
    requests.post('https://hooks.slack.com/...', json={
        'text': '❌ Data validation failed!',
        'blocks': [{
            'type': 'section',
            'text': {
                'type': 'mrkdwn',
                'text': f"Failed checks: {[r['name'] for r in report['results'] if r['status'] == 'FAIL']}"
            }
        }]
    })
```

---

### 4. Custom Alerting Thresholds

```yaml
# Store expected thresholds per environment
volume:
  min_rows: 100000
  max_rows: 500000  # Alert if exceeds 500k (unusual volume spike)
```

---

## Best Practices

1. **Version Control Configs**: Keep test configs in Git with other code
2. **Document Thresholds**: Add comments explaining why thresholds were chosen
3. **Test Your Tests**: Verify configs work before adding to CI/CD
4. **Start Simple**: Begin with basic checks, add complexity gradually
5. **Use Meaningful Names**: Make scenario and check names descriptive
6. **Monitor Report Size**: Large reports can slow down processing
7. **Regular Review**: Periodically review and update test thresholds
8. **Backup Configs**: Keep previous versions for debugging

---

## Support and Resources

- [BigQuery Documentation](https://cloud.google.com/bigquery/docs)
- [Python google-cloud-bigquery](https://github.com/googleapis/python-bigquery)
- [YAML Format Reference](https://yaml.org/spec/1.2/spec.html)
- [Regular Expressions Guide](https://regex101.com/)

