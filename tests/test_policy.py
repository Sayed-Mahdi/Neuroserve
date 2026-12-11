"""E1 policies on the simulator: capacity information and SLO-aware admission."""

import math

import numpy as np
import pandas as pd

from capdrift.sim import e1
from capdrift.sim.engine import Capacity, Engine, EngineConfig, OpenLoop, Request, Step, request_rows
from capdrift.sim.policy import (
    ModelCapacity,
    NowcastCapacity,
    OracleCapacity,
    ReactiveCapacity,
    SLOPolicy,
    _Integral,
)

BETA = {"intercept": 20.0, "prefill_tokens": 0.2}  # decode step 20 ms, prefill 0.2 ms/token


def _req(rid, t, prompt, max_tokens):
    return Request(rid=rid, t_send=t, t_arrive=t, prompt=prompt, output=max_tokens,
                   max_tokens=max_tokens, osl=max_tokens)  # fmt: skip


def _serve(reqs, policy=None, kv_blocks=400):
    eng = Engine(EngineConfig(kv_blocks=kv_blocks), Capacity(BETA))
    if policy is not None:
        policy.attach(eng)
    eng.run(OpenLoop(reqs))
    return pd.DataFrame(request_rows(eng.finished + eng.rejected, 2.5)).set_index("rid"), eng


def test_integral_inverts_piecewise_capacity():
    w = _Integral(0.0, 1.0, np.array([1.0, 2.0, 1.0]))
    assert math.isclose(w.w_at(2.0), 1.5) and math.isclose(w.w_at(3.0), 2.5)
    assert math.isclose(w.t_at(1.25), 1.5)
    assert math.isclose(w.t_at(w.w_at(0.5) + 1.0), 2.0)  # 0.5 s at s=1, then 1 s at s=2
    assert math.isclose(w.t_at(w.w_at(4.0) + 1.0), 5.0)  # past the end: the last bin holds


def test_oracle_sees_future_capacity_nowcast_only_the_present():
    cap = Capacity(BETA, 0.0, 1.0, [1.0, 1.0, 1.5, 1.5], [1.0, 1.0, 2.0, 2.0])
    o, n, m = OracleCapacity(cap), NowcastCapacity(cap), ModelCapacity()
    for x in (o, n, m):
        x.begin(1.0)
    assert o.factors(2.5) == (1.5, 2.0) and m.factors(2.5) == (1.0, 1.0)
    assert n.factors(2.5) == (1.0, 1.0)  # at t = 1 the present is s = 1
    assert math.isclose(o.adv_dec(1.0, 2000.0), 2.0 + 1.0 * 1.5)  # 1 s at 1.0, the rest at 1.5
    assert math.isclose(m.adv_dec(1.0, 2000.0), 3.0) and math.isclose(n.adv_dec(1.0, 2000.0), 3.0)
    n.begin(2.2)
    assert n.factors(0.0) == (1.5, 2.0) and math.isclose(n.adv_dec(2.2, 1000.0), 3.7)
    assert cap.stalls_used == 0


def test_reactive_tracks_a_capacity_change_and_ignores_a_one_off_stall():
    est = ReactiveCapacity(BETA, tau_s=1.0)
    t = 0.0

    def step(el_ms, decode=True):
        nonlocal t
        st = Step(t, el_ms, [], 0 if decode else 1000, 1, 0, 0)
        t = st.t_end
        est.observe(st)

    for _ in range(250):  # 6 s of decode steps 20 % slower than the model
        step(24.0)
    assert abs(est.sd - 1.2) < 0.01
    step(1.2 * 20.0 + 1.1 * 0.2 * 1000, decode=False)  # prefill step: compute part 10 % slow
    assert abs(est.sp - 1.1) < 1e-6 and abs(est.sd - 1.2) < 0.01  # it updates s_pf only
    step(240.0)  # a stall: ignored
    assert abs(est.sd - 1.2) < 0.01
    step(24.0)
    step(4.0)  # an outlier the other way does not count towards the run below
    for _ in range(2):  # a large change: ignored twice ...
        step(80.0)
    assert abs(est.sd - 1.2) < 0.01
    step(80.0)  # ... and taken from the third sample in a row on
    assert est.sd > 1.5


def test_tpot_check_holds_back_a_long_prefill_that_would_break_a_running_request():
    # A decodes 100 tokens at 20 ms per step; B's 6000-token prefill adds 1.2 s, which
    # would push A's TPOT to about 32 ms > 30 ms. FCFS admits B and A misses its TPOT;
    # the policy holds B back, then rejects it once its TTFT target can no longer be met.
    reqs = lambda: [_req(0, 0.0, 64, 100), _req(1, 0.5, 6000, 2)]  # noqa: E731
    fcfs, _ = _serve(reqs())
    assert fcfs.loc[0, "tpot_ms"] > 30.0 and not fcfs.loc[1, "rejected"]
    pol = SLOPolicy(BETA, 2000.0, 30.0, ModelCapacity())
    df, _ = _serve(reqs(), pol)
    assert df.loc[0, "tpot_ms"] <= 30.0
    assert df.loc[1, "rejected"]
    assert pol.decisions["wait"] > 0 and pol.decisions["reject_ttft"] == 1


def test_ttft_check_rejects_a_request_that_cannot_make_its_first_token_in_time():
    # Two 8000-token prompts at once: the second's first token would come after both
    # prefills (about 3.4 s), so it is rejected; FCFS serves it late.
    reqs = lambda: [_req(0, 0.0, 8000, 2), _req(1, 0.0, 8000, 2)]  # noqa: E731
    fcfs, _ = _serve(reqs())
    assert fcfs.loc[1, "ttft_ms"] > 2000.0
    df, _ = _serve(reqs(), SLOPolicy(BETA, 2000.0, 100.0, ModelCapacity()))
    assert not df.loc[0, "rejected"] and df.loc[0, "ttft_ms"] < 2000.0
    assert df.loc[1, "rejected"]


def test_kv_reservation_admits_only_what_fits_at_full_length():
    # 10 blocks of 64 tokens; each request needs 5 blocks at full length (256 + 64).
    reqs = [_req(i, 0.0, 256, 64) for i in range(3)]
    pol = SLOPolicy(BETA, 60_000.0, 1000.0, ModelCapacity(), kv_reserve=True)
    df, eng = _serve(reqs, pol, kv_blocks=10)
    assert eng.n_preemptions == 0 and not df["rejected"].any()
    assert df.loc[2, "queue_ms"] > df.loc[1, "queue_ms"]  # the third waited for a slot
    assert pol.decisions["wait"] > 0


def test_a_request_held_back_on_an_idle_engine_is_rejected_not_lost():
    eng = Engine(EngineConfig(kv_blocks=100), Capacity(BETA), gate=lambda r, t, e, b: "wait")
    eng.run(OpenLoop([_req(0, 0.0, 64, 4)]))
    assert len(eng.rejected) == 1 and not eng.waiting


def test_information_variants_tie_on_a_flat_trace():
    beta = {"intercept": 23.15, "prefill_tokens": 0.2003, "decode_reqs": 0.0642,
            "sum_decode_kv_tokens": 0.00022, "sum_prefill_kv_tokens": 0.00975}  # fmt: skip
    tr = e1.flat_trace(120)
    reqs = lambda: e1.workload(1.5, tr.duration, seed=3)  # noqa: E731
    out = {}
    for v, p in (("model", {}), ("reactive", {"tau_s": 1.0}), ("nowcast", {}), ("oracle", {})):
        df, _ = e1.simulate(tr, beta, reqs(), v, p, "interactive")
        out[v] = e1.score(df, "interactive", 10.0, 110.0)
    assert out["model"] == out["reactive"] == out["nowcast"] == out["oracle"]
    fcfs, _ = e1.simulate(tr, beta, reqs(), "fcfs", {}, "interactive")
    assert e1.score(fcfs, "interactive", 10.0, 110.0)["attain"] < out["model"]["attain"]


def test_single_factor_estimators():
    """reactive_scalar moves both factors together; packserve learns per batch-size
    segment from pure-decode steps only and leaves prefill at the model's cost."""
    from capdrift.sim.policy import PackServeCapacity, ScalarReactiveCapacity

    beta = {"intercept": 20.0, "prefill_tokens": 0.2}
    sc = ScalarReactiveCapacity(beta, tau_s=0.5)
    for k in range(20):  # decode steps at 1.2x
        sc.observe(Step(t_start=k * 0.1, elapsed_ms=24.0, entries=[], decode_reqs=4))
    assert sc.sd == sc.sp and abs(sc.sd - 1.2) < 0.02

    ps = PackServeCapacity(beta, weight=0.5)
    for k in range(30):
        ps.observe(Step(t_start=k * 0.1, elapsed_ms=24.0, entries=[], decode_reqs=4))  # segment of 4
        ps.observe(Step(t_start=k * 0.1, elapsed_ms=100.0, entries=[], prefill_tokens=300, decode_reqs=4))  # ignored
    ps.batch(3)  # padded to 4
    assert abs(ps.sd - 1.2) < 0.01 and ps.sp == 1.0
    ps.batch(16)  # never observed
    assert ps.sd == 1.0


def test_leave_one_run_out_tuning():
    import pandas as pd

    from capdrift.sim.e1_replay import loro

    rows = []
    for run, label in (("a_r1", "a"), ("a_r2", "a"), ("b_r1", "b")):
        for params, att in (('{"margin": 0.0}', 0.5), ('{"margin": 0.1}', 0.6)):
            if run == "a_r1":  # its own best is margin 0, the repeat's is margin 0.1
                att = 0.9 if params == '{"margin": 0.0}' else 0.1
            rows.append({"run": run, "label": label, "slo": "server", "variant": "model", "params": params,
                         "attain": att, "goodput_per_s": 1.0, "rejected": 0.0, "ttft_p90": 1.0, "tpot_p90": 1.0})
    ev = loro(pd.DataFrame(rows)).set_index("run")
    assert ev.loc["a_r1", "params"] == '{"margin": 0.1}' and ev.loc["a_r1", "attain"] == 0.1  # chosen on a_r2
    assert ev.loc["a_r1", "tuned_on"] == "repeats" and ev.loc["b_r1", "tuned_on"] == "other units"


def test_fast_memory_counterfactual_removes_only_the_slow_share():
    from capdrift.sim.e1_replay import fast_memory_factors

    s_dec, s_pf = np.array([1.0, 1.18, 1.09]), np.array([1.0, 0.97, 0.985])
    q = np.array([0.0, 1.0, 0.5])  # share of each bin's steps in the slow state
    d, p = fast_memory_factors(s_dec, s_pf, q, r_dec=1.18, r_pf=0.97)
    assert np.allclose(d, 1.0) and np.allclose(p, 1.0)
    d, p = fast_memory_factors(s_dec, s_pf, np.zeros(3), r_dec=1.18, r_pf=0.97)
    assert np.array_equal(d, s_dec) and np.array_equal(p, s_pf)  # no slow share: unchanged
