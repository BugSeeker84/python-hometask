# End-to-end benchmark CLI.

from __future__ import annotations

import argparse
import json
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Final

from core_kinetics.engine import CoreKineticsEngine
from core_kinetics.ingest import load_csv_batch
from core_kinetics.snapshot import TelemetryBatch
from core_kinetics.subsystems import (
    CriticalAlarmsSubsystem,
    DataLogger,
    YieldDashboard,
)

DEFAULT_CSV: Final[Path] = Path("/app/data/telemetry_10k.csv")


def _wire_pipeline() -> tuple[CoreKineticsEngine, YieldDashboard, list[object]]:
    engine = CoreKineticsEngine()
    dashboard = YieldDashboard()
    alarms = CriticalAlarmsSubsystem()
    logger = DataLogger()
    engine.register(dashboard)
    engine.register(alarms)
    engine.register(logger)
    return engine, dashboard, [dashboard, alarms, logger]


def _timing_run(batch: TelemetryBatch) -> tuple[float, float]:
    engine, dashboard, _strong_refs = _wire_pipeline()
    start = time.perf_counter()
    engine.ingest(batch)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    return elapsed_ms, dashboard.latest_kla


def _memory_run(batch: TelemetryBatch) -> float:
    tracemalloc.start()
    try:
        engine, _dashboard, _strong_refs = _wire_pipeline()
        engine.ingest(batch)
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return peak / (1024.0 * 1024.0)


def run_benchmark(csv_path: Path) -> dict[str, float]:
    """Execute full benchmark and return payload as plain dict."""
    batch = load_csv_batch(csv_path)
    elapsed_ms, kla_final = _timing_run(batch)
    peak_mb = _memory_run(batch)
    return {
        "total_time_ms": elapsed_ms,
        "max_memory_mb": peak_mb,
        "kLa_final_value": kla_final,
    }


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "csv",
        nargs="?",
        default=str(DEFAULT_CSV),
        help=f"telemetry CSV path (default: {DEFAULT_CSV})",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_arg_parser().parse_args(argv)
    payload = run_benchmark(Path(args.csv))
    sys.stdout.write(json.dumps(payload, allow_nan=True) + "\n")
    return 0


if __name__ == "__main__": 
    raise SystemExit(main())
