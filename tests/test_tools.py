import argparse
import json
from types import SimpleNamespace

from capdrift import disturb, telemetry
from capdrift.vllm_steplog import StepLogger, iteration_rows


def test_decode_throttle():
    assert telemetry.decode_throttle(0x4 | 0x40) == ["sw_power_cap", "hw_thermal"]
    assert telemetry.decode_throttle(None) == []


class FakeNvml:
    NVML_CLOCK_SM, NVML_CLOCK_MEM, NVML_CLOCK_GRAPHICS, NVML_TEMPERATURE_GPU = 1, 2, 0, 0

    def nvmlInit(self): ...
    def nvmlDeviceGetHandleByIndex(self, i): return "h"
    def nvmlDeviceGetClockInfo(self, h, c): return {1: 2400, 2: 14000, 0: 2400}[c]
    def nvmlDeviceGetPowerUsage(self, h): return 95_500
    def nvmlDeviceGetEnforcedPowerLimit(self, h): return 115_000
    def nvmlDeviceGetTemperature(self, h, s): return 77
    def nvmlDeviceGetCurrentClocksEventReasons(self, h): return 0x4
    def nvmlDeviceGetPerformanceState(self, h): return 0
    def nvmlDeviceGetUtilizationRates(self, h): return SimpleNamespace(gpu=99, memory=60)
    def nvmlDeviceGetMemoryInfo(self, h): return SimpleNamespace(used=2**30, total=24 * 2**30)
    def nvmlDeviceGetTotalEnergyConsumption(self, h): raise RuntimeError("not supported")


def test_nvml_reader_marks_unsupported_fields():
    r = telemetry.NvmlReader(nvml=FakeNvml())
    s = r.sample()
    assert s["power_w"] == 95.5 and s["sm_clock_mhz"] == 2400
    assert s["throttle"] == ["sw_power_cap"]
    assert s["energy_mj"] is None and "energy_mj" in r.unsupported


def _args(**kw):
    base = dict(mode="periodic", duration_s=600, period_s=120, on_s=30, offset_s=60,
                mean_on_s=30, mean_off_s=90, seed=7)  # fmt: skip
    base.update(kw)
    return argparse.Namespace(**base)


def test_periodic_schedule_is_fixed():
    sched = disturb.make_schedule(_args())
    assert [(i.start_s, i.end_s) for i in sched[:2]] == [(60, 90), (180, 210)]


def test_random_schedule_is_seeded_and_bounded():
    a = disturb.make_schedule(_args(mode="random"))
    b = disturb.make_schedule(_args(mode="random"))
    assert a == b and a and all(0 <= i.start_s < i.end_s <= 600 for i in a)
    assert a != disturb.make_schedule(_args(mode="random", seed=8))


def _stats(records, **kw):
    return SimpleNamespace(iteration_records=records, num_running_reqs=3, num_waiting_reqs=1,
                           num_preempted_reqs=0, kv_cache_usage=0.4, **kw)  # fmt: skip


def _rec(i, dummy=False, elapsed=12.5):
    return SimpleNamespace(iteration_index=i, elapsed_ms=elapsed, num_ctx_requests=1,
                           num_ctx_tokens=512, num_generation_requests=3, num_generation_tokens=3,
                           is_dummy=dummy, scheduled_workload=None)  # fmt: skip


def test_iteration_rows_skip_dummy_iterations():
    rows = iteration_rows(_stats([_rec(1), _rec(2, dummy=True)]), 1.0, 2.0)
    assert len(rows) == 1 and rows[0]["prefill_tokens"] == 512 and rows[0]["kv_cache_usage"] == 0.4


def test_steplogger_writes_jsonl(tmp_path, monkeypatch):
    out = tmp_path / "steps.jsonl"
    monkeypatch.setenv("CAPDRIFT_STEPLOG", str(out))
    lg = StepLogger(vllm_config=None)
    lg.record(_stats([_rec(1), _rec(2, elapsed=None)]), None)
    lg.record(None, None)
    rows = [json.loads(x) for x in out.read_text().splitlines()]
    assert [r["iter"] for r in rows] == [1, 2] and lg.n_untimed == 1
