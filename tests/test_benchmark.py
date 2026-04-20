from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
import pytest

from core_kinetics.benchmark import main, run_benchmark


def _write_large_csv(path: Path, n: int = 10_000) -> None:
    rng = np.random.default_rng(42)
    i = np.arange(n, dtype=np.float64)
    timestamps = i * 5.0
    temperature = 37.0 + 0.5 * np.sin(i / 100.0) + rng.uniform(-0.1, 0.1, size=n)
    do_base = 60.0 + 30.0 * np.cos(i / 150.0) + rng.uniform(-1.0, 1.0, size=n)
    do = np.clip(do_base, 10.0, 95.0)
    nan_mask = rng.random(n) < 0.05
    lines = ["timestamp,temp,do"]
    for t, tp, d, m in zip(timestamps, temperature, do, nan_mask, strict=True):
        cell = "NaN" if m else f"{d:.4f}"
        lines.append(f"{t:.1f},{tp:.4f},{cell}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture()
def large_csv(tmp_path: Path) -> Path:
    csv = tmp_path / "telemetry_10k.csv"
    _write_large_csv(csv)
    return csv


def test_run_benchmark_returns_expected_keys(large_csv: Path) -> None:
    payload = run_benchmark(large_csv)
    assert set(payload) == {"total_time_ms", "max_memory_mb", "kLa_final_value"}
    assert payload["total_time_ms"] >= 0.0
    assert payload["max_memory_mb"] > 0.0


def test_main_emits_single_line_json(
    large_csv: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    rc = main([str(large_csv)])
    assert rc == 0
    out = capsys.readouterr().out.strip()
    parsed = json.loads(out)
    assert set(parsed) == {"total_time_ms", "max_memory_mb", "kLa_final_value"}
    assert out.count("\n") == 0


def test_main_handles_stdout_stream(large_csv: Path) -> None:
    buf = io.StringIO()
    import contextlib

    with contextlib.redirect_stdout(buf):
        main([str(large_csv)])
    text = buf.getvalue()
    assert text.startswith("{") and text.rstrip().endswith("}")
