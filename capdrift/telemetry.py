"""High-rate NVML sampler: clocks, power, temperature and throttle reasons.

AIPerf also collects GPU telemetry, but at a coarse interval. E0 needs a finer
time series to test whether telemetry *leads* step time, so this sampler runs
as its own process and writes one JSON line per sample.

Every record carries both `t_wall` (time.time, to align with AIPerf and vLLM
records) and `t_mono` (time.monotonic, for intervals). A field the driver does
not support is written as null and listed once in the header record, so a
missing signal is visible rather than silently zero.
"""

from __future__ import annotations

import argparse
import json
import signal
import sys
import time
from typing import Any
from collections.abc import Callable

# Clock event ("throttle") reason bits, from nvml.h.
THROTTLE_BITS = {
    0x1: "gpu_idle",
    0x2: "app_clocks_setting",
    0x4: "sw_power_cap",
    0x8: "hw_slowdown",
    0x10: "sync_boost",
    0x20: "sw_thermal",
    0x40: "hw_thermal",
    0x80: "hw_power_brake",
    0x100: "display_clock",
}


def decode_throttle(mask: int | None) -> list[str]:
    if mask is None:
        return []
    return [name for bit, name in THROTTLE_BITS.items() if mask & bit]


class CpuReader:
    """Whole-machine CPU utilisation from /proc/stat, as seen by Linux.

    Under WSL2 this is the utilisation of the WSL VM's virtual CPUs: it includes
    vLLM, AIPerf and the CPU disturbance, but not Windows-side processes.
    """

    def __init__(self, path: str = "/proc/stat"):
        self.path = path
        self.prev = self._read()

    def _read(self) -> tuple[int, int] | None:
        try:
            with open(self.path) as f:
                v = [int(x) for x in f.readline().split()[1:]]
            idle = v[3] + (v[4] if len(v) > 4 else 0)
            return sum(v), idle
        except Exception:  # noqa: BLE001 - not Linux
            return None

    def util_pct(self) -> float | None:
        cur = self._read()
        if cur is None or self.prev is None:
            return None
        dt, di = cur[0] - self.prev[0], cur[1] - self.prev[1]
        self.prev = cur
        return None if dt <= 0 else round(100.0 * (1 - di / dt), 1)


class NvmlReader:
    """Reads one sample from one GPU. Unsupported queries return None."""

    def __init__(self, index: int = 0, nvml: Any = None):
        if nvml is None:
            import pynvml as nvml  # provided by nvidia-ml-py
        self.nvml = nvml
        nvml.nvmlInit()
        self.handle = nvml.nvmlDeviceGetHandleByIndex(index)
        self.unsupported: set[str] = set()
        self.cpu = CpuReader()
        n = nvml
        h = self.handle
        throttle = getattr(n, "nvmlDeviceGetCurrentClocksEventReasons", None) or n.nvmlDeviceGetCurrentClocksThrottleReasons
        self.queries: dict[str, Callable[[], Any]] = {
            "sm_clock_mhz": lambda: n.nvmlDeviceGetClockInfo(h, n.NVML_CLOCK_SM),
            "mem_clock_mhz": lambda: n.nvmlDeviceGetClockInfo(h, n.NVML_CLOCK_MEM),
            "gr_clock_mhz": lambda: n.nvmlDeviceGetClockInfo(h, n.NVML_CLOCK_GRAPHICS),
            "power_w": lambda: n.nvmlDeviceGetPowerUsage(h) / 1000.0,
            "power_limit_w": lambda: n.nvmlDeviceGetEnforcedPowerLimit(h) / 1000.0,
            "temp_c": lambda: n.nvmlDeviceGetTemperature(h, n.NVML_TEMPERATURE_GPU),
            "throttle_mask": lambda: int(throttle(h)),
            "pstate": lambda: int(n.nvmlDeviceGetPerformanceState(h)),
            "util_gpu_pct": lambda: n.nvmlDeviceGetUtilizationRates(h).gpu,
            "util_mem_pct": lambda: n.nvmlDeviceGetUtilizationRates(h).memory,
            "mem_used_mib": lambda: n.nvmlDeviceGetMemoryInfo(h).used / 2**20,
            "energy_mj": lambda: n.nvmlDeviceGetTotalEnergyConsumption(h),
        }

    def static_info(self) -> dict[str, Any]:
        n, h = self.nvml, self.handle
        info: dict[str, Any] = {}
        for key, fn in {
            "name": lambda: n.nvmlDeviceGetName(h),
            "driver": lambda: n.nvmlSystemGetDriverVersion(),
            "max_sm_clock_mhz": lambda: n.nvmlDeviceGetMaxClockInfo(h, n.NVML_CLOCK_SM),
            "max_mem_clock_mhz": lambda: n.nvmlDeviceGetMaxClockInfo(h, n.NVML_CLOCK_MEM),
            "power_limit_default_w": lambda: n.nvmlDeviceGetPowerManagementDefaultLimit(h)
            / 1000.0,
            "power_limit_range_w": lambda: [
                x / 1000.0 for x in n.nvmlDeviceGetPowerManagementLimitConstraints(h)
            ],
            "mem_total_mib": lambda: n.nvmlDeviceGetMemoryInfo(h).total / 2**20,
        }.items():
            try:
                val = fn()
                info[key] = val.decode() if isinstance(val, bytes) else val
            except Exception as exc:  # noqa: BLE001 - driver support varies
                info[key] = None
                info.setdefault("static_errors", {})[key] = type(exc).__name__
        return info

    def sample(self) -> dict[str, Any]:
        rec: dict[str, Any] = {"t_wall": time.time(), "t_mono": time.monotonic()}
        for key, fn in self.queries.items():
            if key in self.unsupported:
                rec[key] = None
                continue
            try:
                rec[key] = fn()
            except Exception:  # noqa: BLE001
                self.unsupported.add(key)
                rec[key] = None
        rec["throttle"] = decode_throttle(rec.get("throttle_mask"))
        rec["cpu_util_pct"] = self.cpu.util_pct()
        return rec


def run(out_path: str, interval_s: float, duration_s: float | None, index: int) -> int:
    reader = NvmlReader(index)
    stop = False

    def _stop(*_: Any) -> None:
        nonlocal stop
        stop = True

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    n = 0
    t0 = time.monotonic()
    with open(out_path, "w", buffering=1) as f:
        header = {"type": "header", "interval_s": interval_s, "gpu_index": index}
        header.update(reader.static_info())
        f.write(json.dumps(header) + "\n")
        next_t = time.monotonic()
        while not stop:
            rec = reader.sample()
            rec["type"] = "sample"
            f.write(json.dumps(rec) + "\n")
            n += 1
            if duration_s is not None and time.monotonic() - t0 >= duration_s:
                break
            next_t += interval_s
            delay = next_t - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            else:  # fell behind; do not try to catch up in a burst
                next_t = time.monotonic()
        f.write(
            json.dumps({"type": "footer", "samples": n, "unsupported": sorted(reader.unsupported)})
            + "\n"
        )
    return n


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", required=True)
    p.add_argument("--interval-ms", type=float, default=50.0)
    p.add_argument("--duration-s", type=float, default=None)
    p.add_argument("--gpu", type=int, default=0)
    a = p.parse_args(argv)
    n = run(a.out, a.interval_ms / 1000.0, a.duration_s, a.gpu)
    print(f"wrote {n} samples to {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
