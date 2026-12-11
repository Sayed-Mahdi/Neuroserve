"""Capacity-prediction evaluation (capdrift.analysis.predict) on synthetic runs."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from capdrift.analysis import predict as P

T0 = 1_800_000_000.0
REF = {"beta_ms": {"intercept": 20.0, "prefill_tokens": 0.2, "decode_reqs": 0.0,
                   "sum_decode_kv_tokens": 0.0, "sum_prefill_kv_tokens": 0.0}}  # fmt: skip


def make_run(d: Path, slow_of_t, duration=300.0, ratio=1.2, limit_of_t=None, prefill_of_t=None, flickers=()):
    """A run with 25 ms steps of 20 ms GPU time in the fast state, `ratio` x in the slow
    state, NVML at 50 ms."""
    d.mkdir(parents=True)
    rows, t, i = [], 0.0, 0
    while t < duration:
        slow = slow_of_t(t)
        pf = prefill_of_t(t) if prefill_of_t else 0.0
        ms = (20.0 + 0.2 * pf) * (ratio if slow else 1.0)
        rows.append({"t_wall": T0 + t, "iter": i, "elapsed_ms": ms, "prefill_tokens": pf, "decode_reqs": 8,
                     "sum_decode_kv_tokens": 0, "sum_prefill_kv_tokens": 0})  # fmt: skip
        t += (ms + 5.0) / 1000
        i += 1
    (d / "steps.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    tel = []
    for k, tt in enumerate(np.arange(0, duration, 0.05)):
        mem = 9001.0 if slow_of_t(tt) else 11001.0
        if k in flickers:
            mem = 9001.0 if mem == 11001.0 else 11001.0
        tel.append({"type": "sample", "t_wall": T0 + tt, "mem_clock_mhz": mem,
                    "power_limit_w": limit_of_t(tt) if limit_of_t else 120.0, "sm_clock_mhz": 2000.0,
                    "power_w": 110.0, "temp_c": 60.0})  # fmt: skip
    (d / "telemetry.jsonl").write_text("\n".join(json.dumps(r) for r in tel) + "\n")
    (d / "manifest.json").write_text(json.dumps({"events": [{"event": "load_start", "t_wall": T0, "phase": 0}]}))
    return d


def test_switches_ignore_flickers_and_dwell_times_are_measured(tmp_path):
    # switches 0.3 s before each 20 s mark, i.e. inside a bin, as in real runs
    run = make_run(tmp_path / "r", lambda t: ((t + 0.3) // 20) % 2 == 1, duration=200, flickers=(100, 700, 1500))
    from capdrift.analysis.e0 import load_telemetry

    sw = P.memory_switches(load_telemetry(run))
    assert len(sw) == 9  # every 20 s from t = 20 to 180; the three single-sample flickers are ignored
    assert np.allclose(np.diff(sw["t_wall"].to_numpy()), 20.0, atol=0.2)
    dw = P.dwell_times(P.run_bins(run, REF))
    assert dw["slow"]["median_s"] == 19.0 and dw["fast"]["median_s"] == 19.0  # the switch bins are mixed


def test_state_nowcast_remembers_levels_and_the_state_oracle_is_exact(tmp_path):
    """With 1 s bins of median step ratios, persistence already flips within one bin, and the
    nowcast needs 0.5 s of confirmed NVML readings: neither leads (L023). The nowcast must
    not be worse, must return to the remembered level after a switch back, and with
    constant levels the state oracle is exact."""
    df = P.run_bins(make_run(tmp_path / "r", lambda t: ((t + 0.3) // 30) % 2 == 1, duration=300), REF)
    y = P.target(df, 1)
    pers = P._ffill(df["s"].to_numpy())
    now = P.state_nowcast(df, 1.3, 1.0)  # deliberately wrong ratio: levels must come from memory
    ok = np.isfinite(y) & np.isfinite(now)
    assert np.abs(now[ok] - y[ok]).mean() <= np.abs(pers[ok] - y[ok]).mean() + 1e-9
    second_slow = df.index[(df["slow_frac"] >= 0.95) & (df["i"] > 70)][0]  # after a full fast-slow-fast cycle
    assert abs(now[second_slow] - 1.2) < 1e-6
    for h in (1, 10):
        orc = P.state_oracle(df, 1.2, 1.0, h)
        yh = P.target(df, h)
        ok = np.isfinite(orc) & np.isfinite(yh)
        assert np.abs(orc[ok] - yh[ok]).mean() < 0.01
    assert set(np.unique(P.regimes(df, 1))) <= set(P.REGIMES)


def test_evaluate_is_leave_one_run_out_and_scores_on_common_bins(tmp_path):
    def pattern(shift: float):
        return lambda t: ((t + shift) // 25) % 2 == 1

    runs = [make_run(tmp_path / f"r{k}", pattern(7.3 * k + 0.3), duration=200) for k in range(3)]
    bins = {r.name: P.run_bins(r, REF) for r in runs}
    res = P.evaluate(bins, {r.name: 1.2 for r in runs}, horizons=(1, 10))
    p = res["pooled"]["h1"]
    assert set(res["pooled_predictors"]) >= {"persistence", "ema", "state_nowcast", "state_oracle (not causal)"}
    # common bins: every predictor's share-of-time table is the same sample
    assert abs(sum(p["share_of_time"].values()) - 1) < 1e-6
    assert p["mae_pct"]["state_oracle (not causal)"] <= p["mae_pct"]["persistence"]
    assert p["skill_vs_persistence_pct"]["state_nowcast"] >= -1.0
    assert res["pooled"]["h10"]["skill_vs_persistence_pct"]["state_oracle (not causal)"] > 50
    assert "slowdown_detection" in p


def test_precursors_find_a_planted_lead(tmp_path):
    """The limit drops 0.5 s before every switch to the slow state."""
    slow = lambda t: ((t + 0.3) // 20) % 2 == 1  # noqa: E731
    lim = lambda t: 95.0 if slow(t + 0.5) else 120.0  # noqa: E731
    run = make_run(tmp_path / "r", slow, duration=200, limit_of_t=lim)
    res = P.switch_precursors(run)
    s = res["to_slow_after_limit_drop"]
    assert s["switches"] >= 4 and s["with_event_within_1s"] == s["switches"]
    assert s["precision"] == 1.0
    assert 0.2 < s["lead_s_median"] < 1.2


def test_state_ratio_pools_matched_comparisons(tmp_path):
    runs = [make_run(tmp_path / f"r{k}", lambda t: (t // 20) % 2 == 1, duration=120, ratio=1.25) for k in range(2)]
    assert abs(P.state_ratio(runs) - 1.25) < 0.01


def test_features_and_bins_include_prefill(tmp_path):
    run = make_run(tmp_path / "r", lambda t: False, duration=60, prefill_of_t=lambda t: 512.0 if int(t) % 10 == 0 else 0.0)
    df = P.run_bins(run, REF)
    assert (df["prefill_tok"] > 0).sum() >= 5
    f = P.features_structured(df)
    assert {"log_prefill_now", "log_prefill_prev"} <= set(f.columns)
    assert isinstance(P.render({"runs": ["r"], "pooled": {}, "per_run": {}}), str)
    assert pd.notna(df["s"]).sum() > 40
