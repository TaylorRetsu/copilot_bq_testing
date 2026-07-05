from google.cloud import bigquery

from env_loader import load_dotenv

import os

PROJECT_ID = "tk-git-test"
DATASET_ID = "copilot_testing"
TABLE_ID = "sample_table"

SCHEMA = [
    bigquery.SchemaField("id", "INTEGER", mode="REQUIRED"),
    bigquery.SchemaField("name", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("created_at", "TIMESTAMP", mode="REQUIRED"),
    bigquery.SchemaField("score", "FLOAT", mode="NULLABLE"),
]

SAMPLE_ROWS = [
    {"id": i + 1, "name": f"User_{i + 1}", "created_at": "2026-05-11T00:00:00Z", "score": float((i + 1) * 1.5)}
    for i in range(50)
]


def main() -> None:
    if load_dotenv():
        print("Loaded environment variables from .env")

    client = bigquery.Client(project=PROJECT_ID)

    dataset_ref = client.dataset(DATASET_ID)
    dataset = bigquery.Dataset(dataset_ref)
    dataset.location = "EU"

    print(f"Creating dataset {PROJECT_ID}.{DATASET_ID}...")
    dataset = client.create_dataset(dataset, exists_ok=True)
    print(f"Dataset created or already exists: {dataset.full_dataset_id}")

    table_ref = dataset_ref.table(TABLE_ID)
    table = bigquery.Table(table_ref, schema=SCHEMA)

    print(f"Creating table {PROJECT_ID}.{DATASET_ID}.{TABLE_ID}...")
    table = client.create_table(table, exists_ok=True)
    print(f"Table created or already exists: {table.full_table_id}")

    print(f"Inserting {len(SAMPLE_ROWS)} sample rows into {table.full_table_id}...")
    insert_query = f"""
    INSERT INTO `{PROJECT_ID}.{DATASET_ID}.{TABLE_ID}` (id, name, created_at, score)
    VALUES
    {', '.join([f"({row['id']}, '{row['name']}', CAST('{row['created_at']}' AS TIMESTAMP), {row['score']})" for row in SAMPLE_ROWS])}
    """
    query_job = client.query(insert_query)
    query_job.result()
    print(f"Successfully inserted {len(SAMPLE_ROWS)} sample rows using DML INSERT.")


if __name__ == "__main__":
    main()
