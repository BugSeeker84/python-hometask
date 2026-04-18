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