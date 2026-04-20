from __future__ import annotations

import gc
from typing import Final

import numpy as np

from core_kinetics.base import AbstractTelemetryObserver
from core_kinetics.engine import CoreKineticsEngine
from core_kinetics.snapshot import TelemetryBatch, TelemetrySnapshot
from core_kinetics.subsystems import DataLogger, YieldDashboard


class _Recorder(AbstractTelemetryObserver):
    __slots__ = ("received",)

    def __init__(self) -> None:
        self.received: list[int] = []

    def on_telemetry(self, snapshot: TelemetrySnapshot) -> None:
        self.received.append(snapshot.batch_id)


class _ExplodingObserver(AbstractTelemetryObserver):
    __slots__ = ("calls",)

    def __init__(self) -> None:
        self.calls: int = 0

    def on_telemetry(self, snapshot: TelemetrySnapshot) -> None:
        self.calls += 1
        raise RuntimeError("boom")


def _make_batch(n: int = 8) -> TelemetryBatch:
    ts = np.arange(n, dtype=np.float64) * 3600.0
    return TelemetryBatch(
        timestamps=ts,
        temperature=np.full(n, 20.0, dtype=np.float64),
        dissolved_oxygen=np.linspace(50.0, 80.0, n, dtype=np.float64),
    )


class TestRegistration:
    def test_register_then_broadcast(self) -> None:
        engine = CoreKineticsEngine()
        recorder = _Recorder()
        engine.register(recorder)
        engine.ingest(_make_batch())
        assert recorder.received == [1]

    def test_unregister_stops_broadcast(self) -> None:
        engine = CoreKineticsEngine()
        recorder = _Recorder()
        engine.register(recorder)
        engine.unregister(recorder)
        engine.ingest(_make_batch())
        assert recorder.received == []

    def test_observer_count_reports_live_refs(self) -> None:
        engine = CoreKineticsEngine()
        a, b = _Recorder(), _Recorder()
        engine.register(a)
        engine.register(b)
        assert engine.observer_count == 2


class TestWeakRegistry:
    def test_dropped_observer_is_garbage_collected(self) -> None:
        engine = CoreKineticsEngine()
        recorder: _Recorder | None = _Recorder()
        engine.register(recorder)
        assert engine.observer_count == 1
        recorder = None
        gc.collect()
        assert engine.observer_count == 0

    def test_crashed_observer_does_not_leak(self) -> None:
        """A subsystem that explodes mid-broadcast is still gc-eligible."""
        engine = CoreKineticsEngine()
        blower: _ExplodingObserver | None = _ExplodingObserver()
        engine.register(blower)
        engine.ingest(_make_batch())
        assert blower is not None
        assert blower.calls == 1
        blower = None
        gc.collect()
        assert engine.observer_count == 0


class TestBroadcastIsolation:
    def test_observer_exception_does_not_stop_peers(self) -> None:
        engine = CoreKineticsEngine()
        good = _Recorder()
        bad = _ExplodingObserver()
        also_good = _Recorder()
        engine.register(good)
        engine.register(bad)
        engine.register(also_good)
        engine.ingest(_make_batch())
        assert good.received == [1]
        assert also_good.received == [1]
        assert engine.observer_error_counts[id(bad)] == 1


class TestPipelineWiring:
    def test_reference_subsystems_all_receive(self) -> None:
        engine = CoreKineticsEngine()
        dashboard = YieldDashboard()
        logger = DataLogger()
        engine.register(dashboard)
        engine.register(logger)
        engine.ingest(_make_batch())
        assert logger.batch_count == 1
        assert not np.isnan(dashboard.latest_kla)

    def test_cache_kicks_in_on_repeat_batch(self) -> None:
        engine = CoreKineticsEngine()
        batch = _make_batch()
        engine.ingest(batch)
        engine.ingest(batch)
        assert engine.kinetics.hits == 1
        assert engine.kinetics.misses == 1

    def test_batch_counter_advances(self) -> None:
        engine = CoreKineticsEngine()
        for _ in range(3):
            engine.ingest(_make_batch())
        assert engine.batch_count == 3


MAX_PIPELINE_MS: Final[float] = 10.0


def test_performance_budget(synthetic_large_batch: TelemetryBatch) -> None:
    """End-to-end 10k-row ingest + notify must stay under the SLA."""
    import time

    engine = CoreKineticsEngine()
    dashboard = YieldDashboard()
    logger = DataLogger()
    engine.register(dashboard)
    engine.register(logger)

    engine.ingest(synthetic_large_batch)
    engine.kinetics.invalidate()

    start = time.perf_counter()
    engine.ingest(synthetic_large_batch)
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    assert elapsed_ms < MAX_PIPELINE_MS, (
        f"pipeline took {elapsed_ms:.2f}ms (budget {MAX_PIPELINE_MS}ms)"
    )
