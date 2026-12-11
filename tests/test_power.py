"""Power-limit characterisation, host-state verification and the stability gate."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from capdrift import hoststate
from capdrift.analysis import power
from capdrift.analysis.e0 import power_stability

T0 = 1_765_320_000.0


def synth_probe(d: Path, t_change: float | None = 80.0, before: float = 35.0, after: float = 120.0,
                dt: float = 0.05, duration: float = 145.0, load_at: float = 20.0) -> Path:  # fmt: skip
    """Idle, then load; the enforced limit steps at t_change; clocks/power follow in ~1 s."""
    d.mkdir(parents=True)
    t = np.arange(0, duration, dt)
    lim = np.where((t_change is not None) & (t >= (t_change or 0)), after, before)
    load = t >= load_at
    ramp = np.clip((t - (t_change or 1e9)) / 1.0, 0, 1)  # 1 s response
    power_w = np.where(load, before + (after - before) * ramp, 10.0)
    sm = np.where(load, 530 + (1880 - 530) * ramp, 200)
    mask = np.where(load, 0x4, 0x1)
    with open(d / "telemetry.jsonl", "w") as f:
        f.write(json.dumps({"type": "header", "name": "GPU", "power_limit_default_w": 95.0}) + "\n")
        for i in range(len(t)):
            f.write(json.dumps({"type": "sample", "t_wall": T0 + t[i], "t_mono": t[i],
                                "power_w": float(power_w[i]), "power_limit_w": float(lim[i]),
                                "sm_clock_mhz": float(sm[i]), "mem_clock_mhz": 810.0, "temp_c": 40.0,
                                "throttle_mask": int(mask[i]), "pstate": 0 if load[i] else 8,
                                "util_gpu_pct": 100 if load[i] else 0}) + "\n")  # fmt: skip
    (d / "load.jsonl").write_text(json.dumps({"type": "header", "t_wall_start": T0 + load_at}) + "\n")
    (d / "summary.json").write_text(json.dumps({"label": "ac_balanced"}))
    return d


def test_limit_change_is_located_within_one_sample(tmp_path):
    tr = power.load_trace(synth_probe(tmp_path / "p"))
    res = power.analyse_trace(tr)
    (c,) = res["limit_changes"]
    assert (c["before"], c["after"]) == (35.0, 120.0)
    assert c["t_before"] < 80.0 <= c["t_after"] and c["timing_uncertainty_s"] <= 0.051
    assert abs(c["s_since_load_start"] - 60.0) < 0.06
    assert 0.8 <= c["response_s"]["sm_clock_mhz"] <= 1.0  # 90 % of a 1 s linear ramp
    assert c["before_window"]["frac_at_limit"] == 1.0  # power was pinned at the old cap
    assert res["load_start_s"] == 20.0


def test_events_before_change_include_throttle_and_pstate_transitions(tmp_path):
    tr = power.load_trace(synth_probe(tmp_path / "p", t_change=25.0))
    (c,) = power.analyse_trace(tr)["limit_changes"]
    sigs = {e["signal"] for e in c["events_before"]}
    assert sigs == {"throttle_mask", "pstate"}  # the idle→load switch at t = 20 s


def test_chronology_flags_a_change_that_persists_into_the_next_trace(tmp_path):
    a = synth_probe(tmp_path / "a", t_change=None, before=35.0)
    b = synth_probe(tmp_path / "b", t_change=None, before=120.0)
    # trace b starts 160 s after trace a
    rows = [json.loads(x) for x in (b / "telemetry.jsonl").read_text().splitlines()]
    with open(b / "telemetry.jsonl", "w") as f:
        for r in rows:
            if "t_wall" in r:
                r["t_wall"] += 160
            f.write(json.dumps(r) + "\n")
    res = [power.analyse_trace(power.load_trace(x)) for x in (a, b)]
    chron = power.chronology(res)
    assert chron[1]["limit_changed_between_traces"] is True
    assert 10 < chron[1]["gap_from_previous_s"] < 20


def test_host_state_derivation_and_mismatch():
    raw = {"power_line_status": "Online", "overlay_ac": "ded574b5-45a0-4f42-8737-46345c09c238",
           "overlay_dc": "961cc777-2547-4f9d-8174-7d86181b8a7a", "overlay_effective": None}  # fmt: skip
    h = {"available": True, **hoststate.derive(raw)}
    assert (h["power_source"], h["power_mode"], h["power_mode_from"]) == ("ac", "best_performance", "registry")
    assert hoststate.check_declared({"power_source": "ac", "power_mode": "best-performance"}, h) == []
    bad = hoststate.check_declared({"power_source": "battery", "power_mode": "balanced"}, h)
    assert len(bad) == 2
    # effective overlay wins over the registry value
    h2 = hoststate.derive({**raw, "overlay_effective": "00000000-0000-0000-0000-000000000000"})
    assert h2["power_mode"] == "balanced"
    # unmeasured host: no claim either way
    assert hoststate.check_declared({"power_source": "battery"}, {"available": False}) == []


def test_parse_line_ignores_noise():
    assert hoststate.parse_line("WARNING: something") is None
    assert hoststate.parse_line('{"power_line_status": "Offline"}')["power_source"] == "battery"


def test_power_stability_gate():
    t = np.arange(0, 300, 0.05)
    steady = pd.DataFrame({"t_wall": T0 + t, "power_limit_w": 120.0})
    assert power_stability(steady)["stable"] is True
    jump = steady.assign(power_limit_w=np.where(t >= 120, 120.0, 35.0))
    s = power_stability(jump)
    assert s["stable"] is False and s["same_regime"] is False
    assert [r["ceiling_w"] for r in s["regimes"]] == [35.0, 120.0] and s["regimes"][1]["from_s"] == 120.0
    assert power_stability(pd.DataFrame())["stable"] is None


def test_modulation_is_reported_but_only_rejects_calibration_when_large():
    t = np.arange(0, 100, 0.05)
    brief = pd.DataFrame({"t_wall": T0 + t, "power_limit_w": np.where((t > 50) & (t < 50.5), 110.0, 120.0)})
    s = power_stability(brief)
    assert s["same_regime"] and s["calibration_grade"] and 0 < s["frac_time_limit_below_ceiling"] < 0.01
    long_dip = brief.assign(power_limit_w=np.where((t > 50) & (t < 52), 86.0, 120.0))
    s = power_stability(long_dip)
    assert s["same_regime"] is True and s["calibration_grade"] is False


def test_power_stability_uses_measured_host_state(tmp_path):
    t = np.arange(0, 10, 0.05)
    tel = pd.DataFrame({"t_wall": T0 + t, "power_limit_w": 70.0})
    snaps = [{"available": True, "power_source": "ac", "power_mode": "balanced"},
             {"available": True, "power_source": "battery", "power_mode": "balanced"}]  # fmt: skip
    (tmp_path / "manifest.json").write_text(json.dumps({"host_state": {"snapshots": snaps, "mismatches": []}}))
    assert power_stability(tel, tmp_path)["stable"] is False


def test_protocol_analysis_measures_host_to_limit_lag(tmp_path):
    """Host reports 'balanced' at t=100 s; NVML limit follows 7 s later; repeats are compared."""
    from capdrift import power_protocol

    d = synth_probe(tmp_path / "proto", t_change=107.0, duration=300.0, load_at=1e9)
    host = [{"t_wall": T0 + t, "power_source": "ac",
             "power_mode": "best_performance" if t < 100 else "balanced"} for t in range(0, 300, 2)]  # fmt: skip
    (d / "host.jsonl").write_text("\n".join(json.dumps(h) for h in host) + "\n")
    ev = [("prompt_shown", "01_A", 0), ("host_verified", "01_A", 2), ("idle_start", "01_A", 10),
          ("load_start", "01_A", 20), ("load_end", "01_A", 60), ("cool_end", "01_A", 70),
          ("prompt_shown", "02_B", 90), ("host_verified", "02_B", 101), ("idle_start", "02_B", 160),
          ("load_start", "02_B", 170), ("load_end", "02_B", 280), ("cool_end", "02_B", 290)]  # fmt: skip
    tgt = {"01_A": ["ac", "best_performance"], "02_B": ["ac", "balanced"]}
    (d / "events.jsonl").write_text("\n".join(json.dumps({"event": e, "step": s, "t_wall": T0 + t,
                                                          **({"target": tgt[s]} if e == "prompt_shown" else {})})
                                              for e, s, t in ev) + "\n")  # fmt: skip
    rep = power_protocol.analyse(d)
    a, b = rep["steps"]
    assert a["limit_load_w"]["median"] == 35.0 and b["limit_load_w"]["median"] == 120.0
    assert b["host_reached_target_utc"] and abs(b["lag_host_to_limit_s"] - 7.0) < 0.1
    assert b["limit_changes_in_step"][0]["s_after_prompt"] == 17.0
    assert rep["load_limit_by_verified_target_w"]["('ac', 'balanced')"] == [120.0]


def test_power_stability_flags_a_different_limit_than_the_reference():
    t = np.arange(0, 10, 0.05)
    tel = pd.DataFrame({"t_wall": T0 + t, "power_limit_w": 35.0})
    ref = {"power_stability": {"limit_ceiling_w": 120.0}}
    s = power_stability(tel, reference=ref)
    assert s["stable"] is True and s["same_ceiling_as_reference"] is False and "warning" in s


def test_battery_fraction_is_reported_as_percent():
    assert hoststate.derive({"battery_percent": 0.55})["battery_percent"] == 55.0


def test_memory_state_effect_recovers_a_planted_ratio():
    from capdrift.analysis.e0 import calibrate, memory_state_effect

    rng = np.random.default_rng(0)
    n = 4000
    t = T0 + np.arange(n) * 0.03
    fast = (np.arange(n) // 500) % 2 == 0  # state alternates every 500 steps
    dec = rng.integers(1, 33, n).astype(float)
    kv = dec * 300
    base = 20 + 0.1 * dec + 0.0002 * kv
    steps = pd.DataFrame({"t_wall": t, "prefill_tokens": 0.0, "decode_reqs": dec, "sum_decode_kv_tokens": kv,
                          "sum_prefill_kv_tokens": 0.0, "elapsed_ms": base * np.where(fast, 1.0, 1.2)})
    tel = pd.DataFrame({"t_wall": t, "mem_clock_mhz": np.where(fast, 11001.0, 9001.0), "sm_clock_mhz": 1800.0,
                        "power_limit_w": 120.0, "pstate": 2, "temp_c": 60})
    eff = memory_state_effect(steps, tel)
    assert eff["reference_mem_clock_mhz"] == 11001.0 and abs(eff["weighted_ratio"] - 1.2) < 0.01
    cal = calibrate(steps, tel, reference_state=True)
    assert 0.45 < cal["reference_state"]["frac_kept"] <= 0.5 and cal["residual_cv"] < 1e-6  # edges dropped
    assert abs(cal["beta_ms"]["intercept"] - 20) < 1e-6


def test_single_sample_flickers_do_not_label_steps():
    """A lone 9001 MHz reading among fast-state samples must not mark steps as slow (L018)."""
    from capdrift.analysis.e0 import join_state

    t = T0 + np.arange(2000) * 0.05
    mem = np.full(2000, 11001.0)
    mem[[500, 900, 1300]] = 9001.0
    tel = pd.DataFrame({"t_wall": t, "mem_clock_mhz": mem, "power_limit_w": 120.0})
    steps = pd.DataFrame({"t_wall": t + 0.001, "elapsed_ms": 23.0})
    j = join_state(steps, tel)
    assert (j["mem_clock_mhz"] == 9001.0).sum() == 0
    assert j["mem_clock_mhz"].isna().sum() > 0


def test_disturbance_effect_on_vs_off(tmp_path):
    from capdrift.analysis.e0 import disturbance_effect

    sched = [[60.0, 120.0], [180.0, 240.0]]
    (tmp_path / "disturbance.jsonl").write_text(json.dumps(
        {"type": "header", "t_wall_start": T0, "args": {"duration_s": 300, "kind": "cpu"}, "schedule": sched}) + "\n")
    t = T0 + np.arange(0, 300, 0.03)
    on = ((t - T0 >= 60) & (t - T0 < 120)) | ((t - T0 >= 180) & (t - T0 < 240))
    steps = pd.DataFrame({"t_wall": t, "prefill_tokens": 0.0, "decode_reqs": 8.0,
                          "elapsed_ms": np.where(on, 28.0, 23.0)})
    tel = pd.DataFrame({"t_wall": t, "power_limit_w": np.where(on, 105.0, 120.0),
                        "mem_clock_mhz": np.where(on, 9001.0, 11001.0), "sm_clock_mhz": 1800.0,
                        "power_w": 110.0, "temp_c": 60.0})
    e = disturbance_effect(tmp_path, steps, tel)
    assert e["kind"] == "cpu" and abs(e["weighted_ratio_on_vs_off"] - 28 / 23) < 0.005
    assert e["telemetry_on"]["mem_clock_share"] == {"9001.0": 1.0}
    assert e["telemetry_off"]["frac_limit_below_ceiling"] == 0.0


def test_disturbance_effect_separates_host_gap_from_gpu_time_and_temperature(tmp_path):
    """CPU-ON adds 4 ms of host time per step but no GPU time; temperature drifts linearly."""
    from capdrift.analysis.e0 import disturbance_effect

    sched = [[60.0 + 120 * k, 120.0 + 120 * k] for k in range(5)]
    (tmp_path / "disturbance.jsonl").write_text(json.dumps(
        {"type": "header", "t_wall_start": T0, "args": {"duration_s": 660, "kind": "cpu"}, "schedule": sched}) + "\n")
    rel = []
    t, i = 0.0, 0
    on_of = lambda x: any(a <= x < b for a, b in sched)  # noqa: E731
    while t < 660:
        rel.append(t)
        t += (23.0 + (4.0 if on_of(t) else 0.0) + 2.0) / 1000  # GPU 23 ms + host gap 2 (+4 when ON)
        i += 1
    rel = np.array(rel)
    steps = pd.DataFrame({"t_wall": T0 + rel, "iter": np.arange(len(rel)), "prefill_tokens": 0.0,
                          "decode_reqs": 8.0, "elapsed_ms": 23.0})
    tt = np.arange(0, 660, 0.05)
    tel = pd.DataFrame({"t_wall": T0 + tt, "power_limit_w": 120.0, "mem_clock_mhz": 11001.0,
                        "sm_clock_mhz": 1800.0, "power_w": 110.0, "temp_c": 50 + tt / 60, "cpu_util_pct": 10.0})
    e = disturbance_effect(tmp_path, steps, tel)
    assert e["gpu_elapsed"]["weighted_ratio_on_vs_off"] == 1.0
    assert abs(e["host_gap"]["weighted_diff_ms_on_minus_off"] - 4.0) < 0.3
    assert e["cycles_summary"]["n"] == 5 and e["cycles_summary"]["ratio_median"] == 1.0
    assert abs(e["regression_norm_step_time"]["on"]) < 1e-6


def test_cpu_reader_reports_utilisation(tmp_path):
    from capdrift.telemetry import CpuReader

    f = tmp_path / "stat"
    f.write_text("cpu  100 0 100 800 0 0 0 0 0 0\n")
    r = CpuReader(str(f))
    f.write_text("cpu  150 0 150 900 0 0 0 0 0 0\n")  # +100 busy, +100 idle
    assert r.util_pct() == 50.0


def test_disturbance_effect_attributes_slowdown_to_sm_clock_and_prefill(tmp_path):
    """ON lowers the limit (after 0.3 s) and the SM clock; decode slows 2 % through the clock
    alone, prefill steps slow 20 %, the host gap is unchanged. The analysis must find the ON
    effect explained by the SM clock, the limit response time and the prefill slowdown."""
    from capdrift.analysis.e0 import disturbance_effect

    sched = [[60.0 + 120 * k, 120.0 + 120 * k] for k in range(4)]
    (tmp_path / "disturbance.jsonl").write_text(
        json.dumps({"type": "header", "t_wall_start": T0, "args": {"duration_s": 540, "kind": "cpu"},
                    "schedule": sched}) + "\n"
        + json.dumps({"type": "end", "t_wall": T0 + 500.0}) + "\n")  # fmt: skip
    rng = np.random.default_rng(1)
    tt = np.arange(0, 540, 0.05)
    on_t = np.array([any(a + 0.3 <= x < b + 0.3 for a, b in sched) for x in tt])
    sm = np.where(on_t, 1650.0, 2050.0) + rng.normal(0, 60, len(tt))
    tel = pd.DataFrame({"t_wall": T0 + tt, "power_limit_w": np.where(on_t, 88.0, 110.0), "mem_clock_mhz": 9001.0,
                        "sm_clock_mhz": sm, "power_w": 100.0, "temp_c": 60 + tt / 100, "util_gpu_pct": 100.0})
    rows, t, i = [], 0.0, 0
    while t < 540:  # GPU time follows the clock; a constant 0.5 ms host gap between steps
        clock = float(np.interp(t, tt, sm))
        pre = i % 30 == 0
        ms = (45.0 * (2050 / clock) ** 0.9 if pre else 29.0 * (2050 / clock) ** 0.1) * (1 + rng.normal(0, 0.003))
        t += (ms + 0.5) / 1000
        rows.append({"t_wall": T0 + t, "iter": i, "prefill_tokens": 180.0 if pre else 0.0,
                     "decode_reqs": 7.0 if pre else 8.0, "sum_decode_kv_tokens": 3000.0, "elapsed_ms": ms})
        i += 1
    steps = pd.DataFrame(rows)
    e = disturbance_effect(tmp_path, steps, tel, boot=20)
    assert e["limit_response_s"]["median_after_on"] == pytest.approx(0.3, abs=0.06)
    assert e["limit_response_s"]["median_after_off"] == pytest.approx(0.3, abs=0.06)
    assert e["telemetry_on"]["util_gpu_pct_mean"] == 100.0
    r = e["regression_within_dominant_state"]
    assert r["window_5s"]["on_without_clock"]["coef"] == pytest.approx(0.1 * np.log(2050 / 1650), abs=0.003)
    # one noisy clock sample per step attenuates the clock term, so ON keeps part of the effect;
    # averaged over 5 s windows the clock explains it (L021)
    assert r["window_0.05s"]["on_with_clock"]["coef"] > 0.004
    assert abs(r["window_5s"]["on_with_clock"]["coef"]) < 0.003
    assert r["window_5s"]["sm_clock_elasticity"]["coef"] == pytest.approx(-0.1, abs=0.02)
    assert e["prefill_elapsed_within_dominant_state"]["weighted_ratio_on_vs_off"] == pytest.approx(
        (2050 / 1650) ** 0.9, abs=0.02)
    assert abs(e["attribution"]["host_gap_mean_ms_on_minus_off"]) < 0.3
    assert e["cycles"][-1]["start_s"] == 420.0  # the stopped-early end bounds the last OFF window
