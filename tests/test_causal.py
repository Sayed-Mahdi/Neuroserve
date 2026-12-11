"""capdrift.analysis.causal on synthetic runs with a planted (or no) burst effect."""

import json
import math
import random

import numpy as np

from capdrift.analysis.causal import criteria, event_table, fisher_two_sided, logistic

ARMS = {"sham": (0, 0, 0.0), "burst2k": (1, 2000, 0.0), "burst8k": (1, 8000, 0.0), "paced8k": (8, 1000, 0.5)}


def _write(path, recs):
    with open(path, "w") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")


def make_run(tmp_path, name, p_switch, seed=0, n_per_arm=40, dwell_s=7.0):
    """Events every 10 s; after an event the memory clock drops to 9001 MHz 0.5 s
    later with probability p_switch[arm], for dwell_s, else stays at 11001."""
    rng = random.Random(seed)
    run = tmp_path / name
    run.mkdir()
    T0 = 1_000_000.0
    arms = [a for a in ARMS for _ in range(n_per_arm)]
    rng.shuffle(arms)
    bursts = [{"type": "header", "t_wall_start": T0}]
    slow = []
    for i, arm in enumerate(arms):
        t0 = T0 + 30 + 10 * i
        n, tok, gap = ARMS[arm]
        bursts.append({"type": "event", "event": i, "arm": arm, "t_wall": t0, "n": n, "tokens": tok, "gap_s": gap})
        for j in range(n):
            bursts.append({"type": "request", "event": i, "j": j, "t_send": t0 + j * gap,
                           "t_done": t0 + j * gap + tok / 5000, "status": 200, "tokens_sent": tok})  # fmt: skip
        if rng.random() < p_switch[arm]:
            slow.append((t0 + 0.5, t0 + 0.5 + dwell_s))
    _write(run / "bursts.jsonl", bursts)
    t_end = T0 + 30 + 10 * len(arms) + 10
    ts = np.arange(T0, t_end, 0.05)
    is_slow = np.zeros(len(ts), bool)
    for a, b in slow:
        is_slow |= (ts >= a) & (ts < b)
    _write(run / "telemetry.jsonl", ({"type": "sample", "t_wall": float(t), "mem_clock_mhz": 9001 if s else 11001,
                                       "temp_c": 55.0 + rng.random(), "power_limit_w": 110.0,
                                       "sm_clock_mhz": 1650.0, "power_w": 100.0} for t, s in zip(ts, is_slow, strict=True)))  # fmt: skip
    st = np.arange(T0, t_end, 0.03)
    st_slow = np.zeros(len(st), bool)
    for a, b in slow:
        st_slow |= (st >= a) & (st < b)
    _write(run / "steps.jsonl", ({"iter": k, "t_wall": float(t) + 0.06, "elapsed_ms": 35.7 if s else 30.0,
                                  "prefill_tokens": 0, "decode_reqs": 8, "sum_decode_kv_tokens": 4000,
                                  "sum_prefill_kv_tokens": 0} for k, (t, s) in enumerate(zip(st, st_slow, strict=True))))  # fmt: skip
    return run


def test_fisher_matches_known_values():
    assert math.isclose(fisher_two_sided(3, 1, 1, 3), 0.4857, abs_tol=1e-4)  # tea tasting
    assert math.isclose(fisher_two_sided(1, 3, 3, 1), 0.4857, abs_tol=1e-4)
    assert fisher_two_sided(10, 0, 0, 10) < 1e-4
    assert fisher_two_sided(0, 0, 0, 0) == 1.0


def test_logistic_recovers_slope():
    rng = np.random.default_rng(0)
    x = rng.normal(size=4000)
    y = (rng.random(4000) < 1 / (1 + np.exp(-(0.5 + 1.5 * x)))).astype(float)
    b, se = logistic(np.column_stack([np.ones_like(x), x]), y, ridge=0.0)
    assert abs(b[1] - 1.5) < 4 * se[1] and abs(b[0] - 0.5) < 4 * se[0]


def test_planted_effect_is_found(tmp_path):
    run = make_run(tmp_path, "effect", {"sham": 0.05, "burst2k": 0.3, "burst8k": 0.85, "paced8k": 0.15})
    ev = event_table(run)
    assert len(ev) == 160 and (ev["state0"] == "fast").mean() > 0.6
    f = ev[ev["state0"] == "fast"]
    switched = f[f["switch_5s"]]
    assert np.allclose(switched["delay_s"], 0.5, atol=0.06)
    c = {x["id"]: x["pass"] for x in criteria(ev, {"effect": ev})}
    assert c["C1"] and c["C2"] and c["C3"] and c["C4"] and c["P1"]


def test_no_effect_is_not_found(tmp_path):
    run = make_run(tmp_path, "null", dict.fromkeys(ARMS, 0.15), seed=1)
    ev = event_table(run)
    c = {x["id"]: x["pass"] for x in criteria(ev, {"null": ev})}
    assert not c["C1"] and not c["P1"]
