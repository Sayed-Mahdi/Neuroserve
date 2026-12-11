"""Causal analysis of randomized prefill bursts (capdrift-bursts; LOG L027).

Each event fired at t0 with a randomly drawn arm (sham, bursts of different sizes,
paced bursts). Per event:

  state0     memory state at t0: fast (11001 MHz) or slow (9001 MHz) if the clock
             was constant over the `pre_s` before t0, else unstable (not analysed);
  delay      time from t0 to the first switch out of state0 that lasts at least
             `stable_s` (NaN if none within `max_s` or before the next event);
  switch W   switched within W s, for W in (2, 5, 10). Events are at least 8 s
             apart, so W <= 5 s never overlaps the next event; W = 10 s is
             censored at the next event (counted as no switch);
  dose       prefill tokens sent; burst span (first send to last response);
  slowdown   median decode-only step time in the 10 s after the burst ended over
             the median in the 5 s before t0: what the event cost the background;
  covariates temperature, enforced power limit, SM clock and power at t0.

Comparisons, separately for events that started fast (outcome: switch to slow) and
slow (outcome: switch to fast):
  - each arm against sham: risk, risk difference, Fisher exact p (two-sided);
  - cumulative incidence of the switch over time, per arm;
  - logistic regression of the 5 s outcome on log(1 + tokens) and temperature
    (z-scored), with a small ridge so that separation does not diverge;
  - paced against burst arms of the same tokens (prevention).

Randomization makes arm comparisons causal: arms are balanced in time and the
injector does not see the GPU state. What it cannot rule out is an effect of the
HTTP request itself, which is why sham sends nothing and the burst size is varied.
The pre-registered criteria (docs/DECISION_CRITERIA.md) are evaluated at the end."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from capdrift.analysis.e0 import load_steps, load_telemetry, read_jsonl
from capdrift.sim.replay import RECORD_LAG_S

FAST_MHZ, SLOW_MHZ = 11001, 9001
SLOW_MAX_MHZ, IDLE_MAX_MHZ = 10000, 1000
WINDOWS = (2.0, 5.0, 10.0)
PRIMARY_W = 5.0


# ---------- statistics ----------


def fisher_two_sided(a: int, b: int, c: int, d: int) -> float:
    """Fisher's exact test for [[a, b], [c, d]] (rows: groups; columns: yes, no)."""
    n1, n2, k = a + b, c + d, a + c
    tot = math.comb(n1 + n2, k)
    if tot == 0:
        return 1.0

    def p(x: int) -> float:
        return math.comb(n1, x) * math.comb(n2, k - x) / tot

    p0 = p(a)
    return min(1.0, sum(p(x) for x in range(max(0, k - n2), min(k, n1) + 1) if p(x) <= p0 * (1 + 1e-7)))


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return math.nan, math.nan
    ph = k / n
    den = 1 + z * z / n
    mid = (ph + z * z / (2 * n)) / den
    half = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return mid - half, mid + half


def logistic(X: np.ndarray, y: np.ndarray, ridge: float = 0.1, iters: int = 100) -> tuple[np.ndarray, np.ndarray]:
    """Coefficients and standard errors; column 0 is the intercept (not penalised)."""
    b = np.zeros(X.shape[1])
    pen = np.full(X.shape[1], ridge)
    pen[0] = 0.0
    H = np.eye(X.shape[1])
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-(X @ b)))
        W = p * (1 - p)
        H = X.T @ (X * W[:, None]) + np.diag(pen)
        g = X.T @ (y - p) - pen * b
        step = np.linalg.solve(H, g)
        b += step
        if np.max(np.abs(step)) < 1e-9:
            break
    return b, np.sqrt(np.diag(np.linalg.inv(H)))


# ---------- per-event table ----------


def clock_runs(tel: pd.DataFrame) -> pd.DataFrame:
    """Stretches of constant memory clock: value, start (first sample), end (last sample)."""
    t = tel[["t_wall", "mem_clock_mhz"]].dropna().sort_values("t_wall")
    v = t["mem_clock_mhz"].to_numpy()
    ts = t["t_wall"].to_numpy()
    if len(v) == 0:
        return pd.DataFrame(columns=["value", "start", "end"])
    cut = np.flatnonzero(np.diff(v) != 0) + 1
    starts = np.concatenate([[0], cut])
    ends = np.concatenate([cut - 1, [len(v) - 1]])
    return pd.DataFrame({"value": v[starts], "start": ts[starts], "end": ts[ends]})


def _state(mhz: float) -> str:
    if mhz <= IDLE_MAX_MHZ:
        return "idle"
    return "slow" if mhz < SLOW_MAX_MHZ else "fast"


def _runs_with_state(tel: pd.DataFrame) -> pd.DataFrame:
    runs = clock_runs(tel)
    runs["state"] = runs["value"].map(_state)
    runs["dur"] = runs["end"] - runs["start"]
    return runs


def state_at(tel: pd.DataFrame, t0: float, pre_s: float) -> str:
    """fast / slow if the memory clock was constant over [t0 - pre_s, t0], else unstable."""
    pre = tel[(tel["t_wall"] >= t0 - pre_s) & (tel["t_wall"] <= t0)]["mem_clock_mhz"].dropna()
    vals = set(pre.round().astype(int))
    return _state(vals.pop()) if len(vals) == 1 else "unstable"


def first_switch(runs: pd.DataFrame, t0: float, state0: str, stable_s: float, max_s: float) -> float:
    """Delay from t0 to the first stretch of the other state lasting >= stable_s."""
    if state0 not in ("fast", "slow"):
        return math.nan
    other = "slow" if state0 == "fast" else "fast"
    cand = runs[(runs["start"] > t0) & (runs["state"] == other) & (runs["dur"] >= stable_s - 0.06)]
    if len(cand):
        d = float(cand["start"].iloc[0]) - t0
        if d <= max_s:
            return d
    return math.nan


def event_table(run: Path, pre_s: float = 1.0, stable_s: float = 1.0, max_s: float = 20.0) -> pd.DataFrame:
    recs = read_jsonl(run / "bursts.jsonl")
    evs = pd.DataFrame([r for r in recs if r.get("type") == "event"])
    if evs.empty:
        raise SystemExit(f"no burst events in {run}")
    reqs = pd.DataFrame([r for r in recs if r.get("type") == "request"])
    tel = load_telemetry(run)
    runs = _runs_with_state(tel)
    tt = tel["t_wall"].to_numpy()
    steps = load_steps(run)
    st_t = steps["t_wall"].to_numpy() - RECORD_LAG_S if len(steps) else np.array([])
    dec = (steps["prefill_tokens"].to_numpy() == 0) if len(steps) else np.array([], bool)
    st_el = steps["elapsed_ms"].to_numpy() if len(steps) else np.array([])
    rows = []
    t_ev = evs["t_wall"].to_numpy()
    for i, e in enumerate(evs.itertuples()):
        t0 = float(e.t_wall)
        nxt = float(t_ev[i + 1]) if i + 1 < len(t_ev) else math.inf
        state0 = state_at(tel, t0, pre_s)
        delay = first_switch(runs, t0, state0, stable_s, max_s)
        r = reqs[reqs["event"] == e.event] if len(reqs) else reqs
        sent = int(r["tokens_sent"].sum()) if len(r) else 0
        t_end = float(r["t_done"].max()) if len(r) else t0
        ok = bool((r["status"] == 200).all()) if len(r) else True
        j = int(np.clip(np.searchsorted(tt, t0), 0, len(tt) - 1))
        row = {"run": run.name, "event": int(e.event), "arm": e.arm, "t0": t0, "t_rel": t0 - float(t_ev[0]),
               "tokens": int(e.n * e.tokens), "tokens_sent": sent, "requests_ok": ok,
               "span_s": t_end - t0, "state0": state0, "delay_s": delay, "next_s": nxt - t0}  # fmt: skip
        for w in WINDOWS:
            row[f"switch_{w:g}s"] = bool(np.isfinite(delay) and delay <= w and delay < nxt - t0)
        for c in ("temp_c", "power_limit_w", "sm_clock_mhz", "power_w"):
            row[c] = float(tel[c].iloc[j]) if c in tel and len(tel) else math.nan
        if len(st_t):
            before = st_el[dec & (st_t >= t0 - 5.0) & (st_t < t0)]
            after = st_el[dec & (st_t >= t_end) & (st_t < t_end + 10.0)]
            row["decode_ratio"] = (float(np.median(after) / np.median(before))
                                   if len(before) >= 5 and len(after) >= 5 else math.nan)  # fmt: skip
        rows.append(row)
    return pd.DataFrame(rows)


# ---------- natural experiment: open-loop arrivals ----------


def arrival_table(run: Path, pre_s: float = 1.0, stable_s: float = 1.0, windows=(1.0, 2.0, 5.0)) -> pd.DataFrame:
    """One row per request of the run's open-loop phases: in Poisson traffic the arrival
    times and prompt lengths are drawn independently of the GPU state, so each arrival
    is a randomly timed prefill of random size (intent to treat: prefix-cache hits
    reduce the work actually done). Outcome: a switch out of the state at arrival
    within W s. Placebo: the same outcome over the W s *before* the arrival, for the
    state W + pre_s before it; a prompt that has not arrived yet cannot cause it."""
    from capdrift.sim.replay import load_phases

    tel = load_telemetry(run)
    runs = _runs_with_state(tel)
    tt = tel["t_wall"].to_numpy()
    rows = []
    for ph in load_phases(run):
        if ph.mode != "open" or ph.req.empty:
            continue
        rec = ph.req[ph.req["prompt"].notna()].sort_values("t_send")
        sends = rec["t_send"].to_numpy()
        for r in rec.itertuples():
            t0 = float(r.t_ack) if r.t_ack == r.t_ack else float(r.t_send)
            st = state_at(tel, t0, pre_s)
            d = first_switch(runs, t0, st, stable_s, max(windows))
            row = {"run": run.name, "phase": ph.name, "rate": ph.rate, "t0": t0, "prompt": int(r.prompt),
                   "state0": st, "delay_s": d,
                   "others_prev_2s": int(((sends >= t0 - 2.0) & (sends < float(r.t_send))).sum()),
                   "others_next_2s": int(((sends > float(r.t_send)) & (sends <= t0 + 2.0)).sum())}  # fmt: skip
            for w in windows:
                row[f"switch_{w:g}s"] = bool(np.isfinite(d) and d <= w)
                tp = t0 - w
                stp = state_at(tel, tp, pre_s)
                dp = first_switch(runs, tp, stp, stable_s, w)
                row[f"placebo_state_{w:g}s"] = stp
                row[f"placebo_switch_{w:g}s"] = bool(np.isfinite(dp) and dp <= w)
            j = int(np.clip(np.searchsorted(tt, t0), 0, len(tt) - 1))
            row["temp_c"] = float(tel["temp_c"].iloc[j]) if "temp_c" in tel else math.nan
            rows.append(row)
    return pd.DataFrame(rows)


def arrival_effect(ar: pd.DataFrame, state0: str = "fast", w: float = 2.0, placebo: bool = False,
                   max_rate: float | None = None) -> dict[str, Any]:  # fmt: skip
    """Switch risk by prompt-length quartile, and a logistic slope per 1000 prompt tokens
    with phase (rate) fixed effects and temperature."""
    scol = f"placebo_state_{w:g}s" if placebo else "state0"
    ycol = f"placebo_switch_{w:g}s" if placebo else f"switch_{w:g}s"
    d = ar[(ar[scol] == state0) & ar["temp_c"].notna()]
    if max_rate is not None:
        d = d[d["rate"] <= max_rate]
    if len(d) < 30 or d[ycol].nunique() < 2:
        return {"n": len(d), "events": int(d[ycol].sum()) if len(d) else 0}
    q = pd.qcut(d["prompt"], 4, labels=False, duplicates="drop")
    by_q = d.groupby(q).agg(prompt_median=("prompt", "median"), n=(ycol, "size"), risk=(ycol, "mean"))
    rates = sorted(d["rate"].unique())
    X = [np.ones(len(d)), d["prompt"].to_numpy(float) / 1000.0]
    X += [(d["rate"] == r).to_numpy(float) for r in rates[1:]]
    tz = d["temp_c"].to_numpy(float)
    X.append((tz - tz.mean()) / (tz.std() or 1.0))
    b, se = logistic(np.column_stack(X), d[ycol].to_numpy(float), ridge=0.1)
    lo_q, hi_q = by_q.iloc[0], by_q.iloc[-1]
    k_lo, n_lo = int(round(lo_q.risk * lo_q.n)), int(lo_q.n)
    k_hi, n_hi = int(round(hi_q.risk * hi_q.n)), int(hi_q.n)
    return {"n": len(d), "events": int(d[ycol].sum()), "base_risk": float(d[ycol].mean()),
            "or_per_1000_tokens": float(math.exp(b[1])), "or_lo": float(math.exp(b[1] - 1.96 * se[1])),
            "or_hi": float(math.exp(b[1] + 1.96 * se[1])), "p": math.erfc(abs(b[1] / se[1]) / math.sqrt(2)),
            "quartiles": by_q.reset_index(drop=True).round(4).to_dict("records"),
            "top_vs_bottom_quartile_p": fisher_two_sided(k_hi, n_hi - k_hi, k_lo, n_lo - k_lo)}  # fmt: skip


def arrival_contrast(run: Path, quiet_s: float = 2.0, n_random: int = 1500, seed: int = 0,
                     pre_s: float = 1.0, stable_s: float = 1.0, max_s: float = 5.0) -> pd.DataFrame:  # fmt: skip
    """Arrivals against random moments, in open-loop phases. Both kinds of moment are
    taken only if no request arrived in the `quiet_s` before, so the two differ in one
    thing: whether a request (its prefill) arrives now. Under Poisson arrivals both are
    independent of the GPU state."""
    from capdrift.sim.replay import load_phases

    tel = load_telemetry(run)
    runs = _runs_with_state(tel)
    rng = np.random.default_rng(seed)
    rows = []
    for ph in load_phases(run):
        if ph.mode != "open" or ph.req.empty or ph.t_load_start is None:
            continue
        sends = np.sort(ph.req["t_send"].to_numpy())
        moments = [("random", t) for t in rng.uniform(ph.t_load_start + 10, ph.t_load_end - 6, n_random)]
        moments += [("arrival", t) for t in sends]
        for kind, t in moments:
            prev = sends[(sends >= t - quiet_s) & (sends < t)]
            if len(prev):
                continue
            st = state_at(tel, t, pre_s)
            rows.append({"run": run.name, "phase": ph.name, "rate": ph.rate, "kind": kind, "t0": float(t),
                         "state0": st, "delay_s": first_switch(runs, t, st, stable_s, max_s)})  # fmt: skip
    return pd.DataFrame(rows)


def contrast_table(ct: pd.DataFrame, windows=(1.0, 2.0, 5.0), max_rate: float | None = None) -> pd.DataFrame:
    d = ct if max_rate is None else ct[ct["rate"] <= max_rate]
    rows = []
    for st in ("fast", "slow"):
        g = d[d["state0"] == st]
        a, r = g[g["kind"] == "arrival"], g[g["kind"] == "random"]
        for w in windows:
            ka, kr = int((a["delay_s"] <= w).sum()), int((r["delay_s"] <= w).sum())
            na, nr = len(a), len(r)
            rows.append({"state0": st, "window_s": w, "rates": "all" if max_rate is None else f"<= {max_rate:g}",
                         "arrival": f"{ka}/{na}", "risk_arrival": ka / na if na else math.nan,
                         "random": f"{kr}/{nr}", "risk_random": kr / nr if nr else math.nan,
                         "risk_ratio": (ka / na) / (kr / nr) if na and nr and kr else math.nan,
                         "fisher_p": fisher_two_sided(ka, na - ka, kr, nr - kr)})  # fmt: skip
    return pd.DataFrame(rows)


def render_arrivals(ar: pd.DataFrame, ct: pd.DataFrame, meta: dict[str, Any]) -> str:
    out = ["# Natural experiment: open-loop arrivals and the memory-clock state", "", f"Settings: {json.dumps(meta)}", ""]
    out.append("## 1. A request arrives, or nothing does")
    out.append("")
    out.append("Moments with no arrival in the 2 s before; risk of leaving the state held at t0 within W s.")
    out.append("")
    out.append(_md(pd.concat([contrast_table(ct), contrast_table(ct, max_rate=1.3)], ignore_index=True)))
    out.append("## 2. Prompt length of the arriving request (dose)")
    out.append("")
    out.append("Logistic slope per 1000 prompt tokens with rate fixed effects and temperature; placebo: the "
               "same outcome over the W s before the arrival.")  # fmt: skip
    out.append("")
    rows = []
    for st in ("fast", "slow"):
        for mr in (None, 1.3):
            for w in (1.0, 2.0, 5.0):
                for pl in (False, True):
                    e = arrival_effect(ar, st, w, pl, mr)
                    q = e.pop("quartiles", [])
                    rows.append({"state0": st, "rates": "all" if mr is None else f"<= {mr:g}", "window_s": w,
                                 "placebo": pl, "n": e.get("n"), "base_risk": e.get("base_risk", math.nan),
                                 "risk_by_prompt_quartile": " / ".join(f"{x['risk']:.2f}" for x in q),
                                 "or_per_1000": e.get("or_per_1000_tokens", math.nan),
                                 "or_ci": f"{e.get('or_lo', math.nan):.2f}-{e.get('or_hi', math.nan):.2f}",
                                 "p": e.get("p", math.nan)})  # fmt: skip
    out.append(_md(pd.DataFrame(rows)))
    return "\n".join(out) + "\n"


# ---------- comparisons ----------


def arm_table(ev: pd.DataFrame, state0: str, w: float, control: str = "sham") -> pd.DataFrame:
    d = ev[ev["state0"] == state0]
    if d.empty:
        return pd.DataFrame()
    col = f"switch_{w:g}s"
    out = []
    c = d[d["arm"] == control]
    kc, nc = int(c[col].sum()), len(c)
    for arm, g in d.groupby("arm", sort=False):
        k, n = int(g[col].sum()), len(g)
        lo, hi = wilson(k, n)
        row = {"state0": state0, "window_s": w, "arm": arm, "tokens": int(g["tokens"].iloc[0]), "n": n,
               "switched": k, "risk": k / n if n else math.nan, "ci_lo": lo, "ci_hi": hi,
               "median_delay_s": float(g["delay_s"][g[col]].median()) if k else math.nan,
               "decode_ratio": float(g["decode_ratio"].median()) if "decode_ratio" in g else math.nan}  # fmt: skip
        if arm != control and nc:
            row["risk_diff"] = row["risk"] - kc / nc
            row["fisher_p"] = fisher_two_sided(k, n - k, kc, nc - kc)
        out.append(row)
    return pd.DataFrame(out).sort_values("tokens", kind="stable")


def incidence(ev: pd.DataFrame, state0: str, ts=(0.5, 1, 2, 3, 5, 8)) -> pd.DataFrame:
    d = ev[ev["state0"] == state0]
    rows = []
    for arm, g in d.groupby("arm", sort=False):
        rows.append({"arm": arm, "n": len(g),
                     **{f"<= {t:g} s": float(((g["delay_s"] <= t) & (g["delay_s"] < g["next_s"])).mean()) for t in ts}})  # fmt: skip
    return pd.DataFrame(rows)


def dose_response(ev: pd.DataFrame, state0: str, w: float = PRIMARY_W) -> dict[str, float]:
    d = ev[(ev["state0"] == state0) & ev["temp_c"].notna()]
    if len(d) < 10 or d[f"switch_{w:g}s"].nunique() < 2:
        return {}
    x = np.log1p(d["tokens"].to_numpy(float))
    temp = d["temp_c"].to_numpy(float)
    tz = (temp - temp.mean()) / (temp.std() or 1.0)
    X = np.column_stack([np.ones(len(d)), x, tz])
    b, se = logistic(X, d[f"switch_{w:g}s"].to_numpy(float))
    z = b / se
    p = [math.erfc(abs(v) / math.sqrt(2)) for v in z]
    return {"n": len(d), "b_log_tokens": float(b[1]), "se_log_tokens": float(se[1]), "p_log_tokens": p[1],
            "or_per_doubling": float(math.exp(b[1] * math.log(2))), "b_temp_z": float(b[2]), "p_temp": p[2]}  # fmt: skip


def prevention(ev: pd.DataFrame, w: float = PRIMARY_W) -> pd.DataFrame:
    """Paced arms against burst arms of the same total tokens (events that started fast)."""
    d = ev[ev["state0"] == "fast"]
    col = f"switch_{w:g}s"
    info = d.groupby("arm").agg(tokens=("tokens", "first"), n=(col, "size"), k=(col, "sum"),
                                span=("span_s", "median"), ratio=("decode_ratio", "median"))  # fmt: skip
    rows = []
    for a, ra in info.iterrows():
        if not a.startswith("paced"):
            continue
        for b, rb in info.iterrows():
            if b.startswith("paced") or rb.tokens != ra.tokens or rb.tokens == 0:
                continue
            ka, na, kb, nb = int(ra.k), int(ra.n), int(rb.k), int(rb.n)
            rows.append({"paced": a, "burst": b, "tokens": int(ra.tokens), "risk_paced": ka / na if na else math.nan,
                         "risk_burst": kb / nb if nb else math.nan,
                         "risk_ratio": (ka / na) / (kb / nb) if na and nb and kb else math.nan,
                         "fisher_p": fisher_two_sided(ka, na - ka, kb, nb - kb),
                         "span_paced_s": float(ra.span), "span_burst_s": float(rb.span),
                         "decode_ratio_paced": float(ra.ratio), "decode_ratio_burst": float(rb.ratio)})  # fmt: skip
    return pd.DataFrame(rows)


def criteria(ev: pd.DataFrame, per_run: dict[str, pd.DataFrame]) -> list[dict[str, Any]]:
    """Pre-registered criteria (docs/DECISION_CRITERIA.md, section C)."""
    out = []
    t = arm_table(ev, "fast", PRIMARY_W)
    big = t[(t["arm"] != "sham") & ~t["arm"].str.startswith("paced")].sort_values("tokens")
    sham = t[t["arm"] == "sham"]
    if big.empty or sham.empty:
        return [{"id": "-", "criterion": "needs a sham and at least one burst arm", "pass": None}]
    top = big.iloc[-1]
    out.append({"id": "C1", "criterion": f"{top.arm} vs sham, fast at t0, switch within {PRIMARY_W:g} s: "
                "risk difference >= 0.15 and Fisher p < 0.01",
                "value": f"RD {top.risk_diff:+.2f}, p {top.fisher_p:.2g} (n {top.n} vs {int(sham.n.iloc[0])})",
                "pass": bool(top.risk_diff >= 0.15 and top.fisher_p < 0.01)})  # fmt: skip
    tiny = big[big["tokens"] <= 64]
    if len(tiny) and len(big) > len(tiny):
        ti = tiny.iloc[0]
        d = ev[(ev["state0"] == "fast") & ev["arm"].isin([ti.arm, top.arm])]
        col = f"switch_{PRIMARY_W:g}s"
        kt, nt = int(d[d["arm"] == ti.arm][col].sum()), int((d["arm"] == ti.arm).sum())
        kb, nb = int(d[d["arm"] == top.arm][col].sum()), int((d["arm"] == top.arm).sum())
        p_tb = fisher_two_sided(kb, nb - kb, kt, nt - kt)
        out.append({"id": "C1b", "criterion": f"prefill, not request handling: {top.arm} vs {ti.arm} risk "
                    "difference >= 0.15, p < 0.01",
                    "value": f"{kb}/{nb} vs {kt}/{nt}, p {p_tb:.2g}",
                    "pass": bool(nb and nt and kb / nb - kt / nt >= 0.15 and p_tb < 0.01)})  # fmt: skip
        big = big[big["tokens"] > 64]
    risks = [float(sham.risk.iloc[0]), *big["risk"].tolist()]
    dr = dose_response(ev, "fast")
    mono = all(b >= a for a, b in zip(risks[:-1], risks[1:], strict=True))
    out.append({"id": "C2", "criterion": "dose-response: risk non-decreasing from sham through burst sizes, "
                "and logistic slope on log(1 + tokens) > 0 with p < 0.05",
                "value": f"risks {', '.join(f'{r:.2f}' for r in risks)}; slope p {dr.get('p_log_tokens', math.nan):.2g}",
                "pass": bool(mono and dr and dr["b_log_tokens"] > 0 and dr["p_log_tokens"] < 0.05)})  # fmt: skip
    g = ev[(ev["state0"] == "fast") & (ev["arm"] == top.arm) & ev[f"switch_{PRIMARY_W:g}s"]]
    lag = float((g["delay_s"] - g["span_s"]).median()) if len(g) else math.nan
    out.append({"id": "C3", "criterion": "temporal precedence: median switch delay minus burst span <= 1 s",
                "value": f"{lag:+.2f} s", "pass": bool(np.isfinite(lag) and lag <= 1.0)})  # fmt: skip
    rs = ev[ev["arm"] == top.arm]["decode_ratio"].median() - ev[ev["arm"] == "sham"]["decode_ratio"].median()
    out.append({"id": "C4", "criterion": "consequence: background decode step time after the burst exceeds "
                "sham's by >= 5 %", "value": f"{rs:+.3f}", "pass": bool(rs >= 0.05)})  # fmt: skip
    if len(per_run) > 1:
        dirs = []
        for e in per_run.values():
            tt = arm_table(e, "fast", PRIMARY_W)
            r = tt[tt["arm"] == top.arm]
            dirs.append(float(r["risk_diff"].iloc[0]) if len(r) and "risk_diff" in r else math.nan)
        out.append({"id": "C5", "criterion": "reproducible: positive risk difference in every run",
                    "value": ", ".join(f"{x:+.2f}" for x in dirs), "pass": bool(all(x > 0 for x in dirs))})  # fmt: skip
    pv = prevention(ev)
    if len(pv):
        best = pv.sort_values("risk_ratio").iloc[0]
        out.append({"id": "P1", "criterion": "prevention: paced risk <= 0.5 x burst risk of the same tokens, "
                    "Fisher p < 0.05",
                    "value": f"{best.paced} {best.risk_paced:.2f} vs {best.burst} {best.risk_burst:.2f}, p {best.fisher_p:.2g}",
                    "pass": bool(best.risk_ratio <= 0.5 and best.fisher_p < 0.05)})  # fmt: skip
    return out


# ---------- report ----------


def _md(df: pd.DataFrame, floatfmt: str = ".3g") -> str:
    if df.empty:
        return "(none)\n"
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in df.itertuples(index=False):
        cells = [format(v, floatfmt) if isinstance(v, float) and not math.isnan(v) else ("–" if isinstance(v, float) else str(v)) for v in r]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def render(ev: pd.DataFrame, crit: list[dict[str, Any]], meta: dict[str, Any]) -> str:
    out = ["# Randomized prefill bursts: causal analysis", "", f"Settings: {json.dumps(meta)}", ""]
    out.append("Events by arm and memory state at t0:")
    out.append("")
    out.append(_md(ev.groupby(["arm", "state0"]).size().unstack(fill_value=0).reset_index()))
    for state0, label in (("fast", "fast at t0: switch to the slow state"), ("slow", "slow at t0: switch to the fast state")):
        out.append(f"## Started {label}")
        out.append("")
        for w in WINDOWS:
            out.append(f"Within {w:g} s:")
            out.append("")
            out.append(_md(arm_table(ev, state0, w)))
        out.append("Cumulative incidence of the switch:")
        out.append("")
        out.append(_md(incidence(ev, state0)))
        dr = dose_response(ev, state0)
        if dr:
            out.append(f"Logistic, switch within {PRIMARY_W:g} s ~ log(1 + tokens) + temperature (z): "
                       f"slope {dr['b_log_tokens']:+.3f} ± {dr['se_log_tokens']:.3f} (p {dr['p_log_tokens']:.2g}), "
                       f"odds ratio per doubling {dr['or_per_doubling']:.2f}; temperature {dr['b_temp_z']:+.3f} "
                       f"(p {dr['p_temp']:.2g}); n {dr['n']}.")  # fmt: skip
            out.append("")
    out.append("## Prevention: paced against burst arms of the same tokens (started fast)")
    out.append("")
    out.append(_md(prevention(ev)))
    out.append("## Pre-registered criteria")
    out.append("")
    out.append(_md(pd.DataFrame(crit)))
    failed = ev[~ev["requests_ok"]]
    if len(failed):
        out.append(f"Warning: {len(failed)} events had failed requests (status != 200).")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="capdrift-causal", description=__doc__.splitlines()[0])
    ap.add_argument("runs", type=Path, nargs="+")
    ap.add_argument("--pre-s", type=float, default=1.0, help="constant clock before t0 that defines the state")
    ap.add_argument("--stable-s", type=float, default=1.0, help="shortest new-state stretch that counts")
    ap.add_argument("--out", type=Path, default=None, help="default: <first run>/analysis/causal")
    ap.add_argument("--arrivals", action="store_true",
                    help="natural experiment on open-loop runs without bursts (arrivals as random prefills)")
    a = ap.parse_args(argv)
    if a.arrivals:
        ar = pd.concat([arrival_table(r, a.pre_s, a.stable_s) for r in a.runs], ignore_index=True)
        ct = pd.concat([arrival_contrast(r, pre_s=a.pre_s, stable_s=a.stable_s) for r in a.runs], ignore_index=True)
        meta = {"runs": [r.name for r in a.runs], "pre_s": a.pre_s, "stable_s": a.stable_s, "arrivals": len(ar)}
        text = render_arrivals(ar, ct, meta)
        out = a.out or (a.runs[0] / "analysis" / "causal_arrivals")
        out.mkdir(parents=True, exist_ok=True)
        ar.to_csv(out / "arrivals.csv", index=False)
        ct.to_csv(out / "contrast.csv", index=False)
        (out / "report.md").write_text(text)
        print(text)
        return
    per_run = {r.name: event_table(r, a.pre_s, a.stable_s) for r in a.runs}
    ev = pd.concat(per_run.values(), ignore_index=True)
    crit = criteria(ev, per_run)
    meta = {"runs": [r.name for r in a.runs], "pre_s": a.pre_s, "stable_s": a.stable_s, "events": len(ev)}
    text = render(ev, crit, meta)
    out = a.out or (a.runs[0] / "analysis" / "causal")
    out.mkdir(parents=True, exist_ok=True)
    ev.to_csv(out / "events.csv", index=False)
    (out / "report.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
