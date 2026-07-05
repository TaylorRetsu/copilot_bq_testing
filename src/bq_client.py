from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

try:
    from google.cloud import bigquery
except ImportError as exc:
    raise ImportError(
        "google-cloud-bigquery is required to use BigQueryClient. "
        "Install it with `pip install google-cloud-bigquery`."
    ) from exc


class BigQueryClient:
    """
    Wrapper around Google Cloud BigQuery client for common data engineering operations.
    
    This class provides high-level methods for querying, schema inspection, row insertion,
    and result aggregation. It handles table reference resolution and query execution.
    """
    
    def __init__(self, project: Optional[str] = None, credentials_path: Optional[str] = None) -> None:
        """Initialize BigQuery client with optional project override and secure credentials."""
        self.project = project
        if credentials_path:
            self.client = bigquery.Client.from_service_account_json(
                credentials_path,
                project=project,
            )
        else:
            self.client = bigquery.Client(project=project)

    def _resolve_table(self, table_ref: "TableRef") -> bigquery.TableReference:
        """Resolve table reference to BigQuery TableReference, applying project context as needed."""
        if table_ref.project:
            return bigquery.TableReference.from_string(table_ref.fully_qualified())
        if self.project:
            return bigquery.TableReference.from_string(
                f"{self.project}.{table_ref.dataset}.{table_ref.table}"
            )
        return bigquery.TableReference.from_string(table_ref.fully_qualified())

    def get_table_schema(self, table_ref: "TableRef") -> List[bigquery.SchemaField]:
        """Retrieve schema fields from a BigQuery table for validation purposes."""
        table = self.client.get_table(self._resolve_table(table_ref))
        return list(table.schema)

    def get_table_sample(self, table_ref: "TableRef", limit: int = 5) -> List[Dict[str, Any]]:
        """Return a small sample of rows from a BigQuery table."""
        query = f"SELECT * FROM `{table_ref.fully_qualified()}` LIMIT {limit}"
        return self.query_rows(query)

    def get_row_count(self, table_ref: "TableRef") -> int:
        """Query and return the total row count for a table."""
        query = f"SELECT COUNT(1) AS row_count FROM `{table_ref.fully_qualified()}`"
        return int(self.query_scalar(query) or 0)

    def query_scalar(self, query: str) -> Optional[Any]:
        """Execute a query and return the first column of the first row as a scalar value."""
        job = self.client.query(query)
        result = job.result()
        row = next(iter(result), None)
        if row is None:
            return None
        return list(row.values())[0]

    def query_rows(self, query: str) -> List[Dict[str, Any]]:
        """Execute a query and return all result rows as dictionaries for easy column access."""
        job = self.client.query(query)
        result = job.result()
        return [dict(row) for row in result]

    def insert_rows_json(
        self,
        table_ref: "TableRef",
        rows: Iterable[Dict[str, Any]],
    ) -> List[bigquery.errors.RowInsertionError]:
        """Batch insert JSON rows into a BigQuery table. Returns list of any insertion errors."""
        table = self._resolve_table(table_ref)
        return self.client.insert_rows_json(table, list(rows))

    def execute_query(self, query: str) -> bigquery.job.QueryJob:
        """Execute a query and return the job object for advanced result handling."""
        return self.client.query(query)
