"""Online capacity estimators on real step logs (LOG L026).

Which online correction of the cost model predicts real step times best? Each run's
step log is replayed in order through the estimators the E1 policy can use
(capdrift.sim.policy):

  model            the calibrated cost model at reference capacity, never corrected;
  reactive         two factors, for the memory-bound and the compute-bound part,
                   each a time-based EMA (ours);
  reactive_scalar  one factor for the whole step, same EMA;
  packserve        one decode factor per batch-size segment, EMA weight per
                   pure-decode step (PackServe, arXiv 2609.33224); prefill at the
                   model's cost;
  packserve_cal    the same, with prefill at the model's cost times a constant: the
                   run's own median prefill factor (in-sample, so generous). What is
                   left between it and `reactive` is the value of tracking prefill
                   capacity over time rather than calibrating it once.

An estimator sees a step only after it has ended, and under vLLM's async scheduling
one step later still, so the prediction for step k uses steps up to k-2.

Two kinds of prediction are scored:
  next step   the elapsed time of step k, by step class (decode-only; prefill of at
              least 128 tokens), memory state (fast 11001 / slow 9001 MHz, from
              telemetry) and disturbance window (CPU load on / off);
  horizon H   the total time of steps k..k+H-1, with their real batch compositions
              and the estimator frozen at k: what an admission decision needs (TTFT
              spans a few steps, TPOT hundreds). Decision points every `every_s`.

Errors are relative: predicted / actual - 1. One-off stalls (as capacity_traces
finds them) are fed to the estimators, as a real scheduler would see them, but not
scored as next steps; they stay in horizon sums, where they hit all estimators alike.

Two references bound what any estimator could do: `binned` uses the run's own
per-second factors at the step's time (capacity_traces, not causal: the bin includes
the step), so its error is the step-to-step noise no capacity estimate removes."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pandas as pd

from capdrift.analysis.e0 import join_state, load_reference, load_steps, load_telemetry
from capdrift.sim.engine import Capacity
from capdrift.sim.policy import ModelCapacity, PackServeCapacity, ReactiveCapacity, ScalarReactiveCapacity
from capdrift.sim.replay import RECORD_LAG_S, _disturbance_windows, capacity_traces

LAG = 2  # prediction for step k uses steps <= k - LAG
PREFILL_MIN = 128  # a "prefill" step has at least this many prefill tokens (E0 coupling: 162)
FAST_MHZ, SLOW_MHZ = 11001, 9001
HORIZONS = (8, 64, 256)

ESTIMATORS: dict[str, Any] = {
    "model": lambda beta: ModelCapacity(),
    **{f"reactive tau={t:g}": (lambda beta, t=t: ReactiveCapacity(beta, t)) for t in (0.25, 1.0, 4.0)},
    **{f"reactive_scalar tau={t:g}": (lambda beta, t=t: ScalarReactiveCapacity(beta, t)) for t in (0.25, 1.0, 4.0)},
    **{f"packserve w={w:g}": (lambda beta, w=w: PackServeCapacity(beta, w)) for w in (0.02, 0.1, 0.3)},
}


def family(name: str) -> str:
    return name.split(" ")[0]


# ---------- one run ----------


def step_table(run: Path, beta: dict[str, float]) -> pd.DataFrame:
    """The run's steps with model terms, stalls, memory state and disturbance label."""
    steps = load_steps(run)
    cap = Capacity(beta)
    n_pf = steps["prefill_tokens"].to_numpy(float)
    reqs = np.maximum(steps["prefill_reqs"].fillna(1).to_numpy(float), 1) if "prefill_reqs" in steps else 1.0
    pairs = (n_pf / reqs) * steps["sum_prefill_kv_tokens"].to_numpy(float)
    dr = steps["decode_reqs"].to_numpy(float)
    dkv = steps["sum_decode_kv_tokens"].to_numpy(float)
    mem, cmp = cap.base_ms(n_pf, dr, dkv, pairs)
    el = steps["elapsed_ms"].to_numpy(float)
    t_end = steps["t_wall"].to_numpy(float) - RECORD_LAG_S
    tr = capacity_traces(steps, beta, 1.0)
    stall_starts = {round(s[0], 9) for s in tr.attrs["stalls"]}
    t_start = t_end - el / 1000.0
    stall = np.array([round(x, 9) in stall_starts for x in t_start])
    b = np.clip(((t_end - float(tr["t"].iloc[0])) // 1.0).astype(int), 0, len(tr) - 1)
    df = pd.DataFrame({"t_end": t_end, "el": el, "pt": n_pf, "dr": dr, "dkv": dkv, "pairs": pairs,
                       "mem": mem, "cmp": cmp, "stall": stall,
                       "bin_sd": tr["s_dec"].to_numpy()[b], "bin_sp": tr["s_pf"].to_numpy()[b]})  # fmt: skip
    tel = load_telemetry(run)
    if not tel.empty and "mem_clock_mhz" in tel:
        j = join_state(steps.reset_index(drop=True), tel)
        mhz = j["mem_clock_mhz"].to_numpy()
        df["mem_state"] = np.where(mhz == FAST_MHZ, "fast", np.where(mhz == SLOW_MHZ, "slow", "other"))
    else:
        df["mem_state"] = "unknown"
    df["cpu"] = "none"
    w = _disturbance_windows(run)
    if w:
        lab = np.full(len(df), "off", dtype=object)
        for a, z in w["on"]:
            lab[(t_end >= a) & (t_end < z)] = "on"
        lab[(t_end < w["t0"]) | (t_end >= w["t_end"])] = "none"
        df["cpu"] = lab
    df["cls"] = np.where(n_pf == 0, "decode", np.where(n_pf >= PREFILL_MIN, "prefill", "small_prefill"))
    return df


def _predict(est: ModelCapacity, mem: np.ndarray, cmp: np.ndarray, dr: np.ndarray) -> np.ndarray:
    if isinstance(est, PackServeCapacity):
        seg = np.minimum(np.searchsorted(est.CAPTURE, np.maximum(dr, 1)), len(est.CAPTURE) - 1)
        return est.f[seg] * mem + est.sp * cmp  # sp: 1, or the run's static prefill scale (packserve_cal)
    return est.sd * mem + est.sp * cmp


def static_prefill_scale(df: pd.DataFrame) -> float:
    """The run's median implied prefill factor: a static prefill model calibrated on this
    very run (in-sample, so generous to the estimator that gets it)."""
    p = df[~df["stall"] & (df["cls"] == "prefill")]
    return float(((p["el"] - p["bin_sd"] * p["mem"]) / p["cmp"]).median()) if len(p) else 1.0


def replay(df: pd.DataFrame, beta: dict[str, float], every_s: float = 1.0,
           horizons: tuple[int, ...] = HORIZONS) -> tuple[pd.DataFrame, pd.DataFrame]:  # fmt: skip
    """Next-step predictions (one column per estimator) and horizon predictions."""
    n = len(df)
    mem, cmp, dr, el = (df[c].to_numpy(float) for c in ("mem", "cmp", "dr", "el"))
    obs = [SimpleNamespace(prefill_tokens=int(r.pt), decode_reqs=int(r.dr), decode_kv=int(r.dkv),
                           prefill_pairs=float(r.pairs), elapsed_ms=float(r.el), t_end=float(r.t_end))
           for r in df.itertuples()]  # fmt: skip
    ests = {k: f(beta) for k, f in ESTIMATORS.items()}
    cal = PackServeCapacity(beta, 0.1)
    cal.sp = static_prefill_scale(df)
    ests["packserve_cal w=0.1"] = cal
    nxt = {k: np.empty(n) for k in ests}
    cum = np.concatenate([[0.0], np.cumsum(el)])
    hz_rows: list[dict[str, Any]] = []
    t_next = df["t_end"].iloc[0] + 30.0  # let the estimators settle first
    for k in range(n):
        if k >= LAG:
            for e in ests.values():
                e.observe(obs[k - LAG])
        for name, e in ests.items():
            nxt[name][k] = _predict(e, mem[k : k + 1], cmp[k : k + 1], dr[k : k + 1])[0]
        if df["t_end"].iat[k] >= t_next:
            t_next = df["t_end"].iat[k] + every_s
            for H in horizons:
                if k + H > n:
                    continue
                actual = cum[k + H] - cum[k]
                sl = slice(k, k + H)
                row = {"k": k, "H": H, "actual_ms": actual,
                       "binned": float((df["bin_sd"].to_numpy()[sl] * mem[sl] + df["bin_sp"].to_numpy()[sl] * cmp[sl]).sum()),
                       "cmp_share": float(cmp[sl].sum() / (mem[sl].sum() + cmp[sl].sum()))}  # fmt: skip
                for name, e in ests.items():
                    row[name] = float(_predict(e, mem[sl], cmp[sl], dr[sl]).sum())
                hz_rows.append(row)
    pred = pd.DataFrame(nxt)
    pred["binned"] = df["bin_sd"].to_numpy() * mem + df["bin_sp"].to_numpy() * cmp
    return pred, pd.DataFrame(hz_rows)


# ---------- scoring ----------


def _err(pred: np.ndarray, actual: np.ndarray) -> dict[str, float]:
    e = pred / actual - 1.0
    return {"n": int(len(e)), "mdape": float(np.median(np.abs(e))) if len(e) else np.nan,
            "mape": float(np.mean(np.abs(e))) if len(e) else np.nan,
            "bias": float(np.median(e)) if len(e) else np.nan}  # fmt: skip


def score_run(name: str, df: pd.DataFrame, pred: pd.DataFrame, hz: pd.DataFrame) -> pd.DataFrame:
    rows = []
    ok = ~df["stall"].to_numpy()
    ok[: LAG + 50] = False  # warm-up
    est_cols = [c for c in pred.columns]
    groups: dict[str, np.ndarray] = {}
    for cls in ("decode", "prefill"):
        groups[f"step {cls}"] = ok & (df["cls"] == cls).to_numpy()
        for ms in ("fast", "slow"):
            groups[f"step {cls} mem={ms}"] = groups[f"step {cls}"] & (df["mem_state"] == ms).to_numpy()
        for c in ("on", "off"):
            groups[f"step {cls} cpu={c}"] = groups[f"step {cls}"] & (df["cpu"] == c).to_numpy()
    actual = df["el"].to_numpy()
    for g, m in groups.items():
        if m.sum() < 20:
            continue
        for c in est_cols:
            rows.append({"run": name, "group": g, "estimator": c, **_err(pred[c].to_numpy()[m], actual[m])})
    if not hz.empty:
        k = hz["k"].to_numpy()
        mem_state = df["mem_state"].to_numpy()[k]
        cpu = df["cpu"].to_numpy()[k]
        for H in sorted(hz["H"].unique()):
            base = (hz["H"] == H).to_numpy()
            sub = {f"horizon {H}": base,
                   f"horizon {H} mem=fast": base & (mem_state == "fast"),
                   f"horizon {H} mem=slow": base & (mem_state == "slow"),
                   f"horizon {H} cpu=on": base & (cpu == "on"),
                   f"horizon {H} cpu=off": base & (cpu == "off"),
                   f"horizon {H} prefill-heavy": base & (hz["cmp_share"].to_numpy() >= 0.25)}  # fmt: skip
            for g, m in sub.items():
                if m.sum() < 10:
                    continue
                for c in est_cols:
                    rows.append({"run": name, "group": g, "estimator": c,
                                 **_err(hz[c].to_numpy()[m], hz["actual_ms"].to_numpy()[m])})  # fmt: skip
    return pd.DataFrame(rows)


def factor_by_state(df: pd.DataFrame) -> pd.DataFrame:
    """Per-step implied factors by memory state and CPU window: decode-only steps give
    s_dec = el / mem; prefill steps give s_pf = (el - binned s_dec * mem) / cmp."""
    ok = ~df["stall"]
    dec = df[ok & (df["cls"] == "decode")]
    pf = df[ok & (df["cls"] == "prefill")]
    rows = []
    for key in ("mem_state", "cpu"):
        for v in sorted(df[key].unique()):
            d, p = dec[dec[key] == v], pf[pf[key] == v]
            rows.append({"split": key, "value": v, "n_decode": len(d), "n_prefill": len(p),
                         "s_dec_median": float((d["el"] / d["mem"]).median()) if len(d) else np.nan,
                         "s_pf_median": float(((p["el"] - p["bin_sd"] * p["mem"]) / p["cmp"]).median()) if len(p) else np.nan})  # fmt: skip
    return pd.DataFrame(rows)


# ---------- report ----------


def render(scores: pd.DataFrame, factors: pd.DataFrame, meta: dict[str, Any]) -> str:
    out = ["# Online capacity estimators on real step logs", ""]
    out.append(f"Settings: {json.dumps(meta)}")
    out.append("")
    out.append("Error = predicted / actual − 1. MdAPE: median absolute error; bias: median error. "
               "Each family's best setting by mean MdAPE over all groups and runs is shown first; "
               "`binned` is the non-causal per-second reference (step noise floor).")  # fmt: skip
    out.append("")
    fam_best = {}
    for fam, g in scores.groupby(scores["estimator"].map(family)):
        fam_best[fam] = g.groupby("estimator")["mdape"].mean().idxmin()
    fams = ("model", "reactive", "reactive_scalar", "packserve", "packserve_cal")
    show = [fam_best[f] for f in fams if f in fam_best] + ["binned"]
    out.append("## Implied factors by state (median over steps)")
    out.append("")
    out.append("| run | split | value | decode steps | s_dec | prefill steps | s_pf |")
    out.append("|---|---|---|---|---|---|---|")
    for r in factors.itertuples():
        out.append(f"| {r.run} | {r.split} | {r.value} | {r.n_decode} | {r.s_dec_median:.3f} | "
                   f"{r.n_prefill} | {r.s_pf_median:.3f} |")  # fmt: skip
    out.append("")
    for run, g in scores.groupby("run", sort=False):
        out.append(f"## {run}: MdAPE % (bias %)")
        out.append("")
        out.append("| group | n | " + " | ".join(show) + " |")
        out.append("|---|---|" + "---|" * len(show))
        for grp, h in g.groupby("group", sort=False):
            h = h.set_index("estimator")
            cells = [f"{100 * h.at[e, 'mdape']:.1f} ({100 * h.at[e, 'bias']:+.1f})" if e in h.index else "–" for e in show]
            out.append(f"| {grp} | {int(h['n'].iloc[0])} | " + " | ".join(cells) + " |")
        out.append("")
    out.append("## All settings: MdAPE % averaged over groups, per run")
    out.append("")
    piv = scores.pivot_table(index="estimator", columns="run", values="mdape", aggfunc="mean") * 100
    out.append("| estimator | " + " | ".join(piv.columns) + " |")
    out.append("|---|" + "---|" * len(piv.columns))
    for e, r in piv.iterrows():
        out.append(f"| {e} | " + " | ".join(f"{x:.2f}" for x in r) + " |")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="capdrift-estimators", description=__doc__.splitlines()[0])
    ap.add_argument("--reference", type=Path, required=True, help="calibration run or calibration.json")
    ap.add_argument("--runs", type=Path, nargs="+", required=True)
    ap.add_argument("--every", type=float, default=1.0, help="seconds between horizon decision points")
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    beta = load_reference(a.reference)["beta_ms"]
    scores, factors = [], []
    for run in a.runs:
        name = run.name.split("_", 1)[1] if "_" in run.name else run.name
        df = step_table(run, beta)
        pred, hz = replay(df, beta, a.every)
        scores.append(score_run(name, df, pred, hz))
        f = factor_by_state(df)
        f.insert(0, "run", name)
        factors.append(f)
        print(f"{name}: {len(df)} steps, {int(df['stall'].sum())} stalls, {len(hz)} horizon predictions", flush=True)
    scores_df, factors_df = pd.concat(scores, ignore_index=True), pd.concat(factors, ignore_index=True)
    meta = {"lag_steps": LAG, "prefill_min_tokens": PREFILL_MIN, "horizons": list(HORIZONS), "every_s": a.every}
    text = render(scores_df, factors_df, meta)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        scores_df.to_csv(a.out / "scores.csv", index=False)
        factors_df.to_csv(a.out / "factors_by_state.csv", index=False)
        (a.out / "report.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
