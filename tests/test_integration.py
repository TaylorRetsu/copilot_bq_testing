import os

import pytest


@pytest.mark.skipif(
    os.environ.get("BQ_TEST_PROJECT") is None,
    reason="Integration tests require a live BigQuery project configured in BQ_TEST_PROJECT",
)
def test_bigquery_client_instantiates():
    from src.bq_client import BigQueryClient

    project = os.environ["BQ_TEST_PROJECT"]
    client = BigQueryClient(project=project)
    assert client.client.project == project
