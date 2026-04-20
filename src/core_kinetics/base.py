# Abstract base class and mixins for concrete observer.
from __future__ import annotations

from abc import ABC, abstractmethod

from core_kinetics.snapshot import TelemetrySnapshot


class _SlotsReprMixin:

    __slots__ = ()

    def __repr__(self) -> str:
        parts: list[str] = []
        seen: set[str] = set()
        for klass in type(self).__mro__:
            raw = getattr(klass, "__slots__", ())
            names: tuple[str, ...] = (
                (raw,) if isinstance(raw, str) else tuple(str(item) for item in raw)
            )
            for name in names:
                if name.startswith("_") or name in seen:
                    continue
                seen.add(name)
                if hasattr(self, name):
                    parts.append(f"{name}={getattr(self, name)!r}")
        return f"{type(self).__name__}({', '.join(parts)})"


class AbstractTelemetryObserver(_SlotsReprMixin, ABC):
    __slots__ = ("__weakref__",)

    @abstractmethod
    def on_telemetry(self, snapshot: TelemetrySnapshot) -> None:
        """React to an engine broadcast."""
        raise NotImplementedError
