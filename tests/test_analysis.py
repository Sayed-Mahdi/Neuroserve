import numpy as np
import pandas as pd

from capdrift.analysis.e0 import fit_capacity, lead_lag, predictive_value, slo_impact


def synthetic_steps(seed=0, n=20000, factor=1.5):
    rng = np.random.default_rng(seed)
    t = np.sort(rng.uniform(0, 200, n))
    dec = rng.integers(1, 64, n)
    pf = np.where(rng.random(n) < 0.2, rng.integers(0, 2048, n), 0)
    true = np.where(((t - 10) % 40 < 15) & (t > 10), factor, 1.0)
    el = true * (8 + 0.25 * dec + 0.02 * pf) * rng.lognormal(0, 0.02, n)
    df = pd.DataFrame(
        dict(t_wall=t, elapsed_ms=el, prefill_tokens=pf.astype(float),
             decode_reqs=dec.astype(float), sum_decode_kv_tokens=0.0, sum_prefill_kv_tokens=0.0)
    )  # fmt: skip
    return df, t, true


def test_fit_capacity_recovers_planted_slowdown():
    df, t, true = synthetic_steps()
    trace, fit, _ = fit_capacity(df)
    truth = pd.Series(true).groupby((t // 1).astype(int)).median()
    s = trace["s"].to_numpy()[truth.index]
    assert np.corrcoef(s, truth.to_numpy())[0, 1] > 0.98
    ratio = np.median(s[truth.to_numpy() > 1.2]) / np.median(s[truth.to_numpy() < 1.2])
    assert abs(ratio - 1.5) < 0.03


def test_no_drift_gives_flat_trace():
    df, _, _ = synthetic_steps(factor=1.0)
    trace, _, _ = fit_capacity(df)
    assert trace["s"].dropna().std() < 0.02


def _leading_signal(lead=3, n=600):
    rng = np.random.default_rng(1)
    s = np.ones(n)
    for start in range(50, n, 80):
        s[start : start + 25] = 1.4
    clock = np.roll(2500 / s, -lead) + rng.normal(0, 5, n)  # clock drops `lead` bins early
    return pd.DataFrame({"t": np.arange(n, dtype=float), "s": s, "sm_clock_mhz": clock})


def test_lead_lag_finds_planted_lead():
    out = lead_lag(_leading_signal(lead=3))
    assert out["sm_clock_mhz"]["peak_lag_s"] == 3
    assert out["sm_clock_mhz"]["peak_corr"] < -0.9


def test_leading_telemetry_improves_short_horizon_prediction():
    out = predictive_value(_leading_signal(lead=3), horizons=(2,))
    assert out["h2s"]["telemetry_gain_vs_best_pct"] > 20


def test_lagging_telemetry_adds_little():
    df = _leading_signal(lead=0)
    df["sm_clock_mhz"] = np.roll(df["sm_clock_mhz"].to_numpy(), 3)  # now it lags
    out = predictive_value(df, horizons=(2,))
    assert out["h2s"]["telemetry_gain_vs_best_pct"] < 20


def test_slo_counts_errors_and_missing_ttft_as_failures():
    req = pd.DataFrame(
        {
            "t_start": [1.0, 2.0, 3.0, 4.0],
            "error": [False, True, False, False],
            "ttft_ms": [100.0, None, None, 3000.0],
            "itl_ms": [10.0, None, None, 10.0],
        }
    )
    trace = pd.DataFrame({"t": [0.0, 1.0, 2.0, 3.0, 4.0], "s": [1.0] * 5})
    summary, _ = slo_impact(req, trace, ttft_ms=2000, itl_ms=100)
    assert summary["requests"] == 4
    assert summary["errors_counted_as_failures"] == 1
    assert summary["attainment"] == 0.25


def confounded_steps(seed=0, n=20000):
    """Batch size is constant within each second and grows when capacity drops,
    as in a serving run where the queue builds up during a slowdown."""
    rng = np.random.default_rng(seed)
    t = np.sort(rng.uniform(0, 200, n))
    true = np.where(((t - 10) % 40 < 15) & (t > 10), 1.5, 1.0)
    dec = np.where(true > 1, 48, 16).astype(float)
    el = true * (8 + 0.25 * dec)
    return pd.DataFrame(dict(t_wall=t, elapsed_ms=el, prefill_tokens=0.0, decode_reqs=dec,
                             sum_decode_kv_tokens=0.0, sum_prefill_kv_tokens=0.0)), true  # fmt: skip


def test_joint_fit_is_confounded_and_flagged():
    df, true = confounded_steps()
    trace, fit, _ = fit_capacity(df)
    assert "confounded" in fit["method"]
    s = trace["s"].dropna()
    assert s.max() / s.min() < 1.4  # under-estimates the planted 1.5x


def test_calibration_reference_removes_the_confound():
    from capdrift.analysis.e0 import calibrate

    rng = np.random.default_rng(3)
    cal = pd.DataFrame(dict(t_wall=np.arange(3000.0), prefill_tokens=0.0,
                            decode_reqs=rng.integers(1, 64, 3000).astype(float),
                            sum_decode_kv_tokens=0.0, sum_prefill_kv_tokens=0.0))  # fmt: skip
    cal["elapsed_ms"] = 8 + 0.25 * cal["decode_reqs"]
    ref = calibrate(cal)
    df, true = confounded_steps()
    trace, fit, _ = fit_capacity(df, reference=ref)
    s = trace["s"].dropna()
    assert fit["method"] == "reference"
    assert abs(s.max() / s.min() - 1.5) < 1e-6


def test_gain_is_measured_against_the_best_baseline():
    """Telemetry that only repeats the current value must not show a gain."""
    df = _leading_signal(lead=0)
    df["sm_clock_mhz"] = 2500 / df["s"]  # same-time copy of s, no lead
    out = predictive_value(df, horizons=(1,))
    r = out["h1s"]
    # A least-squares predictor can still lose to persistence on MAE; that is why the
    # gain is taken against whichever baseline is better.
    assert r["best_baseline"] in ("persistence", "reactive")
    assert r["telemetry_gain_vs_best_pct"] < 10


def test_unrecorded_requests_count_as_failures(tmp_path):
    """AIPerf drops requests cancelled at the end of a finite grace period from its export."""
    import pandas as pd

    from capdrift.analysis.e0 import aiperf_accounting, slo_impact

    log = tmp_path / "aiperf" / "logs" / "aiperf.log"
    log.parent.mkdir(parents=True)
    log.write_text("x - NOTICE - Phase profiling (profiling) sending complete | sent=3,004, completed=1,680\n"
                   "y - NOTICE - Phase profiling (profiling) complete | completed=2,143, cancelled=861, errors=1,823\n")
    acc = aiperf_accounting(tmp_path)
    assert acc == {"aiperf_logs": 1, "sent": 3004, "completed": 2143, "cancelled": 861}
    req = pd.DataFrame({"t_start": [float(i) for i in range(2143)], "error": [False] * 320 + [True] * 1823,
                        "ttft_ms": 10.0, "itl_ms": 5.0})
    trace = pd.DataFrame({"t": [0.0], "s": [1.0]})
    out, _ = slo_impact(req, trace, 2000, 100, acc)
    assert out["attainment"] == 320 / 2143
    assert out["unrecorded_counted_as_failures"] == 861
    assert out["attainment_over_sent"] == 320 / 3004
