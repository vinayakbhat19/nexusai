"""Secure, deterministic CSV analysis tool restricted to approved data directories."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any, Dict, List, Optional

from nexusai.config import get_settings
from nexusai.tools.registry import BaseTool


class CSVAnalysisTool(BaseTool):
    """Performs deterministic summaries, statistics, filtering, and aggregations on approved CSV files."""

    name = "csv_analysis"
    description = (
        "Analyzes approved CSV files. Operations: 'summary' (schema & sample), "
        "'stats' (mean/min/max/sum of column), 'filter' (filter rows by value), 'aggregate' (group-by & aggregation)."
    )
    parameters = {
        "type": "object",
        "properties": {
            "file_name": {
                "type": "string",
                "description": "Name or relative path of the approved CSV file inside data directory.",
            },
            "operation": {
                "type": "string",
                "enum": ["summary", "stats", "filter", "aggregate"],
                "description": "Operation to perform.",
            },
            "column": {
                "type": "string",
                "description": "Target column for stats, filter, or aggregation.",
            },
            "operator": {
                "type": "string",
                "enum": ["==", "!=", ">", "<", ">=", "<=", "contains"],
                "description": "Comparison operator for filtering.",
            },
            "value": {
                "type": "string",
                "description": "Comparison value for filtering.",
            },
            "group_by": {
                "type": "string",
                "description": "Optional column to group by during aggregation.",
            },
            "agg_func": {
                "type": "string",
                "enum": ["sum", "avg", "min", "max", "count"],
                "description": "Aggregation function.",
            },
        },
        "required": ["file_name", "operation"],
    }

    def __init__(self, allowed_dir: Optional[Path | str] = None) -> None:
        settings = get_settings()
        self.allowed_dir = Path(allowed_dir or settings.allowed_data_dir).resolve()

    def _resolve_safe_path(self, file_name: str) -> Path:
        """Resolve file path and enforce directory traversal containment."""
        path = (self.allowed_dir / file_name).resolve()
        try:
            path.relative_to(self.allowed_dir)
        except ValueError:
            raise PermissionError(f"Access denied: Path '{file_name}' attempts directory traversal.")

        if not path.is_file():
            raise FileNotFoundError(f"CSV file not found: '{file_name}' in {self.allowed_dir}")
        return path

    def _read_csv(self, path: Path) -> tuple[List[str], List[Dict[str, str]]]:
        content = path.read_text(encoding="utf-8", errors="replace")
        reader = csv.DictReader(io.StringIO(content))
        headers = reader.fieldnames or []
        rows = list(reader)
        return list(headers), rows

    def run(
        self,
        file_name: str,
        operation: str,
        column: Optional[str] = None,
        operator: Optional[str] = None,
        value: Optional[str] = None,
        group_by: Optional[str] = None,
        agg_func: Optional[str] = "sum",
        **kwargs: Any,
    ) -> Any:
        path = self._resolve_safe_path(file_name)
        headers, rows = self._read_csv(path)

        if operation == "summary":
            preview = rows[:3]
            return {
                "file": file_name,
                "total_rows": len(rows),
                "columns": headers,
                "sample_rows": preview,
            }

        elif operation == "stats":
            if not column:
                raise ValueError("Operation 'stats' requires 'column'.")
            if column not in headers:
                raise ValueError(f"Column '{column}' not found. Available: {headers}")

            values: List[float] = []
            non_numeric = 0
            for r in rows:
                val_str = r.get(column, "").strip()
                try:
                    values.append(float(val_str))
                except ValueError:
                    non_numeric += 1

            if not values:
                return {"column": column, "error": "No numeric values found in column."}

            mean_val = sum(values) / len(values)
            return {
                "column": column,
                "count": len(values),
                "non_numeric_count": non_numeric,
                "sum": round(sum(values), 4),
                "mean": round(mean_val, 4),
                "min": min(values),
                "max": max(values),
            }

        elif operation == "filter":
            if not column or not operator or value is None:
                raise ValueError("Operation 'filter' requires 'column', 'operator', and 'value'.")
            if column not in headers:
                raise ValueError(f"Column '{column}' not found. Available: {headers}")

            filtered: List[Dict[str, str]] = []
            target_str = str(value).lower()

            for r in rows:
                cell_raw = r.get(column, "")
                cell = cell_raw.lower()
                matched = False

                if operator == "contains":
                    matched = target_str in cell
                elif operator == "==":
                    matched = cell == target_str
                elif operator == "!=":
                    matched = cell != target_str
                elif operator in (">", "<", ">=", "<="):
                    try:
                        c_num = float(cell_raw)
                        t_num = float(value)
                        if operator == ">":
                            matched = c_num > t_num
                        elif operator == "<":
                            matched = c_num < t_num
                        elif operator == ">=":
                            matched = c_num >= t_num
                        elif operator == "<=":
                            matched = c_num <= t_num
                    except ValueError:
                        matched = False

                if matched:
                    filtered.append(r)

            return {
                "file": file_name,
                "filter": f"{column} {operator} {value}",
                "matching_rows_count": len(filtered),
                "sample_matches": filtered[:10],
            }

        elif operation == "aggregate":
            if not column:
                raise ValueError("Operation 'aggregate' requires 'column'.")
            if column not in headers:
                raise ValueError(f"Column '{column}' not found. Available: {headers}")

            groups: Dict[str, List[float]] = {}
            for r in rows:
                g_key = r.get(group_by, "ALL") if group_by else "ALL"
                try:
                    val = float(r.get(column, "0"))
                    groups.setdefault(g_key, []).append(val)
                except ValueError:
                    continue

            results: Dict[str, float] = {}
            for k, nums in groups.items():
                if not nums:
                    continue
                if agg_func == "sum":
                    results[k] = round(sum(nums), 4)
                elif agg_func == "avg":
                    results[k] = round(sum(nums) / len(nums), 4)
                elif agg_func == "min":
                    results[k] = min(nums)
                elif agg_func == "max":
                    results[k] = max(nums)
                elif agg_func == "count":
                    results[k] = len(nums)

            return {
                "file": file_name,
                "column": column,
                "group_by": group_by or "total",
                "function": agg_func,
                "results": results,
            }

        raise ValueError(f"Unsupported operation '{operation}'. Supported: summary, stats, filter, aggregate.")
