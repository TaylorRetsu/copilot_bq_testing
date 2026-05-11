from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List


@dataclass
class CheckResult:
    """Container for a single data quality check outcome with status and diagnostic details."""
    name: str  # Descriptive name of the check (e.g., "Row volume", "Schema definition")
    status: str  # Result status: "PASS", "FAIL", or "SKIPPED"
    message: str  # Human-readable message explaining the result
    details: Dict[str, Any] = field(default_factory=dict)  # Dictionary with diagnostic info (counts, errors, etc.)

    def to_dict(self) -> Dict[str, Any]:
        """Convert check result to dictionary for JSON serialization."""
        return {
            "name": self.name,
            "status": self.status,
            "message": self.message,
            "details": self.details,
        }


@dataclass
class Report:
    """Complete test report aggregating all check results from a test run."""
    results: List[CheckResult] = field(default_factory=list)  # List of all check results

    def add(self, result: CheckResult) -> None:
        """Add a check result to the report."""
        self.results.append(result)

    @property
    def status(self) -> str:
        """Overall report status: PASS only if all individual checks passed."""
        return "PASS" if all(r.status == "PASS" for r in self.results) else "FAIL"

    def to_dict(self) -> Dict[str, Any]:
        """Convert entire report to dictionary structure for serialization."""
        return {
            "status": self.status,
            "results": [result.to_dict() for result in self.results],
        }

    def to_json(self, indent: int = 2) -> str:
        """Convert report to formatted JSON string for file output or transmission."""
        return json.dumps(self.to_dict(), indent=indent)

    def to_text(self) -> str:
        """Generate human-readable text summary of all check results."""
        lines = [f"Overall status: {self.status}"]
        for result in self.results:
            lines.append("-")
            lines.append(f"{result.name}: {result.status}")
            lines.append(f"  {result.message}")
            if result.details:
                lines.append(f"  details: {json.dumps(result.details, default=str)}")
        return "\n".join(lines)

    def write_json(self, path: str) -> None:
        """Write report to JSON file, creating parent directories as needed."""
        file_path = Path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(self.to_json(), encoding="utf-8")
