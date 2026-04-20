"""The publish/subscribe hub that ties telemetry to downstream subsystems.

- owns ``KineticsCalculator`` and delegates kLa math
- keeps its observer registry in a ``WeakSet`` 
- isolates observer exceptions 
"""

from __future__ import annotations

import logging
import traceback
import weakref
from types import MappingProxyType
from typing import Final

from core_kinetics.kinetics import KineticsCalculator
from core_kinetics.protocols import TelemetryObserver
from core_kinetics.snapshot import TelemetryBatch, TelemetrySnapshot

_log: Final[logging.Logger] = logging.getLogger(__name__)


class CoreKineticsEngine:

    __slots__ = (
        "__weakref__",
        "_batch_counter",
        "_kinetics",
        "_observer_errors",
        "_observers",
    )

    def __init__(self) -> None:
        self._observers: weakref.WeakSet[TelemetryObserver] = weakref.WeakSet()
        self._kinetics: KineticsCalculator = KineticsCalculator()
        self._batch_counter: int = 0
        self._observer_errors: dict[int, int] = {}

    # Subscription management
    def register(self, observer: TelemetryObserver) -> None:
        self._observers.add(observer)

    def unregister(self, observer: TelemetryObserver) -> None:
        self._observers.discard(observer)

    @property
    def observer_count(self) -> int:
        return len(self._observers)

    # Telemetry pipeline
    def ingest(self, batch: TelemetryBatch) -> TelemetrySnapshot:
        self._batch_counter += 1
        kla_median = self._kinetics.compute(batch)
        snapshot = TelemetrySnapshot(
            batch=batch,
            kla_median=kla_median,
            batch_id=self._batch_counter,
        )
        self._broadcast(snapshot)
        return snapshot

    def _broadcast(self, snapshot: TelemetrySnapshot) -> None:
        current = tuple(self._observers)
        for observer in current:
            try:
                observer.on_telemetry(snapshot)
            except Exception:
                observer_id = id(observer)
                self._observer_errors[observer_id] = (
                    self._observer_errors.get(observer_id, 0) + 1
                )
                _log.error(
                    "observer id=%d raised while handling batch %d\n%s",
                    observer_id,
                    snapshot.batch_id,
                    traceback.format_exc(),
                )
        del current

    # Diagnostics
    @property
    def kinetics(self) -> KineticsCalculator:
        return self._kinetics

    @property
    def batch_count(self) -> int:
        return self._batch_counter

    @property
    def observer_error_counts(self) -> MappingProxyType[int, int]:
        """Per-observer error tally (keys are ``id(observer)``)."""
        return MappingProxyType(self._observer_errors)
