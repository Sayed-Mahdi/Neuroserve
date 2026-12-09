"""vLLM stat-logger plugin that writes one JSON line per engine iteration.

Registered under the `vllm.stat_logger_plugins` entry point, so installing this
package is enough: vLLM loads it automatically unless `VLLM_PLUGINS` excludes it.
Start vLLM with `--enable-logging-iteration-details` so that iteration records
are produced and, on CUDA, timed with CUDA events (`elapsed_ms`).

It only observes. It does not change scheduling, so E0 measures stock vLLM.

Output path: the `CAPDRIFT_STEPLOG` environment variable (required; the logger
stays inactive without it).

Caveats, recorded in the protocol:
- `t_wall` is when the frontend received the record, not when the GPU finished
  the step. `elapsed_ms` is the GPU time. Use `elapsed_ms` for step cost and
  `t_wall` only for alignment with telemetry at ~10 ms resolution.
- `SchedulerStats` and its fields are not a stable vLLM interface; this file is
  written against vLLM 0.35.0 and checked by `tests/test_steplog.py`.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

try:  # vLLM is only present on the GPU machine.
    from vllm.v1.metrics.loggers import StatLoggerBase
except Exception:  # noqa: BLE001

    class StatLoggerBase:  # type: ignore[no-redef]
        pass


def _workload(rec: Any) -> dict[str, Any]:
    wl = getattr(rec, "scheduled_workload", None)
    if wl is None:
        return {}
    return {
        "sum_prefill_kv_tokens": wl.sum_prefill_kv_tokens,
        "var_prefill_length": wl.var_prefill_length,
        "sum_decode_kv_tokens": wl.sum_decode_kv_tokens,
        "var_decode_kv_tokens": wl.var_decode_kv_tokens,
    }


def iteration_rows(scheduler_stats: Any, t_wall: float, t_mono: float) -> list[dict[str, Any]]:
    """Flatten one `SchedulerStats` into rows, one per iteration record."""
    if scheduler_stats is None:
        return []
    shared = {
        "t_wall": t_wall,
        "t_mono": t_mono,
        "num_running_reqs": getattr(scheduler_stats, "num_running_reqs", None),
        "num_waiting_reqs": getattr(scheduler_stats, "num_waiting_reqs", None),
        "num_preempted_reqs": getattr(scheduler_stats, "num_preempted_reqs", None),
        "kv_cache_usage": getattr(scheduler_stats, "kv_cache_usage", None),
    }
    rows = []
    for rec in getattr(scheduler_stats, "iteration_records", None) or []:
        if getattr(rec, "is_dummy", False):
            continue
        row = dict(shared)
        row.update(
            {
                "iter": rec.iteration_index,
                "elapsed_ms": rec.elapsed_ms,
                "prefill_reqs": rec.num_ctx_requests,
                "prefill_tokens": rec.num_ctx_tokens,
                "decode_reqs": rec.num_generation_requests,
                "decode_tokens": rec.num_generation_tokens,
            }
        )
        row.update(_workload(rec))
        rows.append(row)
    return rows


class StepLogger(StatLoggerBase):
    def __init__(self, vllm_config: Any, engine_index: int = 0):
        self.engine_index = engine_index
        self.path = os.environ.get("CAPDRIFT_STEPLOG")
        self._f = open(self.path, "a", buffering=1) if self.path else None
        self.n_rows = 0
        self.n_untimed = 0

    def record(
        self,
        scheduler_stats: Any,
        iteration_stats: Any,
        mm_cache_stats: Any = None,
        engine_idx: int = 0,
    ) -> None:
        if self._f is None:
            return
        for row in iteration_rows(scheduler_stats, time.time(), time.monotonic()):
            row["engine"] = engine_idx
            if row["elapsed_ms"] is None:
                self.n_untimed += 1
            self._f.write(json.dumps(row) + "\n")
            self.n_rows += 1

    def log_engine_initialized(self) -> None:
        if self._f is not None:
            self._f.write(json.dumps({"type": "engine_initialized", "t_wall": time.time()}) + "\n")

    def log(self) -> None:  # called periodically by vLLM; nothing to print
        pass
