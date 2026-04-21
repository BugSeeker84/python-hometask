# Technical Challenge: Core Telemetry & Kinetics Engine

## Delivery Method

1. Download and use the attached Git skeleton (contains a `.devcontainer` configuration, a `requirements.txt`, and a `seed_data.py` script).
2. Commit locally.
3. Submit a Zip archive via email.

## Scenario

We are re-architecting the core computational engine that monitors our continuous-flow bioreactors. The legacy system relies on sluggish native Python loops, is tightly coupled, and suffers from memory bloat during long production runs.

Your task is to design and implement the new `CoreKineticsEngine`. It must ingest a continuous time-series stream of sensor telemetry (pH, Temperature, Dissolved Oxygen), calculate mathematically complex derived metrics, and broadcast these state changes to diverse downstream consumers (e.g., a `YieldDashboard`, a `CriticalAlarmsSubsystem`, and a `DataLogger`) without knowing the implementation details of those consumers.

## Objective

Design a purely Pythonic, high-performance system that decouples the telemetry ingestion from the downstream consumers, while rigorously managing memory lifecycle and enforcing strict vectorization for heavy math.

## Requirements

### Functional

1. **The Architecture:** Provide a `design.md` file containing a Mermaid.js UML class diagram outlining your architecture. We expect to see considered use of Abstract Base Classes (ABCs), `typing.Protocol`, and Mixins.
   > Hint: How will you decouple the central telemetry stream from the diverse subsystems that need to react to it automatically?
2. **The Event Flow:** When the central engine ingests a new batch of telemetry, the downstream subsystems must automatically react to the updated state.
3. **The Heavy Calculation:** Implement a derived metric called the [*Volumetric Mass-Transfer Coefficient (kLa)*](./docs/VolumetricMassTransferCoefficient.md). This calculation requires:
   - Numerical interpolation using `scipy` (handling `NaN` gaps in the sensor data).
   - Vectorized computation using `numpy` and/or `pandas`
     >Strict requirement: NO native Python `for` loops for row-by-row math.
   - A caching/memoization strategy so this heavy mathematical operation is only computed lazily when boundary conditions actually change.
4. **Immutability & Safety:** State must be passed to the downstream subsystems using strictly immutable data structures.

### Non-Functional

- **Type Safety:** 100% strict `mypy` compliance. No `# type: ignore` permitted in the core logic.
- **Memory Management:** Because this worker runs indefinitely, memory leaks are catastrophic. Structure your registry of downstream consumers so that if a subsystem crashes or is deleted from memory, it does not leave a dangling reference in the core engine. Utilize `__slots__` where appropriate.
- **Performance:** Processing a batch of 10,000 telemetry rows and notifying all observers must execute in **<10ms**.
- **Git Hygiene:** We will analyze your `.git` history. We expect atomic, logical commits that tell the story of your development process.

### Submission & Grading

Your solution must run within the `.devcontainer`. You may adjust the `requirements.txt` and container configuration as needed.

Ensure your `Makefile` contains:

- `make generate-data` (Runs the included `seed_data.py` to generate `telemetry_10k.csv`).
- `make lint` (Runs Ruff and Mypy strict).
- `make test` (Runs your pytest suite).
- `make run-benchmark` (Ingests the CSV, executes the pipeline, and prints a **strictly formatted JSON** to `stdout` containing: `{"total_time_ms": <float>, "max_memory_mb": <float>, "kLa_final_value": <float>}`).

---

## Running and testing

Everything below is what I (the candidate) added. The spec above is
unchanged.

### The short version

Inside the devcontainer:

```bash
make generate-data
make lint
make test
make run-benchmark
```

If you're running locally instead (Python 3.13+), it's the same four
targets — just create a venv and install `requirements.txt` first, and
point `run-benchmark` at your own CSV path because `seed_data.py`
writes to the absolute devcontainer path `/app/data/...`.

### Local setup (step by step)

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

`scripts/seed_data.py` hard-codes the devcontainer path, so if you're
not in the container the simplest way to get a CSV is to reuse the
test helper:

```bash
python -c "from tests.test_benchmark import _write_large_csv; \
           from pathlib import Path; \
           _write_large_csv(Path('data/telemetry_10k.csv'))"
```

Then run the benchmark against that file:

```bash
make run-benchmark CSV=data/telemetry_10k.csv
```

### What the targets do

- `make generate-data` runs `scripts/seed_data.py` to produce the
  10,000-row synthetic CSV.
- `make lint` runs `ruff check src tests` and `mypy --strict src`. The
  whole project is expected to be clean with no warnings.
- `make test` runs the pytest suite — 54 cases covering the kLa math,
  interpolation, cache, engine, observer weak-refs, exception
  isolation, the three subsystems, CSV ingest, and the benchmark
  wiring. There's also a performance test that asserts the 10k-row
  pipeline stays under the 10 ms budget.
- `make run-benchmark` loads the CSV, wires up the three reference
  subsystems, runs one ingest, and prints the single-line JSON that
  the grading README asks for.

### What you'll see

```bash
$ make run-benchmark CSV=data/telemetry_10k.csv
{"total_time_ms": 1.67, "max_memory_mb": 0.85, "kLa_final_value": -0.37...}
```

Three numbers:

- `total_time_ms` — ingest + broadcast on the 10k-row batch. The
  SLA is 10 ms; on my laptop it sits around 1.7 ms.
- `max_memory_mb` — tracemalloc peak for the same pipeline run.
- `kLa_final_value` — median of the instantaneous $k_L a$ values.

Timing and memory are measured in two separate runs on purpose, so the
tracemalloc overhead doesn't inflate the timing number.

### Where things live

All the core code is under `src/core_kinetics/`. The engine itself is
in `engine.py`, the kLa math and the cache in `kinetics.py`, and the
three reference subsystems in `subsystems.py`. The immutable data
classes are in `snapshot.py`, the Protocol + ABC in `protocols.py` and
`base.py` respectively, and the CSV loader in `ingest.py`. The
benchmark CLI (what `make run-benchmark` invokes) is
`benchmark.py` — run it directly with
`python -m core_kinetics.benchmark path/to.csv` if you want.

Tests are under `tests/`, one file per module plus a shared
`conftest.py` for fixtures. If you want the reasoning behind any of
the less obvious choices — the WeakSet registry, the traceback-string
workaround, the boundary-fingerprint cache — that's all in
`design.md`.
