import os
from pathlib import Path
from typing import Optional


def load_dotenv(dotenv_path: Optional[str] = None, override: bool = False) -> bool:
    """Load environment variables from a .env file into os.environ.

    Args:
        dotenv_path: Optional path to the .env file. Defaults to .env in the current directory.
        override: If True, replace existing environment variables.

    Returns:
        True if a .env file was loaded, False otherwise.
    """
    path = Path(dotenv_path or ".env")
    if not path.exists():
        return False

    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[len("export "):]
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if override or key not in os.environ:
                os.environ[key] = value
    return True
