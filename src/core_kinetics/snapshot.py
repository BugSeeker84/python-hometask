"""
Immutable data containers passed from the engine to observers.
"""

from __future__ import annotations

import attrs
import numpy as np
from numpy.typing import ArrayLike, NDArray

Float64Array = NDArray[np.float64]


def _as_readonly_float64(value: ArrayLike) -> Float64Array:
    # Normalise input sequence to contiguous.
    arr: Float64Array = np.array(value, dtype=np.float64, copy=True, order="C")
    arr.setflags(write=False)
    return arr


@attrs.frozen(slots=True, weakref_slot=False, eq=False)
class TelemetryBatch:

    # A raw, immutable window of bioreactor sensor telemetry.
    timestamps: Float64Array = attrs.field(converter=_as_readonly_float64)
    temperature: Float64Array = attrs.field(converter=_as_readonly_float64)
    dissolved_oxygen: Float64Array = attrs.field(converter=_as_readonly_float64)

    def __attrs_post_init__(self) -> None:
        n = int(self.timestamps.shape[0])
        if int(self.temperature.shape[0]) != n or int(self.dissolved_oxygen.shape[0]) != n:
            raise ValueError(
                "TelemetryBatch arrays must share the same length "
                f"(got timestamps={self.timestamps.shape[0]}, "
                f"temperature={self.temperature.shape[0]}, "
                f"dissolved_oxygen={self.dissolved_oxygen.shape[0]})"
            )

    @property
    def size(self) -> int:
        return int(self.timestamps.shape[0])


@attrs.frozen(slots=True, weakref_slot=False, eq=False)
class TelemetrySnapshot:

    # Immutable bundle broadcast to every registered observer.
    batch: TelemetryBatch
    kla_median: float
    batch_id: int
