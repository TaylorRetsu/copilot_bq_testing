import tempfile
from pathlib import Path

import yaml

from src.config import load_config


def test_load_yaml_config():
    config_yaml = {
        "source": {"project": "my-project", "dataset": "raw", "table": "source_table"},
        "target": {"project": "my-project", "dataset": "analytics", "table": "target_table"},
        "schema": {
            "columns": [
                {"name": "id", "type": "STRING", "mode": "REQUIRED"},
                {"name": "email", "type": "STRING", "mode": "NULLABLE"},
            ]
        },
        "mapping": {
            "keys": [{"source": "id", "target": "id"}],
            "columns": [{"source": "email", "target": "email"}],
        },
    }
    with tempfile.TemporaryDirectory() as temp_dir:
        path = Path(temp_dir) / "config.yml"
        path.write_text(yaml.safe_dump(config_yaml), encoding="utf-8")
        config = load_config(str(path))

    assert config.source.dataset == "raw"
    assert config.target.table == "target_table"
    assert len(config.schema) == 2
    assert config.mapping.keys[0].source == "id"
    assert config.mapping.columns[0].target == "email"
