# Design Notes

These are the notes I wrote while working through the challenge. The
short version: the engine is a classic observer/pub-sub with a bit of
extra care taken around memory lifetime, immutability, and the one
piece of heavy math it actually has to do.

## What the engine is for

A continuous-flow bioreactor produces a stream of telemetry forever.
The old system ran a big Python loop per row and was wired directly to
every consumer, so adding a new dashboard meant editing the ingest
path. I wanted a core that:

- ingests a batch of rows and fans it out to whoever's listening,
- computes the expensive derived metric (kLa) once per batch,
- never leaks memory when a consumer dies,
- never lets a consumer touch the raw arrays.

Everything below is just the answers to those four questions.

## Class diagram

```mermaid
classDiagram
    direction LR

    class TelemetryObserver {
        <<Protocol>>
        +on_telemetry(snapshot) None
    }

    class AbstractTelemetryObserver {
        <<ABC>>
        +on_telemetry(snapshot)* None
    }

    class _SlotsReprMixin {
        <<Mixin>>
        +__repr__() str
    }

    class YieldDashboard {
        -_latest_kla
        -_history: deque
        +on_telemetry()
        +latest_kla
        +rolling_mean_kla
    }

    class CriticalAlarmsSubsystem {
        -_alarms: list
        -_low_do_threshold
        -_high_temp_threshold
        +on_telemetry()
        +alarms
    }

    class DataLogger {
        -_batch_count
        -_total_rows
        +on_telemetry()
    }

    class CoreKineticsEngine {
        -_observers: WeakSet
        -_kinetics: KineticsCalculator
        -_batch_counter
        +register(observer)
        +unregister(observer)
        +ingest(batch) TelemetrySnapshot
    }

    class KineticsCalculator {
        -_fingerprint
        -_cached_kla
        +compute(batch) float
        +invalidate()
    }

    class TelemetryBatch {
        <<frozen>>
        +timestamps (readonly)
        +temperature (readonly)
        +dissolved_oxygen (readonly)
    }

    class TelemetrySnapshot {
        <<frozen>>
        +batch
        +kla_median
        +batch_id
    }

    AbstractTelemetryObserver --|> _SlotsReprMixin
    AbstractTelemetryObserver ..|> TelemetryObserver
    YieldDashboard --|> AbstractTelemetryObserver
    CriticalAlarmsSubsystem --|> AbstractTelemetryObserver
    DataLogger --|> AbstractTelemetryObserver

    CoreKineticsEngine o--> "weak *" TelemetryObserver : notifies
    CoreKineticsEngine *--> KineticsCalculator : owns
    CoreKineticsEngine ..> TelemetryBatch : ingests
    CoreKineticsEngine ..> TelemetrySnapshot : emits
    TelemetrySnapshot *--> TelemetryBatch : wraps
    KineticsCalculator ..> TelemetryBatch : reads
```

## What happens on an ingest

```mermaid
sequenceDiagram
    participant Src as Telemetry source
    participant Eng as Engine
    participant Kin as KineticsCalculator
    participant Obs as Observers

    Src->>Eng: ingest(batch)
    Eng->>Kin: compute(batch)
    alt fingerprint matches last batch
        Kin-->>Eng: cached kLa
    else new boundaries
        Kin->>Kin: interp + vectorised rate + median
        Kin-->>Eng: fresh kLa
    end
    Eng->>Eng: build immutable snapshot
    Eng-->>Obs: on_telemetry(snapshot)  (fan-out)
    Eng-->>Src: snapshot
```

## The bits that aren't obvious

### Protocol *and* ABC, not one or the other

The engine only depends on `TelemetryObserver`, a `typing.Protocol`.
That means anyone can plug a class in as long as it has
`on_telemetry(snapshot)` — no inheritance required, which matters if a
team wants to wire an existing consumer in without refactoring it.

The three subsystems I shipped do inherit from
`AbstractTelemetryObserver` though, because I wanted one place to keep
the `__weakref__` slot declaration and a readable repr for slotted
classes. So: Protocol for the contract, ABC for the shared plumbing.
Either is fine on its own; I just think both together reads cleanly.

### The WeakSet registry

This is the part I spent the most time thinking about. The brief says
the worker runs forever, so if a subsystem crashes or gets replaced, I
can't leave a dangling reference inside the engine. `weakref.WeakSet`
does exactly what I want — the moment the rest of the system drops a
subsystem, the next GC pass removes it from my registry too.

One subtle gotcha: the first version of my broadcast loop used
`logger.exception(...)` to log observer faults, which attaches
`exc_info` to the `LogRecord`. That traceback keeps the frame alive,
and the frame keeps the observer alive, and suddenly the WeakSet isn't
weak anymore. I spotted this when a test that dropped a crashed
observer showed `observer_count == 1` after `gc.collect()`. The fix is
in `engine.py`: format the traceback into a string with
`traceback.format_exc()` before logging, so the record carries a
harmless string instead of a live frame. The test for this is
`tests/test_engine.py::TestWeakRegistry::test_crashed_observer_does_not_leak`.

### Immutable snapshots, literally

`TelemetryBatch` and `TelemetrySnapshot` are `attrs.frozen`, so nobody
can reassign a field. That's the easy half. The harder half is that a
`frozen` class can still hand out a mutable numpy array, so I call
`setflags(write=False)` on every array in the batch converter. An
observer that tries `snapshot.batch.timestamps[0] = 999` gets a
`ValueError` from numpy, which is what we want.

I always copy the input in the converter rather than reusing the
caller's buffer, because otherwise I'd be silently making *their*
array read-only too, which would be a surprising side-effect.

### The kLa cache

The brief says "compute lazily when boundary conditions actually
change". I read that as a nudge toward the ODE sense of "boundary
conditions": the first and last samples of the batch. So the cache key
is a cheap O(1) fingerprint — length plus first/last of timestamp,
temp, and DO. If the same boundaries come through again, we return
the cached value.

The cache is one-slot on purpose. In the expected call pattern the
engine sees a steady stream of new batches, so a large LRU would cost
memory without ever getting a useful hit. A single slot short-circuits
exactly the one case we care about (re-requesting the latest batch)
and costs nothing when the batch is genuinely new.

### No row loops in the math path

`kinetics.instantaneous_kla` does the whole thing in three numpy
expressions — `np.diff` on timestamps, slicing `[:-1]` / `[1:]` to get
the previous/current samples, and then `np.log` / `np.power` on whole
arrays. Interpolation is `scipy.interpolate.interp1d` because the
brief specifically asked for scipy; `numpy.interp` would work too but
I wanted to stay inside the spec.

Observed end-to-end on a 10,000-row batch: about 1.7 ms including
broadcast to all three subsystems, with ~0.85 MB peak tracemalloc. The
SLA was 10 ms, so there's plenty of headroom.

### One observer shouldn't poison the others

`_broadcast` wraps each `observer.on_telemetry(snapshot)` call in its
own `try/except`. If one raises, we bump a per-observer error counter
and log it, then carry on with the rest. The error count is exposed
via `observer_error_counts` so an oncall engineer can see at a glance
which consumer has been misbehaving.

## Typing

The whole `src/` tree is `mypy --strict` clean with no `# type:
ignore` anywhere in the core logic. scipy's stubs are incomplete, so I
handle that in `pyproject.toml` with a narrow
`ignore_missing_imports` for `scipy.*` and one `cast` at the scipy
boundary in `kinetics.py`. Same pattern for `pandas.*`, though pandas-
stubs covers most of what I need.

Everywhere else uses `numpy.typing.NDArray[np.float64]` so the shapes
and dtypes travel with the signatures.
