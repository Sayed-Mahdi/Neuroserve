"""Controlled capacity disturbances on the same GPU.

E0 separates two kinds of capacity change:

- **predictable**: the schedule is fixed and known in advance (`periodic`), so a
  predictor *could* know the future in principle;
- **unpredictable**: on/off times are drawn at random (`random`, seeded); the
  schedule is written to the log for analysis but is unknowable to a scheduler
  at run time.

The disturbance is a matrix-multiply loop on the GPU. It changes capacity by
**contention** (and, indirectly, by heat and power draw). That is a different
mechanism from thermal or power throttling under the serving load alone, and
the analysis labels it as such. `preheat` runs the loop flat out for a fixed
time before an experiment, to start from a heat-soaked GPU.

The loop holds a little GPU memory (about 3 * size^2 * 2 bytes); leave room for
it with vLLM's `--gpu-memory-utilization`.
"""

from __future__ import annotations

import argparse
import json
import random
import signal
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Interval:
    start_s: float
    end_s: float


def periodic_schedule(duration_s: float, period_s: float, on_s: float, offset_s: float = 0.0):
    out, t = [], offset_s
    while t < duration_s:
        out.append(Interval(t, min(t + on_s, duration_s)))
        t += period_s
    return out


def random_schedule(duration_s: float, mean_on_s: float, mean_off_s: float, seed: int):
    rng = random.Random(seed)
    out, t, on = [], rng.expovariate(1 / mean_off_s), True
    while t < duration_s:
        if on:
            length = rng.expovariate(1 / mean_on_s)
            out.append(Interval(t, min(t + length, duration_s)))
        else:
            length = rng.expovariate(1 / mean_off_s)
        t += length
        on = not on
    return out


def make_schedule(args: argparse.Namespace) -> list[Interval]:
    if args.mode == "none":
        return []
    if args.mode == "preheat":
        return [Interval(0.0, args.duration_s)]
    if args.mode == "periodic":
        return periodic_schedule(args.duration_s, args.period_s, args.on_s, args.offset_s)
    if args.mode == "random":
        return random_schedule(args.duration_s, args.mean_on_s, args.mean_off_s, args.seed)
    raise ValueError(args.mode)


def burn(schedule: list[Interval], duration_s: float, size: int, duty: float, log) -> None:
    import torch

    a = torch.randn(size, size, device="cuda", dtype=torch.float16)
    b = torch.randn(size, size, device="cuda", dtype=torch.float16)
    c = torch.empty_like(a)
    stop = False

    def _stop(*_):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    t0 = time.monotonic()
    i = 0
    while not stop and time.monotonic() - t0 < duration_s:
        now = time.monotonic() - t0
        while i < len(schedule) and schedule[i].end_s <= now:
            i += 1
        active = i < len(schedule) and schedule[i].start_s <= now
        if not active:
            nxt = schedule[i].start_s if i < len(schedule) else duration_s
            time.sleep(max(0.0, min(0.05, nxt - now)))
            continue
        tb = time.monotonic()
        torch.matmul(a, b, out=c)
        torch.cuda.synchronize()
        busy = time.monotonic() - tb
        if duty < 1.0:  # idle so that the busy fraction is about `duty`
            time.sleep(busy * (1.0 - duty) / duty)
    log({"type": "end", "t_wall": time.time(), "stopped_early": stop})


MAX_GPU_TEMP_C = 87  # stop the disturbance well before the GPU's own slowdown point


def _gpu_temp_guard():
    """Return a function reading GPU temperature (None if NVML is unavailable).

    A safety stop for the disturbance only; the laptop's own thermal protection
    (firmware, driver) stays fully active and is never overridden here.
    """
    try:
        import pynvml as n

        n.nvmlInit()
        h = n.nvmlDeviceGetHandleByIndex(0)
        return lambda: n.nvmlDeviceGetTemperature(h, n.NVML_TEMPERATURE_GPU)
    except Exception:  # noqa: BLE001
        return lambda: None


def _cpu_worker(schedule: list[tuple[float, float]], t0: float, duration_s: float) -> None:
    """Busy-loop on one core while an interval is active (time.monotonic is system-wide)."""
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(SystemExit))
    x = 0
    while (now := time.monotonic() - t0) < duration_s:
        if any(a <= now < b for a, b in schedule):
            for _ in range(100_000):
                x = (x * 1103515245 + 12345) & 0xFFFFFFFF
        else:
            time.sleep(0.05)


def burn_cpu(schedule: list[Interval], duration_s: float, workers: int, log) -> None:
    """CPU-only disturbance: no GPU work at all. Tests whether CPU load changes GPU
    capacity through a shared CPU/GPU power budget (LOG L017-L019)."""
    import multiprocessing as mp
    import os

    n = workers or len(os.sched_getaffinity(0)) or 1  # respects taskset
    t0 = time.monotonic()
    sched = [(iv.start_s, iv.end_s) for iv in schedule]
    procs = [mp.Process(target=_cpu_worker, args=(sched, t0, duration_s), daemon=True) for _ in range(n)]
    for pr in procs:
        pr.start()
    log({"type": "cpu_workers", "n": n, "t_wall": time.time()})
    guard = _gpu_temp_guard()
    stop = False

    def _stop(*_):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    while not stop and time.monotonic() - t0 < duration_s:
        time.sleep(0.2)
        temp = guard()
        if temp is not None and temp >= MAX_GPU_TEMP_C:
            log({"type": "thermal_abort", "gpu_temp_c": temp, "t_wall": time.time()})
            break
    for pr in procs:
        pr.terminate()
    log({"type": "end", "t_wall": time.time(), "stopped_early": stop})


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--mode", choices=["none", "preheat", "periodic", "random"], required=True)
    p.add_argument("--duration-s", type=float, required=True)
    p.add_argument("--out", required=True, help="JSONL log of the schedule and timing")
    p.add_argument("--size", type=int, default=4096)
    p.add_argument("--duty", type=float, default=1.0, help="busy fraction while on, 0-1")
    p.add_argument("--period-s", type=float, default=120.0)
    p.add_argument("--on-s", type=float, default=30.0)
    p.add_argument("--offset-s", type=float, default=60.0)
    p.add_argument("--mean-on-s", type=float, default=30.0)
    p.add_argument("--mean-off-s", type=float, default=90.0)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--kind", choices=["gpu", "cpu"], default="gpu",
                   help="gpu: matmul contention on the GPU; cpu: busy loops on CPU cores only")  # fmt: skip
    p.add_argument("--workers", type=int, default=0, help="CPU worker processes (0 = all cores)")
    p.add_argument("--dry-run", action="store_true", help="write the schedule only")
    a = p.parse_args(argv)

    schedule = make_schedule(a)
    with open(a.out, "w", buffering=1) as f:

        def log(rec):
            f.write(json.dumps(rec) + "\n")

        t_start = time.time()
        log(
            {
                "type": "header",
                "t_wall_start": t_start,
                "args": vars(a),
                "predictable": a.mode in ("periodic", "preheat"),
                "schedule": [[iv.start_s, iv.end_s] for iv in schedule],
            }
        )
        if not a.dry_run and schedule:
            if a.kind == "cpu":
                burn_cpu(schedule, a.duration_s, a.workers, log)
            else:
                burn(schedule, a.duration_s, a.size, a.duty, log)


if __name__ == "__main__":
    main()
