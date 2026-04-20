from __future__ import annotations

import math

import numpy as np
import pytest

from core_kinetics.snapshot import TelemetryBatch, TelemetrySnapshot


class TestTelemetryBatch:
    def test_arrays_are_readonly(self) -> None:
        batch = TelemetryBatch(
            timestamps=[0.0, 1.0],
            temperature=[20.0, 21.0],
            dissolved_oxygen=[50.0, 55.0],
        )
        assert not batch.timestamps.flags.writeable
        assert not batch.temperature.flags.writeable
        assert not batch.dissolved_oxygen.flags.writeable

    def test_write_attempt_raises(self) -> None:
        batch = TelemetryBatch(
            timestamps=[0.0],
            temperature=[37.0],
            dissolved_oxygen=[80.0],
        )
        with pytest.raises(ValueError):
            batch.timestamps[0] = 999.0

    def test_frozen_batch_rejects_field_mutation(self) -> None:
        batch = TelemetryBatch(
            timestamps=[0.0],
            temperature=[37.0],
            dissolved_oxygen=[80.0],
        )
        with pytest.raises(AttributeError):
            batch.timestamps = np.array([1.0])  # type: ignore[misc]

    def test_mismatched_lengths_raise(self) -> None:
        with pytest.raises(ValueError):
            TelemetryBatch(
                timestamps=[0.0, 1.0],
                temperature=[20.0],
                dissolved_oxygen=[50.0, 55.0],
            )

    def test_size_matches_array_length(self) -> None:
        batch = TelemetryBatch(
            timestamps=np.arange(5, dtype=np.float64),
            temperature=np.zeros(5, dtype=np.float64),
            dissolved_oxygen=np.zeros(5, dtype=np.float64),
        )
        assert batch.size == 5

    def test_nan_preserved(self) -> None:
        batch = TelemetryBatch(
            timestamps=[0.0, 1.0, 2.0],
            temperature=[37.0, 37.0, 37.0],
            dissolved_oxygen=[80.0, math.nan, 85.0],
        )
        assert math.isnan(float(batch.dissolved_oxygen[1]))


class TestTelemetrySnapshot:
    def test_snapshot_fields(self) -> None:
        batch = TelemetryBatch(
            timestamps=[0.0, 1.0],
            temperature=[20.0, 20.0],
            dissolved_oxygen=[50.0, 55.0],
        )
        snap = TelemetrySnapshot(batch=batch, kla_median=0.123, batch_id=7)
        assert snap.batch is batch
        assert snap.kla_median == pytest.approx(0.123)
        assert snap.batch_id == 7

    def test_snapshot_is_frozen(self) -> None:
        batch = TelemetryBatch(
            timestamps=[0.0], temperature=[0.0], dissolved_oxygen=[0.0]
        )
        snap = TelemetrySnapshot(batch=batch, kla_median=0.0, batch_id=1)
        with pytest.raises(AttributeError):
            snap.kla_median = 99.0
