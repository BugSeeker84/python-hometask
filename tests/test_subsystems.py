from __future__ import annotations

import math

import numpy as np
import pytest

from core_kinetics.snapshot import TelemetryBatch, TelemetrySnapshot
from core_kinetics.subsystems import (
    CriticalAlarmsSubsystem,
    DataLogger,
    YieldDashboard,
)


def _snapshot(
    kla: float = 0.5,
    batch_id: int = 1,
    *,
    do: float = 80.0,
    temp: float = 37.0,
) -> TelemetrySnapshot:
    batch = TelemetryBatch(
        timestamps=np.array([0.0, 1.0], dtype=np.float64),
        temperature=np.array([temp, temp], dtype=np.float64),
        dissolved_oxygen=np.array([do, do], dtype=np.float64),
    )
    return TelemetrySnapshot(batch=batch, kla_median=kla, batch_id=batch_id)


class TestYieldDashboard:
    def test_latest_kla_tracks_input(self) -> None:
        dash = YieldDashboard()
        dash.on_telemetry(_snapshot(kla=0.3, batch_id=1))
        dash.on_telemetry(_snapshot(kla=0.4, batch_id=2))
        assert dash.latest_kla == pytest.approx(0.4)
        assert dash.latest_batch_id == 2

    def test_rolling_mean_ignores_nan(self) -> None:
        dash = YieldDashboard()
        dash.on_telemetry(_snapshot(kla=0.4, batch_id=1))
        dash.on_telemetry(_snapshot(kla=math.nan, batch_id=2))
        dash.on_telemetry(_snapshot(kla=0.6, batch_id=3))
        assert dash.rolling_mean_kla == pytest.approx(0.5)

    def test_history_limit_is_enforced(self) -> None:
        dash = YieldDashboard(history_limit=2)
        for i in range(5):
            dash.on_telemetry(_snapshot(kla=float(i), batch_id=i))
        assert dash.rolling_mean_kla == pytest.approx(3.5)

    def test_rejects_zero_history(self) -> None:
        with pytest.raises(ValueError):
            YieldDashboard(history_limit=0)


class TestCriticalAlarmsSubsystem:
    def test_low_do_triggers_alarm(self) -> None:
        alarms = CriticalAlarmsSubsystem(low_do_threshold=30.0)
        alarms.on_telemetry(_snapshot(do=15.0))
        assert alarms.alarms
        assert "LOW_DO" in alarms.alarms[0]

    def test_high_temp_triggers_alarm(self) -> None:
        alarms = CriticalAlarmsSubsystem(high_temp_threshold=40.0)
        alarms.on_telemetry(_snapshot(temp=42.0))
        assert alarms.alarms
        assert "HIGH_TEMP" in alarms.alarms[0]

    def test_nominal_telemetry_silent(self) -> None:
        alarms = CriticalAlarmsSubsystem()
        alarms.on_telemetry(_snapshot(do=80.0, temp=37.0))
        assert alarms.alarms == ()

    def test_nan_do_is_ignored(self) -> None:
        alarms = CriticalAlarmsSubsystem(low_do_threshold=30.0)
        batch = TelemetryBatch(
            timestamps=[0.0, 1.0],
            temperature=[37.0, 37.0],
            dissolved_oxygen=[math.nan, math.nan],
        )
        alarms.on_telemetry(TelemetrySnapshot(batch=batch, kla_median=0.0, batch_id=1))
        assert alarms.alarms == ()

    def test_clear(self) -> None:
        alarms = CriticalAlarmsSubsystem(low_do_threshold=50.0)
        alarms.on_telemetry(_snapshot(do=10.0))
        alarms.clear()
        assert alarms.alarms == ()


class TestDataLogger:
    def test_counts_batches_and_rows(self) -> None:
        logger = DataLogger()
        logger.on_telemetry(_snapshot())
        logger.on_telemetry(_snapshot(batch_id=2))
        assert logger.batch_count == 2
        assert logger.total_rows == 4

    def test_last_snapshot_is_retained(self) -> None:
        logger = DataLogger()
        snap = _snapshot(batch_id=7)
        logger.on_telemetry(snap)
        assert logger.last_snapshot is snap


def test_subsystems_use_slots() -> None:
    """Each subsystem must avoid a ``__dict__`` to honour the memory budget."""
    for cls in (YieldDashboard, CriticalAlarmsSubsystem, DataLogger):
        instance = cls()
        assert not hasattr(instance, "__dict__"), (
            f"{cls.__name__} leaked a __dict__; __slots__ not wired correctly"
        )
