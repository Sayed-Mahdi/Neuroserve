"""capdrift.analysis.mechanism on synthetic telemetry and step logs."""

import numpy as np
import pandas as pd

from capdrift.analysis.mechanism import (
    criterion_c4b,
    episodes,
    post_burst_slow,
    serving_frame,
    state_stretches,
)
from capdrift.sim.replay import RECORD_LAG_S


def _tel(ts, mhz, limit=120.0):
    return pd.DataFrame({"t_wall": ts, "mem_clock_mhz": mhz, "power_limit_w": limit, "power_w": limit,
                         "sm_clock_mhz": 1900.0})  # fmt: skip


def test_state_stretches_merge_fast_clocks_and_split_on_state():
    ts = np.arange(0, 10, 0.05)
    mhz = np.where(ts < 2, 11001, np.where(ts < 3, 14001, np.where(ts < 6, 9001, 11001)))
    st = state_stretches(_tel(ts, mhz))
    assert st["state"].tolist() == ["fast", "slow", "fast"]
    assert abs(st["dur"].iloc[0] - 2.95) < 1e-6  # 0 .. 2.95, across 11001 -> 14001
    assert abs(st["start"].iloc[1] - 3.0) < 1e-6


def test_serving_frame_prefill_rate_and_busy_share_over_previous_window():
    ts = np.arange(10, 20, 0.05)
    tel = _tel(ts, np.full(len(ts), 11001))
    # one 25 ms step every 50 ms; a 1000-token prefill step at t = 14.0
    st = np.arange(0, 20, 0.05)
    steps = pd.DataFrame({"t_wall": st + RECORD_LAG_S, "elapsed_ms": 25.0,
                          "prefill_tokens": np.where(np.isclose(st, 14.0), 1000, 0)})  # fmt: skip
    fr = serving_frame(tel, steps, window_s=2.0)
    at = fr.set_index(fr["t_wall"].round(2))
    assert at.loc[15.0, "prefill_rate"] == 500.0  # 1000 tokens in the previous 2 s
    assert at.loc[17.0, "prefill_rate"] == 0.0
    assert abs(at.loc[15.0, "busy"] - 0.5) < 0.02


def test_post_burst_slow_and_episode_end_relative_to_burst():
    # decode steps every 25 ms; after the burst at t0 = 100 (span 0.5 s) decode runs 19 % slower
    # for 0.8 s; the sham event at t0 = 200 changes nothing
    st = np.arange(90, 215, 0.025)
    slow = (st >= 100.5) & (st < 101.3)
    steps = pd.DataFrame(
        {"t_wall": st + RECORD_LAG_S, "elapsed_ms": np.where(slow, 29.0, 24.4), "prefill_tokens": 0}
    )
    ev = pd.DataFrame({"arm": ["b2k", "sham"], "t0": [100.0, 200.0], "span_s": [0.5, 0.0], "state0": "fast",
                       "delay_s": [0.5, np.nan], "switch_5s": [True, False]})  # fmt: skip
    pb = post_burst_slow(ev, steps).set_index("arm")
    assert pb.loc["b2k", "0-0.25 s"] == "1/1" and pb.loc["b2k", "1-1.5 s"] == "0/1"
    assert pb.loc["sham", "0-0.25 s"] == "0/1"
    ts = np.arange(90, 215, 0.05)
    tel = _tel(ts, np.where((ts >= 100.5) & (ts < 101.3), 9001, 11001))
    ep = episodes(ev, state_stretches(tel))
    assert len(ep) == 1 and abs(ep["end_after_burst_s"].iloc[0] - 0.8) < 0.06


def test_criterion_c4b_counts_events_with_slow_decode_after_the_burst():
    # 10 b2k events followed by 0.6 s of slow decode, 10 sham events with none
    t0s = np.arange(100, 400, 15.0)
    arms = ["b2k" if i % 2 == 0 else "sham" for i in range(len(t0s))]
    st = np.arange(90, 420, 0.025)
    slow = np.zeros(len(st), bool)
    for t0, arm in zip(t0s, arms, strict=True):
        if arm == "b2k":
            slow |= (st >= t0 + 0.5) & (st < t0 + 1.1)
    steps = pd.DataFrame(
        {"t_wall": st + RECORD_LAG_S, "elapsed_ms": np.where(slow, 29.0, 24.4), "prefill_tokens": 0}
    )
    ev = pd.DataFrame(
        {
            "arm": arms,
            "t0": t0s,
            "span_s": [0.5 if a == "b2k" else 0.0 for a in arms],
            "state0": "fast",
        }
    )
    c = criterion_c4b(ev, steps)
    assert (c["arm_k"], c["arm_n"], c["sham_k"], c["sham_n"]) == (10, 10, 0, 10)
    assert c["pass"] and c["fisher_p"] < 0.01
