"""Capacity prediction across runs: which predictors fail, where, and why (LOG L023).

For every run, a 1 s capacity trace s(t) (observed step time / reference cost model,
as in `e0.fit_capacity`) is joined with NVML telemetry and the run's own timeline.
Every predictor is causal: at the end of bin t it uses bins <= t only, and it forecasts
the **mean capacity over the next h seconds**, the horizon over which an admitted
request runs. Learned predictors are trained on the other runs (leave one run out),
never on the run they are scored on: a chronological split inside one short run
learned a spurious temperature trend in L021.

Errors are broken down by regime, because an average hides where prediction fails:

- ``switch_now``: the memory-clock state changed in the last second. NVML shows it at
  once; step times averaged over the bin do not yet.
- ``switch_future``: the state changes within the horizon. Only a lead signal helps.
- ``edge_future``: a scheduled disturbance switches within the horizon. Known in advance
  for predictable disturbances (protocol §5).
- ``phase_edge``: the workload mix changes (an AIPerf phase boundary). This moves s(t)
  through cost-model error, not capacity, and is reported apart.
- ``steady``: none of these.

Predictors:

- ``persistence``: the last bin's s.
- ``ema``: exponentially weighted mean of s (the reactive baseline of RESEARCH_DIRECTION
  §2.6, PackServe-style), smoothing chosen on the training runs.
- ``state_nowcast``: reads the memory-clock state from NVML. It keeps an EMA of the
  state-normalised capacity ``s / R**slow_frac`` and multiplies by ``R`` if the GPU is
  in the slow state at the end of the bin. ``R`` (slow/fast step time) is measured on
  the training runs. It reacts to a switch without waiting for step times.
- ``telemetry_raw``: the model of `e0.predictive_value` (EMAs plus raw telemetry
  levels and 5 s changes, ridge), now trained across runs.
- ``telemetry_structured``: corrects ``state_nowcast`` with features that could lead a
  change (recent limit drops, headroom below the ceiling, SM clock, current state, and
  the prefill tokens of the last two seconds, which precede state switches, L023); no
  temperature (L021).
- ``state_share``: the recent share of time in the slow state times the remembered
  level of each state; hedges when states alternate within seconds.
- ``state_oracle (not causal)``: knows the future memory state, not the future level.
  Its error is what would remain if state switches were forecast perfectly.
- ``schedule_aware`` (runs with a scheduled disturbance only): ``state_nowcast`` times
  the ON/OFF factor for the share of the horizon that will be ON, with the factor
  estimated from the run's own completed cycles (causal).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from capdrift.analysis.e0 import (
    fit_capacity,
    load_reference,
    load_steps,
    load_telemetry,
    memory_state_effect,
    read_jsonl,
)

SLOW_MAX_MHZ = 10000.0  # active memory clocks below this are the slow state (9001 MHz here)
IDLE_MAX_MHZ = 1000.0  # 810 / 405 MHz: idle states, not serving states
HORIZONS = (1, 5, 10, 30)
REGIMES = ("switch_now", "switch_future", "edge_future", "phase_edge", "steady")
MIN_STEPS_PER_BIN = 10  # fewer: a bursty phase (e.g. long prefills at concurrency 2), not serving


# ---------- per-run bins ----------


def memory_switches(tel: pd.DataFrame, stable_s: float = 1.0) -> pd.DataFrame:
    """Changes of the *stable* memory-clock state (constant over a centred `stable_s`
    window), ignoring idle clocks. Returns t_wall and the new state (1 = slow)."""
    t = tel[["t_wall", "mem_clock_mhz"]].dropna().sort_values("t_wall").reset_index(drop=True)
    if t.empty:
        return pd.DataFrame(columns=["t_wall", "to_slow"])
    idx = pd.to_datetime(t["t_wall"], unit="s")
    mem = pd.Series(t["mem_clock_mhz"].to_numpy(), index=idx)
    w = f"{int(stable_s * 1000)}ms"
    lo = mem.rolling(w).min().to_numpy()
    hi = mem.rolling(w).max().to_numpy()
    stable = np.where(lo == hi, t["mem_clock_mhz"].to_numpy(), np.nan)
    stable = np.where(stable > IDLE_MAX_MHZ, stable, np.nan)
    # the trailing window ends `stable_s` after the samples it vouches for: shift back by half
    st = pd.DataFrame({"t_wall": t["t_wall"].to_numpy() - stable_s / 2, "state": stable}).dropna()
    slow = (st["state"] < SLOW_MAX_MHZ).astype(int)
    ch = slow.diff().fillna(0) != 0
    return pd.DataFrame({"t_wall": st["t_wall"][ch].to_numpy(), "to_slow": slow[ch].to_numpy()})


def run_bins(run: Path, ref: dict, bin_s: float = 1.0) -> pd.DataFrame:
    """One row per bin: capacity s, steps, telemetry means, memory state, disturbance and
    workload-phase timeline."""
    steps = load_steps(run)
    trace, _, _ = fit_capacity(steps, bin_s, reference=ref)
    t0 = float(steps["t_wall"].iloc[0])
    nb = len(trace)
    df = pd.DataFrame({"i": np.arange(nb), "t": t0 + np.arange(nb) * bin_s, "s": trace["s"].to_numpy()})
    sb = ((steps["t_wall"] - t0) // bin_s).astype(int)
    df["n_steps"] = df["i"].map(sb.value_counts()).fillna(0).astype(int)
    df["prefill_tok"] = df["i"].map(steps.groupby(sb)["prefill_tokens"].sum()).fillna(0.0)
    df.loc[df["n_steps"] < MIN_STEPS_PER_BIN, "s"] = np.nan

    tel = load_telemetry(run)
    if not tel.empty:
        tel = tel.assign(i=((tel["t_wall"] - t0) // bin_s).astype(int))
        tel = tel[(tel["i"] >= 0) & (tel["i"] < nb)]
        active = tel["mem_clock_mhz"] > IDLE_MAX_MHZ
        tel = tel.assign(slow=((tel["mem_clock_mhz"] < SLOW_MAX_MHZ) & active).astype(float).where(active))
        agg = tel.groupby("i").agg(slow_frac=("slow", "mean"), limit=("power_limit_w", "mean"),
                                   limit_min=("power_limit_w", "min"), sm=("sm_clock_mhz", "mean"),
                                   power=("power_w", "mean"), temp=("temp_c", "mean"))  # fmt: skip
        # state at the end of the bin, confirmed by 0.5 s of identical active readings
        # (single-sample flickers, L018, must not flip it); otherwise carried forward
        st = tel[active].sort_values("t_wall")
        slow_s = (st["mem_clock_mhz"] < SLOW_MAX_MHZ).astype(float)
        k = 10
        conf = slow_s.rolling(k).min().eq(slow_s.rolling(k).max())
        last = slow_s.where(conf).groupby(st["i"]).last()
        agg["slow_end"] = last
        df = df.join(agg, on="i")
        df["slow_end"] = df["slow_end"].ffill()
        sw = memory_switches(tel)
        sw_bins = ((sw["t_wall"] - t0) // bin_s).astype(int)
        df["switch"] = df["i"].isin(set(sw_bins[(sw_bins >= 0) & (sw_bins < nb)])).astype(int)
    else:
        for c in ("slow_frac", "limit", "limit_min", "sm", "power", "temp", "slow_end"):
            df[c] = np.nan
        df["switch"] = 0

    # scheduled disturbance (predictable or not, the schedule is logged)
    hdr = next((r for r in read_jsonl(run / "disturbance.jsonl") if r.get("type") == "header"), None)
    df["dist_on"] = 0.0
    df["dist_edge"] = 0
    df["has_disturbance"] = bool(hdr and hdr.get("schedule"))
    if df["has_disturbance"].iloc[0]:
        a0 = hdr["t_wall_start"]
        lo, hi = df["t"].to_numpy(), df["t"].to_numpy() + bin_s
        for a, b in hdr["schedule"]:
            a, b = a0 + a, a0 + b
            df["dist_on"] += np.clip(np.minimum(hi, b) - np.maximum(lo, a), 0, None) / bin_s
            for e in (a, b):
                df.loc[(lo <= e) & (e < hi), "dist_edge"] = 1
        df["predictable"] = bool(hdr.get("predictable", hdr["args"].get("mode") == "periodic"))

    # workload phases from the runner's timeline
    m = json.loads((run / "manifest.json").read_text()) if (run / "manifest.json").exists() else {}
    df["phase_edge"] = 0
    for e in m.get("events", []):
        if e.get("event") in ("load_start", "load_end"):
            k = int((e["t_wall"] - t0) // bin_s)
            if 0 <= k < nb:
                df.loc[k, "phase_edge"] = 1
    df["run"] = run.name
    return df


def state_ratio(runs: list[Path]) -> float:
    """Slow/fast decode step time at matched work (L017), pooled over `runs`."""
    num, den = 0.0, 0.0
    for run in runs:
        eff = memory_state_effect(load_steps(run), load_telemetry(run))
        ref = eff.get("reference_mem_clock_mhz")
        for c in eff.get("matched_comparisons", []):
            w = min(c["n"], c["n_ref"])
            slow_row = c["mem_clock_mhz"] < SLOW_MAX_MHZ
            slow_ref = ref is not None and ref < SLOW_MAX_MHZ
            if slow_row == slow_ref:
                continue
            r = c["step_time_ratio_vs_ref"] if slow_row else 1 / c["step_time_ratio_vs_ref"]
            num += w * np.log(r)
            den += w
    return float(np.exp(num / den)) if den else 1.2


# ---------- predictors (all causal) ----------


def _ema(x: np.ndarray, alpha: float, reset_gap: int = 10) -> np.ndarray:
    """EMA over the valid values of x; a gap longer than `reset_gap` bins restarts it.
    out[i] uses x[<= i] only; NaN until the first value."""
    out = np.full(len(x), np.nan)
    m, gap = np.nan, 0
    for i, v in enumerate(x):
        if np.isnan(v):
            gap += 1
            if gap > reset_gap:
                m = np.nan
        else:
            m = v if np.isnan(m) else alpha * v + (1 - alpha) * m
            gap = 0
        out[i] = m
    return out


def _ffill(x: np.ndarray, limit: int = 5) -> np.ndarray:
    return pd.Series(x).ffill(limit=limit).to_numpy()


def target(df: pd.DataFrame, h: int) -> np.ndarray:
    """Mean s over bins i+1 .. i+h, if at least half of them have s."""
    s = df["s"].to_numpy()
    out = np.full(len(s), np.nan)
    for i in range(len(s) - h):
        w = s[i + 1 : i + 1 + h]
        if np.isfinite(w).sum() >= max(1, (h + 1) // 2):
            out[i] = np.nanmean(w)
    return out


def regimes(df: pd.DataFrame, h: int) -> np.ndarray:
    sw = df["switch"].to_numpy()
    edge = df["dist_edge"].to_numpy()
    ph = df["phase_edge"].to_numpy()
    n = len(df)
    lab = np.full(n, "steady", object)
    for i in range(n):
        fut = slice(i + 1, min(n, i + 1 + h))
        if sw[max(0, i - 1) : i + 1].any():
            lab[i] = "switch_now"
        elif sw[fut].any():
            lab[i] = "switch_future"
        elif edge[fut].any():
            lab[i] = "edge_future"
        elif ph[max(0, i - 5) : min(n, i + 1 + h)].any():
            lab[i] = "phase_edge"
    return lab


def features_raw(df: pd.DataFrame) -> pd.DataFrame:
    s = _ffill(df["s"].to_numpy())
    f = pd.DataFrame({"s_now": s, **{f"ema_{a}": _ema(df["s"].to_numpy(), a) for a in (0.5, 0.1, 0.02)}})
    for c in ("sm", "slow_frac", "power", "temp", "limit"):
        x = pd.Series(df[c].to_numpy()).ffill(limit=5)
        f[c] = x.to_numpy()
        f[f"d5_{c}"] = (x - x.shift(5)).to_numpy()
    return f


def features_structured(df: pd.DataFrame, ceiling: float = 120.0) -> pd.DataFrame:
    lim = pd.Series(df["limit"].to_numpy()).ffill(limit=5)
    lmin = pd.Series(df["limit_min"].to_numpy()).ffill(limit=5)
    sm = pd.Series(df["sm"].to_numpy()).ffill(limit=5).clip(lower=100)
    return pd.DataFrame({
        "drop_1s": (lim.shift(1) - lmin).clip(lower=0).to_numpy(),
        "drop_5s": (lim.shift(5) - lim).to_numpy(),
        "headroom": (ceiling - lim).to_numpy(),
        "log_sm": np.log(sm / 2000.0).to_numpy(),
        "slow_end": pd.Series(df["slow_end"].to_numpy()).ffill(limit=5).to_numpy(),
        # prefill bursts precede memory-state switches (L023): the scheduler's own work
        "log_prefill_now": np.log1p(df["prefill_tok"].to_numpy()),
        "log_prefill_prev": np.log1p(df["prefill_tok"].shift(1).fillna(0).to_numpy()),
    })  # fmt: skip


def state_nowcast(df: pd.DataFrame, R: float, alpha: float, stale_bins: int = 120) -> np.ndarray:
    """Capacity level remembered per memory-clock state. Pure bins of a state (>= 95 % of
    its samples in it) update that state's EMA; the prediction is the level of the state
    NVML shows at the end of the bin. A state with no level younger than `stale_bins`
    is predicted from the other state's level and the ratio R."""
    s = df["s"].to_numpy()
    sf = df["slow_frac"].to_numpy()
    end = df["slow_end"].to_numpy()
    lvl = {0: np.nan, 1: np.nan}
    age = {0: 10**9, 1: 10**9}
    out = np.full(len(s), np.nan)
    for i in range(len(s)):
        for st_ in (0, 1):
            age[st_] += 1
        if np.isfinite(s[i]) and np.isfinite(sf[i]) and (sf[i] <= 0.05 or sf[i] >= 0.95):
            st_ = int(sf[i] >= 0.95)
            lvl[st_] = s[i] if not np.isfinite(lvl[st_]) or age[st_] > stale_bins else alpha * s[i] + (1 - alpha) * lvl[st_]
            age[st_] = 0
        if not np.isfinite(end[i]):
            continue
        cur = int(end[i])
        if age[cur] <= stale_bins and np.isfinite(lvl[cur]):
            out[i] = lvl[cur]
        elif age[1 - cur] <= stale_bins and np.isfinite(lvl[1 - cur]):
            out[i] = lvl[1 - cur] * (R if cur == 1 else 1 / R)
    return out


def state_oracle(df: pd.DataFrame, R: float, alpha: float, h: int) -> np.ndarray:
    """NOT causal: knows the future memory state (share of each future bin in the slow
    state) but not the future level; levels come from the past as in `state_nowcast`.
    Its error is what remains once state switches are forecast perfectly."""
    lv_slow = _state_levels(df, R, alpha, 1)
    lv_fast = _state_levels(df, R, alpha, 0)
    sf = pd.Series(df["slow_frac"].to_numpy()).ffill(limit=5).to_numpy()
    out = np.full(len(df), np.nan)
    for i in range(len(df) - h):
        f = sf[i + 1 : i + 1 + h]
        if np.isfinite(f).all() and np.isfinite(lv_slow[i]) and np.isfinite(lv_fast[i]):
            out[i] = np.mean(f * lv_slow[i] + (1 - f) * lv_fast[i])
    return out


def state_share(df: pd.DataFrame, R: float, alpha: float, beta: float) -> np.ndarray:
    """Expected capacity over the horizon from the recent *share* of time in the slow
    state (EMA of slow_frac, smoothing `beta`) and the remembered level of each state.
    Hedges between the states instead of betting on the current one; suited to states
    that alternate within seconds."""
    lv_slow = _state_levels(df, R, alpha, 1)
    lv_fast = _state_levels(df, R, alpha, 0)
    share = _ema(df["slow_frac"].to_numpy(), beta)
    return share * lv_slow + (1 - share) * lv_fast


def dwell_times(df: pd.DataFrame) -> dict[str, Any]:
    """Lengths of uninterrupted stretches of pure-state bins (>= 95 % of samples in one
    state) during serving, per state. Seconds; a stretch cut by a gap is not counted."""
    sf = df["slow_frac"].to_numpy()
    serving = df["n_steps"].to_numpy() >= MIN_STEPS_PER_BIN
    lab = np.where(~serving | ~np.isfinite(sf), -1, np.where(sf >= 0.95, 1, np.where(sf <= 0.05, 0, 2)))
    runs: dict[int, list[int]] = {0: [], 1: []}
    cur, n = None, 0
    for x in [*lab, -1]:
        if x == cur:
            n += 1
            continue
        if cur in (0, 1) and x != -1:  # closed by a switch, not by a gap or the end
            runs[cur].append(n)
        cur, n = x, 1
    out = {}
    for st_, name in ((0, "fast"), (1, "slow")):
        v = np.array(runs[st_], float)
        out[name] = ({"n": int(len(v)), "median_s": float(np.median(v)), "p90_s": float(np.percentile(v, 90)),
                      "share_le_3s": round(float((v <= 3).mean()), 3), "max_s": float(v.max())}
                     if len(v) else {"n": 0})  # fmt: skip
    return out


def _state_levels(df: pd.DataFrame, R: float, alpha: float, which: int) -> np.ndarray:
    """Level of state `which` known at the end of each bin (the other state's level x R
    if this one has none)."""
    d = df.copy()
    d["slow_end"] = float(which)
    return state_nowcast(d, R, alpha)


def schedule_factor(df: pd.DataFrame, R: float, h: int) -> np.ndarray:
    """ON/OFF factor from the run's own completed bins (causal), applied to the change in
    ON share between now and the horizon. Needs the logged schedule. The memory-state
    effect is removed first, so the factor is the disturbance's effect within a state."""
    if not df["has_disturbance"].iloc[0]:
        return np.ones(len(df))
    on = df["dist_on"].to_numpy()
    slow_frac = pd.Series(df["slow_frac"].to_numpy()).ffill(limit=5).fillna(0).to_numpy()
    base = np.log(df["s"].to_numpy()) - slow_frac * np.log(R)
    out = np.ones(len(df))
    for i in range(len(df)):
        b_on = base[: i + 1][(on[: i + 1] > 0.99) & np.isfinite(base[: i + 1])]
        b_off = base[: i + 1][(on[: i + 1] < 0.01) & np.isfinite(base[: i + 1])]
        fut = on[i + 1 : i + 1 + h]
        if len(b_on) >= 20 and len(b_off) >= 20 and len(fut):
            d = np.median(b_on[-60:]) - np.median(b_off[-60:])
            out[i] = np.exp(d * (fut.mean() - on[i]))
    return out


def _mae(pred: np.ndarray, y: np.ndarray) -> float:
    ok = np.isfinite(pred) & np.isfinite(y)
    return float(np.abs(pred[ok] - y[ok]).mean()) if ok.any() else float("inf")


def _ridge(X: np.ndarray, y: np.ndarray, lam: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1
    Z = np.column_stack([np.ones(len(X)), (X - mu) / sd])
    L = lam * np.eye(Z.shape[1])
    L[0, 0] = 0
    w = np.linalg.solve(Z.T @ Z + L, Z.T @ y)
    return w, mu, sd


def _apply(w: np.ndarray, mu: np.ndarray, sd: np.ndarray, X: np.ndarray) -> np.ndarray:
    return np.column_stack([np.ones(len(X)), (X - mu) / sd]) @ w


# ---------- evaluation ----------


def evaluate(bins: dict[str, pd.DataFrame], R_by_heldout: dict[str, float],
             horizons=HORIZONS, alphas=(1.0, 0.7, 0.5, 0.3, 0.1)) -> dict[str, Any]:  # fmt: skip
    """Leave-one-run-out evaluation. `R_by_heldout[name]` is the state ratio measured
    without that run."""
    names = list(bins)
    raw = {k: features_raw(v) for k, v in bins.items()}
    stru = {k: features_structured(v) for k, v in bins.items()}
    out: dict[str, Any] = {"runs": names, "horizons": list(horizons), "per_run": {}, "pooled": {}}
    rows = []
    for h in horizons:
        ys = {k: target(v, h) for k, v in bins.items()}
        regs = {k: regimes(v, h) for k, v in bins.items()}
        for test in names:
            train = [k for k in names if k != test]
            R = R_by_heldout[test]
            df, y = bins[test], ys[test]
            # smoothing chosen on the training runs
            a_ema = min(alphas, key=lambda a: np.mean([_mae(_ema(bins[k]["s"].to_numpy(), a), ys[k]) for k in train]))
            a_st = min(alphas, key=lambda a: np.mean([_mae(state_nowcast(bins[k], R, a), ys[k]) for k in train]))
            b_sh = min((0.5, 0.2, 0.1, 0.05, 0.02), key=lambda b: np.mean(
                [_mae(state_share(bins[k], R, a_st, b), ys[k]) for k in train]))  # fmt: skip
            preds = {
                "persistence": _ffill(df["s"].to_numpy()),
                "ema": _ema(df["s"].to_numpy(), a_ema),
                "state_nowcast": state_nowcast(df, R, a_st),
                "state_share": state_share(df, R, a_st, b_sh),
            }
            # raw telemetry model, trained across runs
            Xtr = np.vstack([raw[k].to_numpy() for k in train])
            ytr = np.concatenate([ys[k] for k in train])
            ok = np.isfinite(Xtr).all(1) & np.isfinite(ytr)
            if ok.sum() > 50:
                w, mu, sd = _ridge(Xtr[ok], ytr[ok], 1e-2)
                Xte = raw[test].to_numpy()
                p = np.full(len(df), np.nan)
                okt = np.isfinite(Xte).all(1)
                p[okt] = _apply(w, mu, sd, Xte[okt])
                preds["telemetry_raw"] = p
            # structured: log-correction of the state nowcast
            base_tr = {k: state_nowcast(bins[k], R, a_st) for k in train}
            Xs = np.vstack([stru[k].to_numpy() for k in train])
            ys_ = np.concatenate([np.log(ys[k]) - np.log(base_tr[k]) for k in train])
            ok = np.isfinite(Xs).all(1) & np.isfinite(ys_)
            if ok.sum() > 50:
                w, mu, sd = _ridge(Xs[ok], ys_[ok], 10.0)
                Xte = stru[test].to_numpy()
                corr = np.full(len(df), np.nan)
                okt = np.isfinite(Xte).all(1)
                corr[okt] = _apply(w, mu, sd, Xte[okt])
                preds["telemetry_structured"] = preds["state_nowcast"] * np.exp(corr)
                out.setdefault("structured_coefficients", {}).setdefault(f"h{h}", {})[test] = {
                    c: round(float(v / s_), 5) for c, v, s_ in zip(stru[test].columns, w[1:], sd, strict=True)}
            if df["has_disturbance"].iloc[0]:
                preds["schedule_aware"] = preds["state_nowcast"] * schedule_factor(df, R, h)
            preds["state_oracle (not causal)"] = state_oracle(df, R, a_st, h)
            # every predictor is scored on the same bins
            common = np.isfinite(y)
            for p in preds.values():
                common &= np.isfinite(p)
            for name, p in preds.items():
                ok = common
                for reg in REGIMES:
                    m = ok & (regs[test] == reg)
                    if m.any():
                        rows.append({"h": h, "run": test, "predictor": name, "regime": reg, "n": int(m.sum()),
                                     "abs_err_sum": float(np.abs(p[m] - y[m]).sum())})  # fmt: skip
                # drop detection: a >= 10 % slowdown ahead, relative to the current bin
                now = preds["persistence"]
                okd = ok & np.isfinite(now)
                real = (y / now >= 1.10) & okd
                said = (p / now >= 1.05) & okd
                rows.append({"h": h, "run": test, "predictor": name, "regime": "_drops",
                             "n": int(real.sum()), "hit": int((real & said).sum()), "said": int(said.sum()),
                             "said_and_real": int((said & (y / now >= 1.05)).sum())})  # fmt: skip
            out.setdefault("chosen_alpha", {}).setdefault(f"h{h}", {})[test] = {
                "ema": a_ema, "state_nowcast": a_st, "state_share_beta": b_sh}
    r = pd.DataFrame(rows)
    errs = r[r["regime"] != "_drops"]
    for (h, run), g in errs.groupby(["h", "run"]):
        out["per_run"].setdefault(run, {})[f"h{h}"] = _summarise(g)
    everywhere = [p for p, g in errs.groupby("predictor") if g["run"].nunique() == len(names)]
    for h, g in errs.groupby("h"):
        out["pooled"][f"h{h}"] = _summarise(g[g["predictor"].isin(everywhere)])
    out["pooled_predictors"] = everywhere
    drops = r[(r["regime"] == "_drops") & r["predictor"].isin(everywhere)].groupby(["h", "predictor"])[["n", "hit", "said", "said_and_real"]].sum()
    for (h, pred), d in drops.iterrows():
        out["pooled"][f"h{h}"].setdefault("slowdown_detection", {})[pred] = {
            "slowdowns_ge_10pct": int(d["n"]),
            "recall": round(d["hit"] / d["n"], 3) if d["n"] else None,
            "precision_ge_5pct": round(d["said_and_real"] / d["said"], 3) if d["said"] else None,
        }
    return out


def _summarise(g: pd.DataFrame) -> dict[str, Any]:
    res: dict[str, Any] = {}
    tot = g.groupby("predictor")[["n", "abs_err_sum"]].sum()
    n_reg = g[g["predictor"] == "persistence"].groupby("regime")["n"].sum()
    res["share_of_time"] = {k: round(float(v / n_reg.sum()), 3) for k, v in n_reg.items()}
    res["mae_pct"] = {p: round(100 * float(r["abs_err_sum"] / r["n"]), 3) for p, r in tot.iterrows()}
    by = g.groupby(["predictor", "regime"])[["n", "abs_err_sum"]].sum()
    res["mae_pct_by_regime"] = {}
    res["share_of_error"] = {}
    for (p, reg), r in by.iterrows():
        res["mae_pct_by_regime"].setdefault(p, {})[reg] = round(100 * float(r["abs_err_sum"] / r["n"]), 3)
        tot_p = tot.loc[p, "abs_err_sum"]
        res["share_of_error"].setdefault(p, {})[reg] = round(float(r["abs_err_sum"] / tot_p), 3) if tot_p else None
    base = res["mae_pct"].get("persistence")
    if base:
        res["skill_vs_persistence_pct"] = {p: round(100 * (1 - v / base), 1) for p, v in res["mae_pct"].items()}
    return res


# ---------- telemetry lead before memory-state switches (protocol Q2 / F3) ----------


def switch_precursors(run: Path, drop_w: float = 5.0, window_s: float = 1.0,
                      lead_max_s: float = 10.0) -> dict[str, Any]:  # fmt: skip
    """Does a limit drop precede switches to the slow state (and a rise the switch back)?

    Event = the enforced limit falls (rises) by >= `drop_w` within `window_s`. Reported:
    for switches during serving, the time since the last such event (recall at 1 and
    2 s); for all events during serving, how often a switch follows within 2 s
    (precision), against the base rate of switches per second."""
    tel = load_telemetry(run)
    steps = load_steps(run)
    if tel.empty or steps.empty:
        return {"note": "no data"}
    lo_t, hi_t = steps["t_wall"].min(), steps["t_wall"].max()
    sw = memory_switches(tel)
    # serving only: steps within 2 s on both sides
    st = np.sort(steps["t_wall"].to_numpy())

    def serving(t: float) -> bool:
        a, b = np.searchsorted(st, t - 2.0), np.searchsorted(st, t + 2.0)
        return (b - a) > 20

    sw = sw[[serving(t) for t in sw["t_wall"]]]
    t = tel[["t_wall", "power_limit_w"]].dropna().sort_values("t_wall")
    tv, lv = t["t_wall"].to_numpy(), t["power_limit_w"].to_numpy()
    k = max(1, int(round(window_s / np.median(np.diff(tv)))))
    d = np.full(len(lv), np.nan)
    d[k:] = lv[k:] - lv[:-k]
    res: dict[str, Any] = {"switches_to_slow": int(sw["to_slow"].sum()),
                           "switches_to_fast": int((1 - sw["to_slow"]).sum())}  # fmt: skip
    serve_s = hi_t - lo_t
    for name, to_slow, ev_mask in (("to_slow_after_limit_drop", 1, d <= -drop_w), ("to_fast_after_limit_rise", 0, d >= drop_w)):
        ev_t = tv[ev_mask & (tv >= lo_t) & (tv <= hi_t)]
        # collapse consecutive samples of one event
        ev_t = ev_t[np.concatenate([[True], np.diff(ev_t) > 1.0])] if len(ev_t) else ev_t
        targets = sw.loc[sw["to_slow"] == to_slow, "t_wall"].to_numpy()
        leads = []
        for ts in targets:
            prior = ev_t[(ev_t <= ts) & (ev_t >= ts - lead_max_s)]
            leads.append(float(ts - prior.max()) if len(prior) else None)
        got = [x for x in leads if x is not None]
        followed = [bool(((targets > e) & (targets <= e + 2.0)).any()) for e in ev_t]
        res[name] = {
            "switches": len(targets),
            "with_event_within_1s": int(sum(x <= 1.0 for x in got)),
            "with_event_within_2s": int(sum(x <= 2.0 for x in got)),
            "lead_s_median": float(np.median(got)) if got else None,
            "events": len(ev_t),
            "events_followed_within_2s": int(sum(followed)),
            "precision": round(sum(followed) / len(ev_t), 3) if len(ev_t) else None,
            "base_rate_per_2s": round(2.0 * len(targets) / serve_s, 4) if serve_s > 0 else None,
        }
    return res


# ---------- report ----------


def render(res: dict[str, Any]) -> str:
    L = ["# Capacity prediction across runs", "",
         f"Runs (each held out in turn): {', '.join(res['runs'])}", "",
         f"Slow/fast state ratio used by the state-aware predictors (pooled): {res.get('state_ratio_all')}", ""]  # fmt: skip
    for h, p in res["pooled"].items():
        L += [f"## Horizon {h[1:]} s (pooled over held-out runs)", "",
              "| predictor | MAE % | skill vs persistence % | " + " | ".join(REGIMES) + " |",
              "| --- | --- | --- | " + " | ".join("---" for _ in REGIMES) + " |"]  # fmt: skip
        for pred, m in p["mae_pct"].items():
            by = p["mae_pct_by_regime"].get(pred, {})
            L.append(f"| {pred} | {m} | {p['skill_vs_persistence_pct'].get(pred)} | "
                     + " | ".join(str(by.get(r, "-")) for r in REGIMES) + " |")  # fmt: skip
        L += ["", f"Share of time by regime: {p['share_of_time']}", "",
              f"Share of persistence error by regime: {p['share_of_error'].get('persistence')}", ""]  # fmt: skip
        if "slowdown_detection" in p:
            L += [f"Slowdowns of >= 10 % ahead: {json.dumps(p['slowdown_detection'])}", ""]
    for run, v in res["per_run"].items():
        extra = [p for p in v[next(iter(v))]["mae_pct"] if p not in res.get("pooled_predictors", [])]
        if extra:
            L += [f"## {run}: all predictors on this run's bins", "",
                  "| horizon | " + " | ".join(v[next(iter(v))]["mae_pct"]) + " |",
                  "| --- | " + " | ".join("---" for _ in v[next(iter(v))]["mae_pct"]) + " |"]  # fmt: skip
            for h, m in v.items():
                L.append(f"| {h[1:]} s | " + " | ".join(str(x) for x in m["mae_pct"].values()) + " |")
            L.append("")
    L += ["## How long each memory state lasts (pure-state seconds during serving)", "", "```",
          json.dumps(res.get("dwell_times"), indent=1), "```", ""]  # fmt: skip
    L += ["## Telemetry lead before memory-state switches", "", "```", json.dumps(res.get("precursors"), indent=1), "```"]
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--reference", type=Path, required=True, help="calibration run or calibration.json")
    ap.add_argument("--out", type=Path, required=True, help="directory for results.json and report.md")
    a = ap.parse_args(argv)
    ref = load_reference(a.reference)
    bins = {r.name: run_bins(r, ref) for r in a.runs}
    R_held = {r.name: state_ratio([x for x in a.runs if x != r]) for r in a.runs}
    res = evaluate(bins, R_held)
    res["state_ratio_all"] = round(state_ratio(a.runs), 4)
    res["state_ratio_held_out"] = {k: round(v, 4) for k, v in R_held.items()}
    res["precursors"] = {r.name: switch_precursors(r) for r in a.runs}
    res["dwell_times"] = {k: dwell_times(v) for k, v in bins.items()}
    res["reference"] = str(a.reference)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "results.json").write_text(json.dumps(res, indent=2, default=float))
    (a.out / "report.md").write_text(render(res))
    print(render(res))


if __name__ == "__main__":
    main()
