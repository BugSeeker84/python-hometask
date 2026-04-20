"""CSV ingest helpers converting on-disk telemetry into ``TelemetryBatch``."""

from __future__ import annotations

from pathlib import Path
from typing import Final, cast

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from core_kinetics.snapshot import TelemetryBatch

_REQUIRED_COLUMNS: Final[tuple[str, ...]] = ("timestamp", "temp", "do")


def _column_to_float64(frame: pd.DataFrame, column: str) -> NDArray[np.float64]:
    series = frame[column]
    return cast(NDArray[np.float64], series.to_numpy(dtype=np.float64, copy=True))


def load_csv_batch(path: str | Path) -> TelemetryBatch:
    """Load a CSV file produced by ``scripts/seed_data.py`` into a batch.
    """
    csv_path = Path(path)
    if not csv_path.is_file():
        raise FileNotFoundError(f"telemetry CSV not found: {csv_path}")

    frame = pd.read_csv(
        csv_path,
        dtype={"timestamp": "float64", "temp": "float64", "do": "float64"},
        na_values=["NaN", "nan", ""],
        keep_default_na=True,
    )

    missing = [column for column in _REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError(f"telemetry CSV is missing required columns: {missing}")

    return TelemetryBatch(
        timestamps=_column_to_float64(frame, "timestamp"),
        temperature=_column_to_float64(frame, "temp"),
        dissolved_oxygen=_column_to_float64(frame, "do"),
    )
