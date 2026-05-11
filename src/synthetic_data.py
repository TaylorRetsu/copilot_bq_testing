from __future__ import annotations

from typing import Dict, Iterable, List

from .config import SyntheticScenario, TableRef
from .bq_client import BigQueryClient
from .reports import CheckResult


class SyntheticDataGenerator:
    """
    Generates or verifies synthetic test data scenarios for edge case testing.
    
    This class manages synthetic data scenarios defined in the configuration and ensures
    they exist in the target table. If a scenario doesn't exist (based on a filter condition),
    it inserts the synthetic data. If it already exists, the scenario is skipped.
    """
    
    def __init__(self, client: BigQueryClient) -> None:
        """Initialize the generator with a BigQuery client for data insertion."""
        self.client = client

    def ensure_scenarios(
        self,
        target_ref: TableRef,
        scenarios: List[SyntheticScenario],
    ) -> CheckResult:
        """
        Ensure all synthetic test scenarios exist in the target table.
        
        For each scenario:
        1. Check if rows matching the scenario's filter already exist
        2. If they exist, skip (scenario already covered)
        3. If not, insert the synthetic data rows
        4. Collect results and report status
        
        Args:
            target_ref: Reference to target table for insertion
            scenarios: List of synthetic scenarios to generate
        
        Returns:
            CheckResult with status of overall scenario generation
        """
        failures: List[str] = []  # Track any insertion errors
        inserted: Dict[str, int] = {}  # Track successfully inserted rows by scenario name
        skipped: List[str] = []  # Track scenarios that already existed

        for scenario in scenarios:
            # Check if scenario data already exists using the filter condition
            existence_query = (
                f"SELECT COUNT(1) AS row_count FROM `{target_ref.fully_qualified()}` "
                f"WHERE {scenario.filter}"
            )
            row_count = int(self.client.query_scalar(existence_query) or 0)
            if row_count > 0:
                # Scenario data already exists, no need to generate
                skipped.append(scenario.name)
                continue

            # Validate that values are defined for this scenario
            if not scenario.values:
                failures.append(f"Scenario '{scenario.name}' has no values defined for insert")
                continue

            # Create row copies: multiply by count if scenario specifies multiple rows
            rows = [scenario.values.copy() for _ in range(max(1, scenario.count))]
            errors = self.client.insert_rows_json(target_ref, rows)
            if errors:
                failure_details = ", ".join(str(error) for error in errors)
                failures.append(f"Scenario '{scenario.name}' insert failures: {failure_details}")
                continue

            # Record successful insertion
            inserted[scenario.name] = len(rows)

        # Generate appropriate result status
        if failures:
            return CheckResult(
                name="Synthetic scenario generation",
                status="FAIL",
                message="One or more synthetic scenarios failed to generate.",
                details={"inserted": inserted, "skipped": skipped, "errors": failures},
            )

        return CheckResult(
            name="Synthetic scenario generation",
            status="PASS",
            message="Synthetic scenarios verified or generated successfully.",
            details={"inserted": inserted, "skipped": skipped},
        )
