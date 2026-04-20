"""
    Concrete downstream subsystems that consume engine broadcasts.
"""

from __future__ import annotations

from collections import deque
from typing import Final

import numpy as np

from core_kinetics.base import AbstractTelemetryObserver
from core_kinetics.snapshot import TelemetrySnapshot

DEFAULT_HISTORY: Final[int] = 256


class YieldDashboard(AbstractTelemetryObserver):
    """Surfaces the current and rolling kLa to operator dashboards."""

    __slots__ = ("_history", "_latest_batch_id", "_latest_kla")

    def __init__(self, history_limit: int = DEFAULT_HISTORY) -> None:
        if history_limit <= 0:
            raise ValueError("history_limit must be positive")
        self._latest_kla: float = float("nan")
        self._latest_batch_id: int = 0
        self._history: deque[float] = deque(maxlen=history_limit)

    def on_telemetry(self, snapshot: TelemetrySnapshot) -> None:
        self._latest_kla = snapshot.kla_median
        self._latest_batch_id = snapshot.batch_id
        self._history.append(snapshot.kla_median)

    @property
    def latest_kla(self) -> float:
        return self._latest_kla

    @property
    def latest_batch_id(self) -> int:
        return self._latest_batch_id

    @property
    def rolling_mean_kla(self) -> float:
        if not self._history:
            return float("nan")
        arr = np.fromiter(self._history, dtype=np.float64, count=len(self._history))
        finite = arr[np.isfinite(arr)]
        if finite.size == 0:
            return float("nan")
        return float(np.mean(finite))


class CriticalAlarmsSubsystem(AbstractTelemetryObserver):
    """Raises alarm events when sensor thresholds are breached."""

    __slots__ = ("_alarms", "_high_temp_threshold", "_low_do_threshold")

    def __init__(
        self,
        *,
        low_do_threshold: float = 20.0,
        high_temp_threshold: float = 42.0,
    ) -> None:
        self._low_do_threshold = low_do_threshold
        self._high_temp_threshold = high_temp_threshold
        self._alarms: list[str] = []

    def on_telemetry(self, snapshot: TelemetrySnapshot) -> None:
        batch = snapshot.batch
        do = batch.dissolved_oxygen
        valid_do = do[np.isfinite(do)]
        if valid_do.size and float(valid_do.min()) < self._low_do_threshold:
            self._alarms.append(
                f"batch={snapshot.batch_id} LOW_DO={float(valid_do.min()):.2f}"
            )
        temp = batch.temperature
        if temp.size and float(temp.max()) > self._high_temp_threshold:
            self._alarms.append(
                f"batch={snapshot.batch_id} HIGH_TEMP={float(temp.max()):.2f}"
            )

    @property
    def alarms(self) -> tuple[str, ...]:
        return tuple(self._alarms)

    def clear(self) -> None:
        self._alarms.clear()


class DataLogger(AbstractTelemetryObserver):
    """Keeps a lightweight audit trail of every batch the engine emits."""

    __slots__ = ("_batch_count", "_last_snapshot", "_total_rows")

    def __init__(self) -> None:
        self._batch_count: int = 0
        self._total_rows: int = 0
        self._last_snapshot: TelemetrySnapshot | None = None

    def on_telemetry(self, snapshot: TelemetrySnapshot) -> None:
        self._batch_count += 1
        self._total_rows += snapshot.batch.size
        self._last_snapshot = snapshot

    @property
    def batch_count(self) -> int:
        return self._batch_count

    @property
    def total_rows(self) -> int:
        return self._total_rows

    @property
    def last_snapshot(self) -> TelemetrySnapshot | None:
        return self._last_snapshot
