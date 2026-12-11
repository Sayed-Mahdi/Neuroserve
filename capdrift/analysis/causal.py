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


def event_table(run: Path, pre_s: float = 1.0, stable_s: float = 1.0, max_s: float = 20.0) -> pd.DataFrame:
    recs = read_jsonl(run / "bursts.jsonl")
    evs = pd.DataFrame([r for r in recs if r.get("type") == "event"])
    if evs.empty:
        raise SystemExit(f"no burst events in {run}")
    reqs = pd.DataFrame([r for r in recs if r.get("type") == "request"])
    tel = load_telemetry(run)
    runs = clock_runs(tel)
    runs["state"] = runs["value"].map(_state)
    runs["dur"] = runs["end"] - runs["start"]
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
        pre = tel[(tel["t_wall"] >= t0 - pre_s) & (tel["t_wall"] <= t0)]["mem_clock_mhz"].dropna()
        vals = set(pre.round().astype(int))
        state0 = _state(vals.pop()) if len(vals) == 1 else "unstable"
        delay = math.nan
        if state0 in ("fast", "slow"):
            other = "slow" if state0 == "fast" else "fast"
            cand = runs[(runs["start"] > t0) & (runs["state"] == other) & (runs["dur"] >= stable_s - 0.06)]
            if len(cand):
                d = float(cand["start"].iloc[0]) - t0
                if d <= max_s:
                    delay = d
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
    a = ap.parse_args(argv)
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
