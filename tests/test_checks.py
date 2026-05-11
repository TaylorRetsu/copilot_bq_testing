from types import SimpleNamespace

from src.checks import (
    check_nullability,
    check_row_volume,
    check_schema,
    check_uniqueness,
)
from src.config import ExpectedColumn, NullExpectation, TableRef, UniquenessExpectation, VolumeExpectation


class DummyClient:
    def __init__(self, row_count=0, schema=None, query_rows_result=None, query_scalar_value=0):
        self._row_count = row_count
        self._schema = schema or []
        self._query_rows_result = query_rows_result or []
        self._query_scalar_value = query_scalar_value

    def get_row_count(self, table_ref):
        return self._row_count

    def get_table_schema(self, table_ref):
        return self._schema

    def query_rows(self, query):
        return self._query_rows_result

    def query_scalar(self, query):
        return self._query_scalar_value


def dummy_table_ref():
    return TableRef(project="test_project", dataset="test_dataset", table="test_table")


def test_check_row_volume_pass():
    client = DummyClient(row_count=100)
    result = check_row_volume(client, dummy_table_ref(), VolumeExpectation(min_rows=50, max_rows=200))
    assert result.status == "PASS"


def test_check_row_volume_fail():
    client = DummyClient(row_count=10)
    result = check_row_volume(client, dummy_table_ref(), VolumeExpectation(min_rows=50, max_rows=200))
    assert result.status == "FAIL"


def test_check_schema_pass():
    schema = [SimpleNamespace(name="id", field_type="STRING"), SimpleNamespace(name="email", field_type="STRING")]
    client = DummyClient(schema=schema)
    expected = [ExpectedColumn(name="id", type="STRING"), ExpectedColumn(name="email", type="STRING")]
    result = check_schema(client, dummy_table_ref(), expected)
    assert result.status == "PASS"


def test_check_schema_fail_missing_column():
    schema = [SimpleNamespace(name="id", field_type="STRING")]
    client = DummyClient(schema=schema)
    expected = [ExpectedColumn(name="id", type="STRING"), ExpectedColumn(name="email", type="STRING")]
    result = check_schema(client, dummy_table_ref(), expected)
    assert result.status == "FAIL"


def test_check_uniqueness_pass():
    client = DummyClient(query_rows_result=[{"total_rows": 10, "distinct_rows": 10}])
    result = check_uniqueness(client, dummy_table_ref(), UniquenessExpectation(columns=["id"]))
    assert result.status == "PASS"


def test_check_uniqueness_fail():
    client = DummyClient(query_rows_result=[{"total_rows": 10, "distinct_rows": 8}])
    result = check_uniqueness(client, dummy_table_ref(), UniquenessExpectation(columns=["id"]))
    assert result.status == "FAIL"


def test_check_nullability_pass():
    client = DummyClient(query_scalar_value=0)
    result = check_nullability(client, dummy_table_ref(), NullExpectation(columns=["email"]))
    assert result.status == "PASS"


def test_check_nullability_fail():
    client = DummyClient(query_scalar_value=3)
    result = check_nullability(client, dummy_table_ref(), NullExpectation(columns=["email"]))
    assert result.status == "FAIL"
