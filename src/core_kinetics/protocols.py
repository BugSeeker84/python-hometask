# Structural contract for anything that want to react to telemetry.

from __future__ import annotations

from typing import Protocol, runtime_checkable

from core_kinetics.snapshot import TelemetrySnapshot


@runtime_checkable
class TelemetryObserver(Protocol):
    def on_telemetry(self, snapshot: TelemetrySnapshot) -> None:
        """
            React to a new engine-broadcast snapshot.
        """
        ...
