# Vectorised Volumetric Mass-Transfer Coefficient (kLa) pipeline.

from __future__ import annotations

import math
from typing import Final, cast

import attrs
import numpy as np
from numpy.typing import NDArray
from scipy.interpolate import interp1d

from core_kinetics.snapshot import Float64Array, TelemetryBatch

C_STAR: Final[float] = 100.0
"""Saturation DO constant used by the Dynamic Method."""

TEMP_CORRECTION_BASE: Final[float] = 1.024
"""Arrhenius-style temperature correction base (Van't Hoff / 1.024^(T-20))."""

TEMP_REFERENCE_C: Final[float] = 20.0
"""Reference temperature (Celsius) for the temperature correction term."""

SECONDS_PER_HOUR: Final[float] = 3600.0


# Vectorised primitives
def interpolate_dissolved_oxygen(
    timestamps: Float64Array,
    dissolved_oxygen: Float64Array,
) -> Float64Array:
    mask = ~np.isnan(dissolved_oxygen)
    if not bool(mask.any()):
        raise ValueError("cannot interpolate DO: every value is NaN")
    if bool(mask.all()):
        return dissolved_oxygen

    interp = interp1d(
        timestamps[mask],
        dissolved_oxygen[mask],
        kind="linear",
        bounds_error=False,
        fill_value="extrapolate",
        assume_sorted=True,
    )
    filled = cast(NDArray[np.float64], np.asarray(interp(timestamps), dtype=np.float64))
    return filled


def instantaneous_kla(
    timestamps: Float64Array,
    temperature: Float64Array,
    dissolved_oxygen_filled: Float64Array,
) -> Float64Array:
    # Return the per-step kLa array (length N-1, aligned to the current step).
    if timestamps.shape[0] < 2:
        return np.empty(0, dtype=np.float64)

    dt_seconds = np.diff(timestamps)
    dt_hours = dt_seconds / SECONDS_PER_HOUR

    c_prev = dissolved_oxygen_filled[:-1]
    c_curr = dissolved_oxygen_filled[1:]
    t_curr = temperature[1:]

    with np.errstate(divide="ignore", invalid="ignore"):
        log_prev = np.log(C_STAR - c_prev)
        log_curr = np.log(C_STAR - c_curr)
        rate = (log_prev - log_curr) / dt_hours
        correction = np.power(TEMP_CORRECTION_BASE, t_curr - TEMP_REFERENCE_C)
        kla = rate * correction

    return cast(Float64Array, np.asarray(kla, dtype=np.float64))


def aggregate_kla(instantaneous: Float64Array) -> float:
    """Median of the finite instantaneous kLa values; NaN if none survive."""
    if instantaneous.size == 0:
        return float("nan")
    finite = instantaneous[np.isfinite(instantaneous)]
    if finite.size == 0:
        return float("nan")
    return float(np.median(finite))


def compute_kla(batch: TelemetryBatch) -> float:
    """End-to-end kLa pipeline: interpolate - vectorised rate - median."""
    filled = interpolate_dissolved_oxygen(batch.timestamps, batch.dissolved_oxygen)
    instantaneous = instantaneous_kla(batch.timestamps, batch.temperature, filled)
    return aggregate_kla(instantaneous)

# Boundary-condition cache

BoundaryFingerprint = tuple[int, float, float, float, float, float, float]
"""(length, ts_first, ts_last, temp_first, temp_last, do_first, do_last)."""


def _nan_safe(value: float) -> float:
    """Collapse NaN to a deterministic sentinel for fingerprint equality."""
    return value if math.isfinite(value) else float("-inf")


def fingerprint(batch: TelemetryBatch) -> BoundaryFingerprint:

    # Cheap O(1) fingerprint keyed on batch's boundary samples.
    n = int(batch.timestamps.shape[0])
    if n == 0:
        return (0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    ts = batch.timestamps
    tp = batch.temperature
    do = batch.dissolved_oxygen
    return (
        n,
        float(ts[0]),
        float(ts[-1]),
        float(tp[0]),
        float(tp[-1]),
        _nan_safe(float(do[0])),
        _nan_safe(float(do[-1])),
    )


@attrs.define(slots=True, eq=False)
class KineticsCalculator:
    _fingerprint: BoundaryFingerprint | None = attrs.field(default=None, init=False)
    _cached_kla: float = attrs.field(default=float("nan"), init=False)
    _hits: int = attrs.field(default=0, init=False)
    _misses: int = attrs.field(default=0, init=False)

    def compute(self, batch: TelemetryBatch) -> float:
        fp = fingerprint(batch)
        if fp == self._fingerprint:
            self._hits += 1
            return self._cached_kla
        self._misses += 1
        value = compute_kla(batch)
        self._fingerprint = fp
        self._cached_kla = value
        return value

    @property
    def hits(self) -> int:
        return self._hits

    @property
    def misses(self) -> int:
        return self._misses

    def invalidate(self) -> None:
        self._fingerprint = None
        self._cached_kla = float("nan")
