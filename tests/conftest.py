from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from core_kinetics.snapshot import TelemetryBatch


@pytest.fixture()
def simple_batch() -> TelemetryBatch:
    """Two-row batch, one hour apart at reference temperature."""
    return TelemetryBatch(
        timestamps=np.array([0.0, 3600.0], dtype=np.float64),
        temperature=np.array([20.0, 20.0], dtype=np.float64),
        dissolved_oxygen=np.array([50.0, 60.0], dtype=np.float64),
    )


@pytest.fixture()
def batch_with_nan() -> TelemetryBatch:
    """Interior NaN should be filled via linear interpolation."""
    return TelemetryBatch(
        timestamps=np.array([0.0, 1.0, 2.0, 3.0], dtype=np.float64),
        temperature=np.array([20.0, 20.0, 20.0, 20.0], dtype=np.float64),
        dissolved_oxygen=np.array([10.0, math.nan, 30.0, 40.0], dtype=np.float64),
    )


@pytest.fixture()
def synthetic_large_batch() -> TelemetryBatch:
    """10,000-row sinusoidal batch mirroring ``seed_data.py`` shape."""
    n = 10_000
    rng = np.random.default_rng(42)
    i = np.arange(n, dtype=np.float64)
    timestamps = i * 5.0
    temperature = 37.0 + 0.5 * np.sin(i / 100.0) + rng.uniform(-0.1, 0.1, size=n)
    do_base = 60.0 + 30.0 * np.cos(i / 150.0) + rng.uniform(-1.0, 1.0, size=n)
    dissolved_oxygen = np.clip(do_base, 10.0, 95.0)
    nan_mask = rng.random(n) < 0.05
    dissolved_oxygen = np.where(nan_mask, np.nan, dissolved_oxygen)
    return TelemetryBatch(
        timestamps=timestamps,
        temperature=temperature,
        dissolved_oxygen=dissolved_oxygen,
    )


@pytest.fixture()
def sample_csv(tmp_path: Path) -> Path:
    csv = tmp_path / "telemetry.csv"
    csv.write_text(
        "timestamp,temp,do\n"
        "0.0,20.0000,50.0000\n"
        "3600.0,20.0000,60.0000\n"
        "7200.0,20.0000,NaN\n"
        "10800.0,20.0000,70.0000\n",
        encoding="utf-8",
    )
    return csv
