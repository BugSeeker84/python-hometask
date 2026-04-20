from __future__ import annotations

import math
from pathlib import Path

import pytest

from core_kinetics.ingest import load_csv_batch


def test_loads_expected_shape(sample_csv: Path) -> None:
    batch = load_csv_batch(sample_csv)
    assert batch.size == 4
    assert batch.timestamps[0] == 0.0
    assert batch.timestamps[-1] == 10800.0


def test_preserves_nan_in_do(sample_csv: Path) -> None:
    batch = load_csv_batch(sample_csv)
    assert math.isnan(float(batch.dissolved_oxygen[2]))


def test_loaded_arrays_are_readonly(sample_csv: Path) -> None:
    batch = load_csv_batch(sample_csv)
    assert not batch.timestamps.flags.writeable


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_csv_batch(tmp_path / "does_not_exist.csv")


def test_missing_column_raises(tmp_path: Path) -> None:
    broken = tmp_path / "broken.csv"
    broken.write_text("timestamp,temp\n0.0,20.0\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_csv_batch(broken)
