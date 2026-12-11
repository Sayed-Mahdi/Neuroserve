"""Simulator semantics (capdrift/sim), each check anchored on vLLM 0.35 behaviour seen
in the step logs (LOG L024)."""

import math

import numpy as np
import pandas as pd

from capdrift.sim.engine import Capacity, ClosedLoop, Engine, EngineConfig, KVCache, OpenLoop, Request
from capdrift.sim.replay import capacity_traces

BETA = {"intercept": 23.15, "prefill_tokens": 0.2003, "decode_reqs": 0.0642,
        "sum_decode_kv_tokens": 0.00022, "sum_prefill_kv_tokens": 0.00975}  # fmt: skip


def req(rid, t, prompt, output, max_tokens=None, prompt_id=None):
    return Request(rid=rid, t_send=t, t_arrive=t, prompt=prompt, output=output,
                   max_tokens=output if max_tokens is None else max_tokens, osl=output,
                   prompt_id=prompt_id)  # fmt: skip


def steps(eng):
    return pd.DataFrame(eng.step_log, columns=["t", "el", "pt", "dr", "dkv", "pairs", "run", "wait", "kv"])


def test_chunked_prefill_reproduces_vllm_split():
    # calibration r2, prefill_c2: two 4130-token prompts were computed as 2048, 2048,
    # 34 + 2014, 2047 + 1 decode, 69 + 1 decode
    a = req(0, 0.0, 4130, 8)
    b = req(1, 0.001, 4130, 8)
    eng = Engine(EngineConfig(kv_blocks=416), Capacity(BETA)).run(OpenLoop([a, b]))
    s = steps(eng)
    assert s["pt"].tolist()[:5] == [2048, 2048, 2048, 2047, 69]
    assert s["dr"].tolist()[:5] == [0, 0, 0, 1, 1]
    assert a.finished and b.finished
    assert eng.kv.num_free == 416


def test_async_lookahead_delays_arrivals_by_one_step_on_a_busy_engine():
    cap = Capacity(BETA)
    busy = req(0, 0.0, 100, 400)  # keeps the engine decoding
    late = req(1, 1.0005, 100, 5)
    eng = Engine(EngineConfig(kv_blocks=416), cap).run(OpenLoop([busy, late]))
    s = steps(eng)
    k = int(np.searchsorted(s["t"].to_numpy(), late.t_arrive))  # first step starting after it
    # it is not in the step that starts right after it arrives, but in the one after that
    assert s["pt"].iloc[k] == 0 and s["pt"].iloc[k + 1] == 100
    # the same request on an idle engine starts at once
    idle = req(2, 0.0, 100, 5)
    eng2 = Engine(EngineConfig(kv_blocks=416), Capacity(BETA)).run(OpenLoop([idle]))
    assert steps(eng2)["t"].iloc[0] == 0.0
    # synchronous scheduling: the next step
    eng3 = Engine(EngineConfig(kv_blocks=416, async_scheduling=False), Capacity(BETA)).run(
        OpenLoop([req(0, 0.0, 100, 400), req(1, 1.0005, 100, 5)]))
    s3 = steps(eng3)
    k3 = int(np.searchsorted(s3["t"].to_numpy(), 1.0005))
    assert s3["pt"].iloc[k3] == 100


def test_eos_stop_costs_one_wasted_step_and_max_tokens_stop_does_not():
    # at concurrency 1 the next request waited ~one decode step after an EOS stop only
    eos = Engine(EngineConfig(kv_blocks=416), Capacity(BETA)).run(OpenLoop([req(0, 0, 100, 3, max_tokens=10)]))
    length = Engine(EngineConfig(kv_blocks=416), Capacity(BETA)).run(OpenLoop([req(0, 0, 100, 3)]))
    assert len(eos.step_log) == 4 and len(length.step_log) == 3
    r = eos.finished[0]
    assert r.sampled == 3 and r.t_done == steps(eos)["t"].iloc[3]  # done before the wasted step


def test_preemption_recomputes_only_what_the_cache_lost():
    # 12 blocks of 64 tokens; two requests that cannot both finish in the cache
    cfg = EngineConfig(kv_blocks=12)
    a = req(0, 0.0, 300, 200)
    b = req(1, 0.0, 300, 200)
    eng = Engine(cfg, Capacity(BETA)).run(OpenLoop([a, b]))
    assert a.finished and b.finished
    assert eng.n_preemptions >= 1
    victim = b if b.preemptions else a
    assert victim.cache_hit_tokens > 0  # found its own blocks again
    assert eng.kv.num_free == 12 and all(x == 0 for x in eng.kv.ref)


def test_prefix_cache_shares_identical_prompts_and_evicts_oldest_freed_first():
    kv = KVCache(6, 64)
    keys = [("p", "x", j) for j in range(3)]
    blocks = kv.new(3)
    for b, k in zip(blocks, keys, strict=True):
        kv.seal(b, k)
    kv.release(blocks)  # tail first: the prompt head is evicted last
    assert kv.find(keys) == blocks
    kv.new(3)  # takes the three never-used blocks
    assert kv.find(keys) == blocks
    kv.new(1)  # now the oldest freed: x's tail block
    assert kv.find(keys) == blocks[:2]
    # an identical prompt arriving later finds the cached head
    eng = Engine(EngineConfig(kv_blocks=416), Capacity(BETA))
    eng.run(OpenLoop([req(0, 0.0, 200, 2, prompt_id="p1")]))
    eng.run(OpenLoop([req(1, 5.0, 200, 2, prompt_id="p1")]))
    assert eng.finished[1].cache_hit_tokens == 192  # three full blocks of 64
    assert steps(eng)["pt"].iloc[-2] == 8


def test_closed_loop_users_send_after_turnaround_until_stop():
    def make(k, t):
        return req(k, t, 100, 4)

    src = ClosedLoop([0.0, 0.0], make, turnaround_s=0.002, t_stop=1.0)
    eng = Engine(EngineConfig(kv_blocks=416), Capacity(BETA)).run(src)
    done = sorted(eng.finished, key=lambda r: r.t_send)
    assert all(r.t_send <= 1.0 for r in done)
    by_user = {}
    for r in done:
        by_user.setdefault(r.user, []).append(r)
    for rs in by_user.values():
        for prev, nxt in zip(rs, rs[1:], strict=False):
            assert math.isclose(nxt.t_send, prev.t_done + 0.0025 + 0.002, abs_tol=1e-9)


def test_capacity_scales_memory_and_compute_parts_and_replays_stalls_once():
    cap = Capacity(BETA, 0.0, 1.0, [1.2, 1.0], [1.0, 1.5], stalls=[(1.0, 100.0, True)])
    mem, cmp = cap.base_ms(1000, 10, 5000, 0)
    assert math.isclose(cap.step_ms(0.5, 1000, 10, 5000, 0), 1.2 * mem + cmp)
    assert math.isclose(cap.step_ms(1.1, 0, 10, 5000, 0), 1.0 * cap.base_ms(0, 10, 5000, 0)[0])  # decode: no stall
    assert math.isclose(cap.step_ms(1.2, 1000, 10, 5000, 0), mem + 1.5 * cmp + 100.0)  # prefill step takes it
    assert math.isclose(cap.step_ms(1.3, 1000, 10, 5000, 0), mem + 1.5 * cmp)  # once
    # the context term is per chunk: a small chunk after a long context is cheap
    small = cap.base_ms(69, 0, 0, 69 * 4061)[1]
    assert small < BETA["prefill_tokens"] * 69 + 0.1 * BETA["sum_prefill_kv_tokens"] * 4061


def test_capacity_traces_recover_factors_and_flag_a_stall():
    rng = np.random.default_rng(0)
    cap = Capacity(BETA)
    rows = []
    t = 1000.0
    for k in range(3000):
        sd = 1.2 if 20 <= (t - 1000.0) < 40 else 1.0
        sp = 1.3 if 30 <= (t - 1000.0) < 50 else 1.0
        if k % 5 == 0:
            n, dr, dkv, ctx = 512, 8, 4000, 0
        else:
            n, dr, dkv, ctx = 0, 8, 4000, 0
        mem, cmp = cap.base_ms(n, dr, dkv, n * ctx)
        el = (sd * mem + sp * cmp) * (1 + 0.01 * rng.standard_normal())
        if k == 1500:
            el += 300.0  # a one-off stall
        t += el / 1000.0
        rows.append({"t_wall": t + 0.06, "elapsed_ms": el, "prefill_tokens": n, "prefill_reqs": int(n > 0),
                     "decode_reqs": dr, "sum_decode_kv_tokens": dkv, "sum_prefill_kv_tokens": ctx})  # fmt: skip
    tr = capacity_traces(pd.DataFrame(rows), BETA)
    rel = tr["t"] - 1000.0
    assert abs(tr.loc[(rel > 23) & (rel < 37), "s_dec"].median() - 1.2) < 0.02
    assert abs(tr.loc[(rel > 5) & (rel < 15), "s_dec"].median() - 1.0) < 0.02
    assert abs(tr.loc[(rel > 34) & (rel < 46), "s_pf"].median() - 1.3) < 0.03
    assert abs(tr.loc[(rel > 5) & (rel < 15), "s_pf"].median() - 1.0) < 0.03
    stalls = tr.attrs["stalls"]
    assert len(stalls) == 1 and abs(stalls[0][1] - 300.0) < 15
