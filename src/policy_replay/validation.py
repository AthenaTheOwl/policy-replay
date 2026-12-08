from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


@cache
def result_validator() -> Draft202012Validator:
    package = Path(__file__).resolve().parent
    path = package / "_schemas" / "replay_result.schema.json"
    if not path.is_file():
        path = package.parents[1] / "schemas" / path.name
    return Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))


def load_result(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("expected a replay result object")
    return data


def validate_result_data(data: dict[str, Any]) -> None:
    error = next(result_validator().iter_errors(data), None)
    if error is not None:
        location = ".".join(map(str, error.absolute_path)) or "replay result"
        raise ValueError(f"{location}: {error.message}")
    if data["trial_count"] != 1:
        raise ValueError("v0.1 expects trial_count=1")
    # Python's JSON reader and schema number checks accept NaN and infinity.
    json.dumps(data, allow_nan=False)


def validate_result(path: Path) -> None:
    try:
        validate_result_data(load_result(path))
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc

