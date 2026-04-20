from __future__ import annotations

import math

import numpy as np
import pytest

from core_kinetics.kinetics import (
    C_STAR,
    KineticsCalculator,
    aggregate_kla,
    compute_kla,
    fingerprint,
    instantaneous_kla,
    interpolate_dissolved_oxygen,
)
from core_kinetics.snapshot import TelemetryBatch


class TestInterpolation:
    def test_fills_interior_nan(self, batch_with_nan: TelemetryBatch) -> None:
        filled = interpolate_dissolved_oxygen(
            batch_with_nan.timestamps, batch_with_nan.dissolved_oxygen
        )
        np.testing.assert_allclose(filled, [10.0, 20.0, 30.0, 40.0])

    def test_without_nan_is_identity(self) -> None:
        ts = np.array([0.0, 1.0, 2.0], dtype=np.float64)
        do = np.array([10.0, 20.0, 30.0], dtype=np.float64)
        filled = interpolate_dissolved_oxygen(ts, do)
        np.testing.assert_array_equal(filled, do)

    def test_all_nan_raises(self) -> None:
        ts = np.array([0.0, 1.0], dtype=np.float64)
        do = np.array([math.nan, math.nan], dtype=np.float64)
        with pytest.raises(ValueError):
            interpolate_dissolved_oxygen(ts, do)

    def test_edge_nan_extrapolated(self) -> None:
        ts = np.array([0.0, 1.0, 2.0, 3.0], dtype=np.float64)
        do = np.array([math.nan, 10.0, 20.0, math.nan], dtype=np.float64)
        filled = interpolate_dissolved_oxygen(ts, do)
        # Leading/trailing NaNs are linearly extrapolated from the slope (10/step).
        np.testing.assert_allclose(filled, [0.0, 10.0, 20.0, 30.0])


class TestKlaMath:
    def test_known_answer_at_reference_temp(self, simple_batch: TelemetryBatch) -> None:
        # Analytic expected value: (ln(50) - ln(40)) / 1h * 1.024^0 = ln(5/4).
        expected = math.log(5 / 4)
        assert compute_kla(simple_batch) == pytest.approx(expected, rel=1e-12)

    def test_temperature_correction_applies(self) -> None:
        # At T_curr = 30C the kLa should be multiplied by 1.024^10.
        batch = TelemetryBatch(
            timestamps=[0.0, 3600.0],
            temperature=[20.0, 30.0],
            dissolved_oxygen=[50.0, 60.0],
        )
        base = math.log(5 / 4)
        expected = base * (1.024**10)
        assert compute_kla(batch) == pytest.approx(expected, rel=1e-12)

    def test_instantaneous_length_is_n_minus_one(self, simple_batch: TelemetryBatch) -> None:
        arr = instantaneous_kla(
            simple_batch.timestamps,
            simple_batch.temperature,
            simple_batch.dissolved_oxygen,
        )
        assert arr.shape == (simple_batch.size - 1,)

    def test_single_row_returns_empty(self) -> None:
        arr = instantaneous_kla(
            np.array([0.0], dtype=np.float64),
            np.array([20.0], dtype=np.float64),
            np.array([50.0], dtype=np.float64),
        )
        assert arr.shape == (0,)

    def test_aggregate_excludes_non_finite(self) -> None:
        mixed = np.array([1.0, math.inf, -math.inf, math.nan, 3.0], dtype=np.float64)
        assert aggregate_kla(mixed) == pytest.approx(2.0)

    def test_aggregate_all_non_finite_is_nan(self) -> None:
        arr = np.array([math.inf, math.nan], dtype=np.float64)
        assert math.isnan(aggregate_kla(arr))

    def test_rejects_saturation_boundary(self) -> None:
        # c == C* collapses log(C* - c) to -inf
        batch = TelemetryBatch(
            timestamps=[0.0, 3600.0, 7200.0, 10800.0],
            temperature=[20.0, 20.0, 20.0, 20.0],
            dissolved_oxygen=[50.0, 60.0, C_STAR, 70.0],
        )
        value = compute_kla(batch)
        assert math.isfinite(value)
        assert value == pytest.approx(math.log(5 / 4), rel=1e-12)


class TestBoundaryCache:
    def test_identical_batch_hits_cache(self, simple_batch: TelemetryBatch) -> None:
        calc = KineticsCalculator()
        first = calc.compute(simple_batch)
        second = calc.compute(simple_batch)
        assert first == second
        assert calc.hits == 1
        assert calc.misses == 1

    def test_different_boundaries_miss_cache(self, simple_batch: TelemetryBatch) -> None:
        calc = KineticsCalculator()
        calc.compute(simple_batch)
        other = TelemetryBatch(
            timestamps=[0.0, 3600.0],
            temperature=[20.0, 20.0],
            dissolved_oxygen=[50.0, 70.0],
        )
        calc.compute(other)
        assert calc.misses == 2
        assert calc.hits == 0

    def test_invalidate_resets_cache(self, simple_batch: TelemetryBatch) -> None:
        calc = KineticsCalculator()
        calc.compute(simple_batch)
        calc.invalidate()
        calc.compute(simple_batch)
        assert calc.misses == 2

    def test_fingerprint_stable(self, simple_batch: TelemetryBatch) -> None:
        assert fingerprint(simple_batch) == fingerprint(simple_batch)

    def test_fingerprint_handles_nan_do(self) -> None:
        batch = TelemetryBatch(
            timestamps=[0.0, 1.0],
            temperature=[20.0, 20.0],
            dissolved_oxygen=[math.nan, 50.0],
        )
        fp_a = fingerprint(batch)
        fp_b = fingerprint(batch)
        assert fp_a == fp_b
