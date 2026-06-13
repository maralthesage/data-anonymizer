from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ColumnReport:
    name: str
    semantic_type: str
    original_count: int


@dataclass
class Report:
    source: str
    output: str
    file_type: str
    sheet_names: list[str] = field(default_factory=list)
    preserved_columns: list[str] = field(default_factory=list)
    columns: list[ColumnReport] = field(default_factory=list)
    status: str = "pending"

    def add_column_summary(self, name: str, semantic_type: str, original_count: int) -> None:
        self.columns.append(ColumnReport(name=name, semantic_type=semantic_type, original_count=original_count))

    def as_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "output": self.output,
            "file_type": self.file_type,
            "status": self.status,
            "sheet_names": self.sheet_names,
            "preserved_columns": self.preserved_columns,
            "columns": [vars(column) for column in self.columns],
        }

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(self.as_dict(), indent=2), encoding="utf-8")
