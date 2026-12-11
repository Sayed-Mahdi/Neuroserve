"""E0 analysis: how much does GPU capacity drift, can telemetry see it coming,
and what does it do to SLO attainment?

    capdrift-e0 runs/<run_dir> [--slo-ttft-ms 2000 --slo-itl-ms 100]

Writes `analysis/summary.json`, `analysis/report.md` and figures into the run
directory. It does not decide anything: the gates in docs/EXPERIMENT_PROTOCOL.md
are applied by people, across repeated runs, using these numbers.

Method in brief (details in the protocol):

1. **Step cost model.** Each step's GPU time is modelled as
   `elapsed = s(t) * (x . beta)`, where `x` describes the step's work (prefill
   tokens, decode requests, KV tokens read) and `s(t)` is a slowdown factor per
   1 s bin. `beta` comes from a separate **calibration run** at stable capacity
   (`--calibrate`, then `--reference`), so `s(t)` is the slowdown relative to that
   reference: 1.3 means the same work took 30% longer. Fitting `beta` and `s`
   from the same run is confounded (see `fit_capacity`) and only a fallback.
2. **Drift.** Spread of `s` at 1 s, 10 s and 60 s scales, and how long a change
   persists (autocorrelation).
3. **Lead/lag.** Cross-correlation of `s` with each telemetry signal. A peak at a
   positive lag means the signal moves *before* step time does.
4. **Added predictive value.** Predict `s(t+h)` from a reactive baseline (EMAs of
   past `s`, as an online-corrected predictor would) with and without telemetry,
   trained on the first 60% of the run and tested on the last 40%.
5. **Prefill vs decode sensitivity (H1b).** Elasticity of step time to SM clock
   for decode-only and prefill-heavy steps.
6. **SLO impact.** Per-request attainment (errors and rejections count as
   failures) against the capacity at the time the request arrived.
"""

from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

TELEMETRY_COLS = ["sm_clock_mhz", "mem_clock_mhz", "power_w", "temp_c", "power_limit_w"]
STEP_FEATURES = ["prefill_tokens", "decode_reqs", "sum_decode_kv_tokens", "sum_prefill_kv_tokens"]


# ---------- loading ----------


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    for p in (path, Path(str(path) + ".gz")):
        if p.exists():
            opener = gzip.open if p.suffix == ".gz" else open
            with opener(p, "rt") as f:
                return [json.loads(line) for line in f if line.strip()]
    return []


def load_steps(run: Path) -> pd.DataFrame:
    df = pd.DataFrame([r for r in read_jsonl(run / "steps.jsonl") if "iter" in r])
    if df.empty:
        return df
    df = df[df["elapsed_ms"].notna() & (df["elapsed_ms"] > 0)].copy()
    for c in STEP_FEATURES:
        if c not in df:
            df[c] = 0.0
        df[c] = df[c].fillna(0.0).astype(float)
    return df.sort_values("t_wall").reset_index(drop=True)


def load_telemetry(run: Path) -> pd.DataFrame:
    rows = [r for r in read_jsonl(run / "telemetry.jsonl") if r.get("type") == "sample"]
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["throttled"] = df.get("throttle", pd.Series([[]] * len(df))).apply(
        lambda x: int(bool([t for t in (x or []) if t != "gpu_idle"]))
    )
    return df.sort_values("t_wall").reset_index(drop=True)


def load_requests(run: Path) -> pd.DataFrame:
    rows = []
    records = []
    for f in sorted((run / "aiperf").rglob("profile_export.jsonl*")):
        records += read_jsonl(Path(str(f).removesuffix(".gz")))
    for r in records:
        md, m = r.get("metadata", {}), r.get("metrics") or {}
        if md.get("benchmark_phase", "profiling") != "profiling":
            continue

        def val(k, m=m):
            return (m.get(k) or {}).get("value")

        rows.append(
            {
                # Arrival = when AIPerf scheduled the request (credit issued), not when it
                # was sent: under client overload the send lags, hiding queueing delay.
                "t_start": (md.get("credit_issued_ns") or md.get("request_start_ns", 0)) / 1e9,
                "t_sent": md.get("request_start_ns", 0) / 1e9,
                "error": bool(r.get("error")) or md.get("was_cancelled", False),
                "ttft_ms": val("time_to_first_token"),
                "itl_ms": val("inter_token_latency"),
                "latency_ms": val("request_latency"),
                "isl": val("input_sequence_length"),
                "osl": val("output_sequence_length"),
            }
        )
    return pd.DataFrame(rows)


def aiperf_accounting(run: Path) -> dict[str, Any]:
    """Requests AIPerf *sent*, from its own log, per AIPerf invocation.

    With a finite --benchmark-grace-period, requests still in flight when the grace
    period ends are cancelled and do not appear in profile_export.jsonl at all
    (checked on the fake engine: 3004 sent, 2143 records; LOG L013). Those are the
    latest, most delayed requests, so dropping them hides failures exactly where
    capacity is short. They are counted here so the analysis can count them as failures.
    """
    import re

    sent = completed = cancelled = 0
    found = 0
    for log in sorted((run / "aiperf").rglob("logs/aiperf.log")):
        text = log.read_text(errors="replace")
        m = re.findall(r"sending complete \| sent=([\d,]+)", text)
        c = re.findall(r"\) complete \| completed=([\d,]+), cancelled=([\d,]+)", text)
        if m:
            found += 1
            sent += int(m[-1].replace(",", ""))
        if c:
            completed += int(c[-1][0].replace(",", ""))
            cancelled += int(c[-1][1].replace(",", ""))
    if not found:
        return {"note": "no AIPerf log with a sent count"}
    return {"aiperf_logs": found, "sent": sent, "completed": completed, "cancelled": cancelled}


# ---------- 1. capacity trace ----------


def design_matrix(steps: pd.DataFrame, names: list[str] | None = None):
    cols = names or ["intercept"] + STEP_FEATURES
    X = np.column_stack(
        [np.ones(len(steps)) if c == "intercept" else steps[c].to_numpy() for c in cols]
    )
    if names is None:  # drop features that never vary in this data
        keep = X.std(axis=0) > 0
        keep[0] = True
        cols = [c for c, k in zip(cols, keep, strict=False) if k]
        X = X[:, keep]
    return X, cols


def power_stability(tel: pd.DataFrame, run: Path | None = None, reference: dict | None = None,
                    window_s: float = 60.0, max_below_frac: float = 0.01) -> dict[str, Any]:  # fmt: skip
    """Was the machine the same machine for the whole run?

    Two kinds of change in the enforced power limit are distinguished (LOG L016):
    - a **regime change**: the ceiling (max over 60-s windows) moves (35, 70, 120 W on the laptop,
      with power source; seen within ~0.25 s of plugging in or unplugging). The run
      mixes two machines: never a calibration reference.
    - **modulation** below the ceiling: the platform lowers the limit for seconds
      (to 85 W in a 10-minute soak, with nothing touched). This is capacity drift,
      the thing E0 measures; it is reported, and a *calibration* run must have
      almost none of it (`max_below_frac`).
    """
    out: dict[str, Any] = {"stable": None}
    if tel is None or tel.empty or "power_limit_w" not in tel or tel["power_limit_w"].isna().all():
        out["note"] = "no power-limit telemetry"
        return out
    t = tel.loc[tel["power_limit_w"].notna(), ["t_wall", "power_limit_w"]]
    lim = t["power_limit_w"]
    ceiling = float(lim.quantile(0.99))
    # ceiling per window: a regime is a run of windows whose maximum limit agrees within 5 W
    win = ((t["t_wall"] - t["t_wall"].iloc[0]) // window_s).astype(int)
    wmax = lim.groupby(win).max().round(0)
    regimes, cur = [], None
    for w, v in wmax.items():
        if cur is None or abs(v - cur["ceiling_w"]) > 5:
            cur = {"ceiling_w": float(v), "from_s": float(w * window_s)}
            regimes.append(cur)
    below = float((lim < ceiling - 2.0).mean())
    out.update({
        "limit_ceiling_w": round(ceiling, 1),
        "limit_min_w": round(float(lim.min()), 1),
        "regimes": regimes,
        "frac_time_limit_below_ceiling": round(below, 4),
        "limit_changes": int((lim.diff().abs() > 0.5).sum()),
    })  # fmt: skip
    host = None
    if run is not None and (run / "manifest.json").exists():
        host = json.loads((run / "manifest.json").read_text()).get("host_state")
    if host:
        seen = {(h.get("power_source"), h.get("power_mode")) for h in host.get("snapshots", [])
                if h.get("available")}  # fmt: skip
        out["host_states_seen"] = sorted(map(str, seen))
        out["host_mismatches"] = host.get("mismatches", [])
        host_ok = len(seen) <= 1 and not host.get("mismatches")
    else:
        out["host_note"] = "host power state not measured for this run"
        host_ok = True
    out["same_regime"] = len(regimes) == 1 and host_ok
    out["calibration_grade"] = out["same_regime"] and below <= max_below_frac
    out["stable"] = out["calibration_grade"]
    # A run analysed against a calibration taken at another ceiling compares two machines.
    ref = (reference or {}).get("power_stability") or {}
    ref_ceiling = ref.get("limit_ceiling_w") or (max(ref["limit_values_w"]) if ref.get("limit_values_w") else None)
    if ref_ceiling is not None:
        out["reference_limit_ceiling_w"] = ref_ceiling
        out["same_ceiling_as_reference"] = abs(ref_ceiling - ceiling) <= 1.0
        if not out["same_ceiling_as_reference"]:
            out["warning"] = "enforced power-limit ceiling differs from the calibration reference"
    return out


def join_state(steps: pd.DataFrame, tel: pd.DataFrame, settle_s: float = 0.5) -> pd.DataFrame:
    """Each step with the NVML state around it: memory clock, P-state, limit, SM clock.

    A step is given a memory-clock state only if the clock was constant over the
    `settle_s` window centred on it; otherwise `mem_clock_mhz` is NaN. Single-sample
    flickers (seen in L018: a 9001 MHz reading with fast-state step times around it)
    would otherwise mislabel steps.
    """
    cols = [c for c in ("mem_clock_mhz", "sm_clock_mhz", "pstate", "power_limit_w", "temp_c") if c in tel]
    t = tel[["t_wall", *cols]].dropna(subset=["t_wall"]).sort_values("t_wall").reset_index(drop=True)
    s = steps.drop(columns=[c for c in cols if c in steps]).sort_values("t_wall")
    j = pd.merge_asof(s, t, on="t_wall", direction="nearest")
    if "mem_clock_mhz" in t and settle_s > 0:
        idx = pd.to_datetime(t["t_wall"], unit="s")
        mem = pd.Series(t["mem_clock_mhz"].to_numpy(), index=idx)
        w = f"{int(settle_s * 1000)}ms"
        rng = pd.DataFrame({"t_wall": t["t_wall"].to_numpy(),
                            "mmin": mem.rolling(w).min().to_numpy(),
                            "mmax": mem.rolling(w).max().to_numpy()})  # fmt: skip
        # trailing window ending at t + settle/2 = window centred on the step
        probe = pd.DataFrame({"t_end": j["t_wall"] + settle_s / 2, "k": range(len(j))})
        r = pd.merge_asof(probe.sort_values("t_end"), rng, left_on="t_end", right_on="t_wall",
                          direction="backward").sort_values("k")  # fmt: skip
        unstable = (r["mmin"].to_numpy() != r["mmax"].to_numpy())
        j.loc[unstable, "mem_clock_mhz"] = np.nan
    return j


def reference_mem_clock(j: pd.DataFrame, min_frac: float = 0.2) -> float | None:
    """The fastest memory-clock state that holds at least `min_frac` of the steps."""
    if "mem_clock_mhz" not in j or j["mem_clock_mhz"].isna().all():
        return None
    share = j["mem_clock_mhz"].value_counts(normalize=True)
    ok = share[share >= min_frac]
    return float(ok.index.max()) if len(ok) else None


def memory_state_effect(steps: pd.DataFrame, tel: pd.DataFrame) -> dict[str, Any]:
    """Step time of pure-decode steps by memory-clock state, at matched batch size and KV length (LOG L017).

    Same work, different state: the ratio is a direct, model-free measure of how much
    a state change costs, before any cost model is fitted.
    """
    if tel is None or tel.empty or "mem_clock_mhz" not in tel:
        return {"note": "no memory-clock telemetry"}
    j = join_state(steps, tel)
    j = j[j["prefill_tokens"] == 0]
    ref = reference_mem_clock(j)
    out: dict[str, Any] = {"reference_mem_clock_mhz": ref,
                           "share_of_decode_steps": {str(k): round(float(v), 3) for k, v in
                                                     j["mem_clock_mhz"].value_counts(normalize=True).items()}}  # fmt: skip
    rows = []
    kv_bins = [-1, 2_000, 5_000, 10_000, 20_000, 50_000, 1e12]
    for b, g in j.groupby([pd.cut(j["decode_reqs"], [0, 1, 4, 8, 16, 32, 64, 128, 1024]),
                           pd.cut(j["sum_decode_kv_tokens"], kv_bins)], observed=True):  # fmt: skip
        med = g.groupby("mem_clock_mhz")["elapsed_ms"].agg(["size", "median"])
        med = med[med["size"] >= 20]
        if ref in med.index:
            for m, r in med.iterrows():
                if m != ref:
                    rows.append({"decode_reqs": str(b[0]), "decode_kv_tokens": str(b[1]), "mem_clock_mhz": float(m), "n": int(r["size"]),
                                 "n_ref": int(med.loc[ref, "size"]),
                                 "step_time_ratio_vs_ref": round(float(r["median"] / med.loc[ref, "median"]), 3)})  # fmt: skip
    out["matched_comparisons"] = rows
    if rows:
        w = np.array([min(r["n"], r["n_ref"]) for r in rows], float)
        out["weighted_ratio"] = round(float(np.average([r["step_time_ratio_vs_ref"] for r in rows], weights=w)), 3)
    return out


def disturbance_effect(run: Path, steps: pd.DataFrame, tel: pd.DataFrame, edge_s: float = 5.0,
                       req: pd.DataFrame | None = None, boot: int = 200) -> dict[str, Any]:  # fmt: skip
    """Disturbance ON vs OFF, model-free, separating GPU-side from CPU-side effects (L019-L021).

    - hardware: enforced limit, memory-clock shares, SM clock, power, temperature, GPU and
      CPU utilisation, over the serving window only; how fast the limit follows each switch;
    - GPU execution: vLLM's CUDA-event `elapsed_ms`, matched on batch size and KV length,
      for pure-decode and for prefill-containing steps, overall and **within one
      memory-clock state** (a slowdown inside one state is not the state switch);
    - CPU side: wall time between consecutive iterations minus `elapsed_ms` ("host
      gap"), matched medians and the per-phase distribution (contention shows in the tail);
    - within the dominant memory state, a regression of log step time on ON, log SM clock,
      temperature and time (block-bootstrap SEs), so the part of the ON effect that the
      lower SM clock explains is separated from the rest;
    - request level: TTFT and ITL by phase, also within the dominant state, next to the
      step-level differences they should add up to (`attribution`);
    - per cycle: each ON interval against the OFF windows next to it.
    `edge_s` seconds after every switch are excluded on both sides.
    """
    recs = read_jsonl(run / "disturbance.jsonl")
    hdr = next((r for r in recs if r.get("type") == "header"), None)
    if hdr is None or not hdr.get("schedule"):
        return {"note": "no disturbance in this run"}
    t0 = hdr["t_wall_start"]
    sched = [(t0 + a, t0 + b) for a, b in hdr["schedule"]]
    end = t0 + hdr["args"]["duration_s"]
    stopped = [r for r in recs if r.get("type") == "end"]
    if stopped:  # the runner stops the disturbance when the load ends
        end = min(end, stopped[0]["t_wall"])
    aborted = [r for r in recs if r.get("type") == "thermal_abort"]
    if aborted:
        end = min(end, aborted[0]["t_wall"])
    edges = [x for iv in sched for x in iv]

    def label(t: pd.Series) -> pd.Series:
        tv = t.to_numpy()
        on = np.zeros(len(tv), bool)
        near = np.zeros(len(tv), bool)
        for a, b in sched:
            on |= (tv >= a) & (tv < b)
        for e in edges:
            near |= (tv >= e) & (tv < e + edge_s)
        lab = np.where(on, "on", "off").astype(object)  # not <U3: "excluded" would be cut to "exc"
        lab[near | (tv < t0) | (tv >= end)] = "excluded"
        return pd.Series(lab, index=t.index)

    out: dict[str, Any] = {"kind": hdr["args"].get("kind", "gpu"), "intervals_on": len(sched),
                           "edge_excluded_s": edge_s, "thermal_abort": aborted[0] if aborted else None}  # fmt: skip
    has_tel = tel is not None and not tel.empty
    ceiling = float(tel["power_limit_w"].quantile(0.99)) if has_tel else None
    if has_tel:
        tl = tel.assign(phase=label(tel["t_wall"]))
        if len(steps):  # idle GPU before or after the load is not compared
            tl = tl[(tl["t_wall"] >= steps["t_wall"].min()) & (tl["t_wall"] <= steps["t_wall"].max())]

        def opt(w: pd.DataFrame, c: str, f: str) -> float | None:
            return round(float(getattr(w[c], f)()), 2) if c in w and w[c].notna().any() else None

        for ph in ("on", "off"):
            w = tl[tl["phase"] == ph]
            if len(w):
                out[f"telemetry_{ph}"] = {
                    "limit_w_median": round(float(w["power_limit_w"].median()), 1),
                    "frac_limit_below_ceiling": round(float((w["power_limit_w"] < ceiling - 2).mean()), 3),
                    "mem_clock_share": {str(k): round(float(v), 3) for k, v in
                                        w["mem_clock_mhz"].value_counts(normalize=True).items()},
                    "sm_clock_median": float(w["sm_clock_mhz"].median()),
                    "power_w_median": round(float(w["power_w"].median()), 1),
                    "temp_c_median": float(w["temp_c"].median()),
                    "cpu_util_pct_median": opt(w, "cpu_util_pct", "median"),
                    "util_gpu_pct_mean": opt(w, "util_gpu_pct", "mean"),
                }  # fmt: skip
        # how fast the enforced limit follows each switch: first crossing of the midpoint
        if {"telemetry_on", "telemetry_off"} <= set(out):
            lon, loff = out["telemetry_on"]["limit_w_median"], out["telemetry_off"]["limit_w_median"]
            if abs(lon - loff) >= 3:
                mid = (lon + loff) / 2
                tv, lv = tel["t_wall"].to_numpy(), tel["power_limit_w"].to_numpy()
                bounds = [*edges[1:], end]
                resp: dict[str, list] = {"on": [], "off": []}
                for k, e in enumerate(edges):
                    if e >= end:
                        break
                    kind = "on" if k % 2 == 0 else "off"
                    w = (tv >= e) & (tv < bounds[k])
                    toward = lon if kind == "on" else loff
                    hit = w & ((lv < mid) if toward < mid else (lv > mid))
                    resp[kind].append(round(float(tv[hit].min() - e), 2) if hit.any() else None)
                out["limit_response_s"] = {
                    "midpoint_w": round(mid, 1), "after_on_edges": resp["on"], "after_off_edges": resp["off"],
                    **{f"median_after_{k}": (float(np.median([x for x in v if x is not None]))
                                             if any(x is not None for x in v) else None) for k, v in resp.items()}}  # fmt: skip

    # per-step quantities (host gap needs consecutive iterations, so before filtering)
    d = steps.sort_values("t_wall").copy()
    consecutive = d["iter"].diff() == 1 if "iter" in d else pd.Series(False, index=d.index)
    d["wall_ms"] = (d["t_wall"].diff() * 1000).where(consecutive)
    d["host_gap_ms"] = d["wall_ms"] - d["elapsed_ms"]
    if has_tel and "mem_clock_mhz" in tel:
        d = join_state(d, tel)
    d["phase"] = label(d["t_wall"])
    kv = d["sum_decode_kv_tokens"] if "sum_decode_kv_tokens" in d else pd.Series(0.0, index=d.index)
    d["bin"] = (pd.cut(d["decode_reqs"], [-1, 0, 1, 4, 8, 16, 32, 64, 128, 1024]).astype(str) + " | kv "
                + pd.cut(kv, [-1, 2e3, 5e3, 1e4, 2e4, 5e4, np.inf]).astype(str))  # fmt: skip
    pf = d[d["prefill_tokens"] > 0].copy()
    pf["bin"] = pd.cut(pf["prefill_tokens"], [0, 64, 128, 256, 512, 1024, 2048, 8192, np.inf]).astype(str)
    d = d[d["prefill_tokens"] == 0]

    def matched(frame: pd.DataFrame, col: str) -> dict[str, Any]:
        rows = []
        for b, g in frame.groupby("bin"):
            med = g.groupby("phase")[col].agg(["size", "median"])
            if {"on", "off"} <= set(med.index) and min(med.loc["on", "size"], med.loc["off", "size"]) >= 20:
                rows.append({"bin": b, "n_on": int(med.loc["on", "size"]), "n_off": int(med.loc["off", "size"]),
                             "on_median": round(float(med.loc["on", "median"]), 3),
                             "off_median": round(float(med.loc["off", "median"]), 3)})  # fmt: skip
        res: dict[str, Any] = {"cells": rows}
        if rows:
            w = np.array([min(r["n_on"], r["n_off"]) for r in rows], float)
            res["weighted_diff_ms_on_minus_off"] = round(float(np.average(
                [r["on_median"] - r["off_median"] for r in rows], weights=w)), 3)  # fmt: skip
            if col != "host_gap_ms":
                res["weighted_ratio_on_vs_off"] = round(float(np.average(
                    [r["on_median"] / r["off_median"] for r in rows], weights=w)), 4)  # fmt: skip
        return res

    states = sorted(m for m in d["mem_clock_mhz"].dropna().unique() if m > 1000) if "mem_clock_mhz" in d else []
    both = d[d["phase"].isin(["on", "off"])]
    dom = (float(both["mem_clock_mhz"].mode().iloc[0])
           if states and both["mem_clock_mhz"].notna().any() else None)  # fmt: skip
    out["dominant_memory_state_mhz"] = dom
    gpu = matched(d, "elapsed_ms")
    out["gpu_elapsed"] = gpu
    if "weighted_ratio_on_vs_off" in gpu:
        out["weighted_ratio_on_vs_off"] = gpu["weighted_ratio_on_vs_off"]
    if states:
        out["gpu_elapsed_within_memory_state"] = {
            str(m): matched(d[d["mem_clock_mhz"] == m], "elapsed_ms") for m in states}
    out["prefill_elapsed"] = matched(pf, "elapsed_ms")
    if dom is not None:
        out["prefill_elapsed_within_dominant_state"] = matched(pf[pf["mem_clock_mhz"] == dom], "elapsed_ms")
    if "sm_clock_mhz" in pf and len(pf):
        out["prefill_elapsed"]["sm_clock_median"] = {
            ph: float(g["sm_clock_mhz"].median()) for ph, g in pf.groupby("phase") if ph != "excluded"}
    hg = d.dropna(subset=["host_gap_ms"])
    out["host_gap"] = matched(hg, "host_gap_ms")
    out["host_gap"]["distribution_ms"] = {
        ph: {"n": int(len(g)), "mean": round(float(g["host_gap_ms"].mean()), 3),
             **{f"p{int(q * 100)}": round(float(g["host_gap_ms"].quantile(q)), 3) for q in (0.5, 0.9, 0.99)}}
        for ph, g in hg.groupby("phase") if ph != "excluded"}  # fmt: skip

    # requests
    if req is not None and not req.empty and "latency_ms" in req:
        r = req.dropna(subset=["latency_ms"]).copy()
        r["t_end"] = r["t_start"] + r["latency_ms"] / 1000
        frac_on = np.zeros(len(r))
        for a, b in sched:
            ov = (np.minimum(r["t_end"], b) - np.maximum(r["t_start"], a)).clip(lower=0)
            frac_on += (ov / (r["t_end"] - r["t_start"]).clip(lower=1e-6)).to_numpy()
        r["phase"] = np.where(frac_on >= 0.8, "on", np.where(frac_on <= 0.2, "off", "mixed"))
        # TTFT is short: label it by the phase its own window lies in
        p0 = label(r["t_start"]).to_numpy()
        p1 = label(r["t_start"] + r["ttft_ms"].fillna(0) / 1000).to_numpy()
        r["ttft_phase"] = np.where(p0 == p1, p0, "mixed")
        r = r[(r["t_start"] >= t0) & (r["t_end"] < end)]
        out["requests"] = {ph: {"n": int(len(g)),
                                "ttft_ms_median": float(g["ttft_ms"].median()),
                                "itl_ms_median": float(g["itl_ms"].median()),
                                "itl_ms_p90": float(g["itl_ms"].quantile(0.9))}
                           for ph, g in r.groupby("phase") if len(g)}  # fmt: skip
        if dom is not None and has_tel and len(r):
            probe = pd.DataFrame({"t_wall": r["t_start"].to_numpy(), "k": np.arange(len(r))})
            r["mem_state"] = join_state(probe, tel).sort_values("k")["mem_clock_mhz"].to_numpy()
            rd = r[r["mem_state"] == dom]
            out["requests_within_dominant_state"] = {
                "ttft_ms": {ph: {"n": int(len(g)), "median": round(float(g["ttft_ms"].median()), 2),
                                 "p90": round(float(g["ttft_ms"].quantile(0.9)), 2)}
                            for ph, g in rd.groupby("ttft_phase") if ph in ("on", "off")},
                "itl_ms": {ph: {"n": int(len(g)), "median": round(float(g["itl_ms"].median()), 3),
                                "p90": round(float(g["itl_ms"].quantile(0.9)), 3)}
                           for ph, g in rd.groupby("phase") if ph in ("on", "off")},
            }  # fmt: skip

    # per cycle, and regressions that separate ON from temperature, time and SM clock
    off_ref = d[d["phase"] == "off"].groupby("bin")["elapsed_ms"].median()
    d["norm"] = d["elapsed_ms"] / d["bin"].map(off_ref)
    if dom is not None:
        ws_ref = d[(d["phase"] == "off") & (d["mem_clock_mhz"] == dom)].groupby("bin")["elapsed_ms"].median()
        d["norm_ws"] = (d["elapsed_ms"] / d["bin"].map(ws_ref)).where(d["mem_clock_mhz"] == dom)
    if has_tel:
        temp = pd.merge_asof(d[["t_wall"]].sort_values("t_wall"), tel[["t_wall", "temp_c"]].sort_values("t_wall"),
                             on="t_wall", direction="nearest")["temp_c"].to_numpy()  # fmt: skip
        d = d.sort_values("t_wall").assign(temp_c=temp)
    cycles = []
    for k, (a, b) in enumerate(sched):
        if a >= end:
            break
        on_w = d[(d["t_wall"] >= a + edge_s) & (d["t_wall"] < b)]
        off_w = d[((d["t_wall"] >= a - (b - a)) & (d["t_wall"] < a))
                  | ((d["t_wall"] >= b + edge_s) & (d["t_wall"] < min(b + (b - a), end)))]  # fmt: skip
        if len(on_w) >= 20 and len(off_w) >= 20:
            c = {"cycle": k, "start_s": round(a - t0, 1),
                 "norm_step_time_on": round(float(on_w["norm"].median()), 3),
                 "norm_step_time_off_adjacent": round(float(off_w["norm"].median()), 3)}  # fmt: skip
            c["ratio"] = round(c["norm_step_time_on"] / c["norm_step_time_off_adjacent"], 3)
            if "norm_ws" in d and min(on_w["norm_ws"].notna().sum(), off_w["norm_ws"].notna().sum()) >= 20:
                c["ratio_within_dominant_state"] = round(float(on_w["norm_ws"].median() / off_w["norm_ws"].median()), 4)
            if "temp_c" in d:
                c["temp_on"], c["temp_off"] = float(on_w["temp_c"].median()), float(off_w["temp_c"].median())
            if "mem_clock_mhz" in d:
                c["slow_state_share_on"] = round(float((on_w["mem_clock_mhz"] < 10000).mean()), 3)
                c["slow_state_share_off"] = round(float((off_w["mem_clock_mhz"] < 10000).mean()), 3)
            cycles.append(c)
    out["cycles"] = cycles
    if cycles:
        rs = [c["ratio"] for c in cycles]
        out["cycles_summary"] = {"n": len(rs), "ratio_median": float(np.median(rs)),
                                 "ratio_min": min(rs), "ratio_max": max(rs),
                                 "cycles_with_ratio_above_1": int(sum(x > 1 for x in rs))}  # fmt: skip
        ws = [c["ratio_within_dominant_state"] for c in cycles if "ratio_within_dominant_state" in c]
        if ws:
            out["cycles_summary"]["within_dominant_state"] = {
                "n": len(ws), "ratio_median": float(np.median(ws)), "ratio_min": min(ws), "ratio_max": max(ws)}
    reg = d[d["phase"].isin(["on", "off"])].dropna(subset=["norm"])
    if "temp_c" in reg and len(reg) > 100:
        X = np.column_stack([np.ones(len(reg)), (reg["phase"] == "on").astype(float),
                             reg["temp_c"] - reg["temp_c"].mean(), (reg["t_wall"] - t0) / 60])  # fmt: skip
        coef, *_ = np.linalg.lstsq(X, reg["norm"].to_numpy(), rcond=None)
        out["regression_norm_step_time"] = {
            "on": round(float(coef[1]), 4), "per_deg_c": round(float(coef[2]), 4),
            "per_minute": round(float(coef[3]), 4), "n": int(len(reg)),
            "note": "all memory states pooled: confounded when the state switches during the run "
                    "(L021); use regression_within_dominant_state"}  # fmt: skip
    if "norm_ws" in d and has_tel:
        out["regression_within_dominant_state"] = _onoff_regression(d, tel, t0, boot)
    out["attribution"] = _attribution(out)
    return out


def _wls_block_bootstrap(xs: list[np.ndarray], y: np.ndarray, sw: np.ndarray, groups: list[np.ndarray],
                         rng: np.random.Generator, boot: int,
                         mask: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """Weighted least squares (weights sw**2) with an intercept, on the rows in `mask`;
    standard errors from resampling whole blocks (`groups`, lists of row indices)."""
    m = np.ones(len(y), bool) if mask is None else mask
    Xa = np.column_stack([np.ones(len(y)), *xs]) * sw[:, None]
    ya = y * sw
    coef = np.linalg.lstsq(Xa[m], ya[m], rcond=None)[0]
    bs = []
    for _ in range(boot):
        i = np.concatenate([groups[j] for j in rng.integers(0, len(groups), len(groups))])
        i = i[m[i]]
        if len(i) > len(xs) + 1:
            bs.append(np.linalg.lstsq(Xa[i], ya[i], rcond=None)[0])
    return coef, (np.std(bs, axis=0) if bs else np.full(len(coef), np.nan))


def _onoff_regression(d: pd.DataFrame, tel: pd.DataFrame, t0: float, boot: int = 200,
                      windows=(0.05, 1.0, 5.0)) -> dict[str, Any]:  # fmt: skip
    """mean log(step time / OFF median of its bin) per time window ~ ON + mean log(SM clock / 2 GHz)
    + temperature + minutes, within one memory state, weighted by steps per window.

    Why windows (L021): one NVML sample is a noisy reading of the clock a ~30 ms step ran
    at, and a noisy regressor is attenuated, so ON absorbs what the clock should explain.
    Averaging both sides over longer windows shrinks that error; a non-clock ON effect is
    real only if it persists as the window grows. SEs: bootstrap over 10 s blocks."""
    w = d[d["phase"].isin(["on", "off"])].dropna(subset=["norm_ws"])
    if len(w) < 100 or w["phase"].nunique() < 2 or "sm_clock_mhz" not in tel:
        return {"note": "not enough steps in both phases"}
    step_s = float(np.median(np.diff(np.sort(w["t_wall"].to_numpy())))) or 0.03
    rng = np.random.default_rng(0)
    res: dict[str, Any] = {"n_steps": int(len(w)), "note": "coefficients on log step time; ON = fractional slowdown"}
    for win in windows:
        k = ((w["t_wall"] - t0) // win).astype(int)
        g = w.assign(k=k, ly=np.log(w["norm_ws"])).groupby("k").agg(
            ly=("ly", "mean"), n=("ly", "size"), t=("t_wall", "mean"),
            ph=("phase", lambda x: x.iloc[0] if x.nunique() == 1 else "mixed"))  # fmt: skip
        tk = ((tel["t_wall"] - t0) // win).astype(int)
        tg = tel.assign(k=tk, lsm=np.log(tel["sm_clock_mhz"].clip(lower=1) / 2000.0)).groupby("k").agg(
            lsm=("lsm", "mean"), temp=("temp_c", "mean"))  # fmt: skip
        g = g.join(tg, how="inner")
        g = g[(g["ph"] != "mixed") & (g["n"] >= max(1, int(0.5 * win / step_s)))].dropna()
        if len(g) < 20 or g["ph"].nunique() < 2:
            continue
        on = (g["ph"] == "on").to_numpy(float)
        cols = {"on": on, "log_sm_clock": g["lsm"].to_numpy(), "temp_c": (g["temp"] - g["temp"].mean()).to_numpy(),
                "minutes": ((g["t"] - t0) / 60).to_numpy()}  # fmt: skip
        y, sw = g["ly"].to_numpy(), np.sqrt(g["n"].to_numpy(float))
        blocks = ((g["t"] - t0) // max(10.0, win)).astype(int).to_numpy()
        groups = [np.flatnonzero(blocks == b) for b in np.unique(blocks)]

        def fit(keys: list[str], mask: np.ndarray | None = None, *, cols=cols, y=y, sw=sw, groups=groups):
            return _wls_block_bootstrap([cols[c] for c in keys], y, sw, groups, rng, boot, mask)

        def cs(c: float, s: float) -> dict[str, float]:
            return {"coef": round(float(c), 4), "se": round(float(s), 4)}

        c0, s0 = fit(["on", "temp_c", "minutes"])
        c1, s1 = fit(["on", "log_sm_clock", "temp_c", "minutes"])
        r = {"n_windows": int(len(g)), "on_without_clock": cs(c0[1], s0[1]), "on_with_clock": cs(c1[1], s1[1]),
             "sm_clock_elasticity": cs(c1[2], s1[2]), "temp_c": cs(c1[3], s1[3]), "minutes": cs(c1[4], s1[4])}  # fmt: skip
        for ph, val in (("on", 1.0), ("off", 0.0)):  # clock sensitivity with the disturbance held fixed
            m = on == val
            if m.sum() > 10 and np.std(cols["log_sm_clock"][m]) > 0:
                ce, se = fit(["log_sm_clock", "temp_c", "minutes"], m)
                r[f"sm_clock_elasticity_{ph}_only"] = cs(ce[1], se[1])
        res[f"window_{win:g}s"] = r
    return res


def _attribution(out: dict[str, Any]) -> dict[str, Any]:
    """Request-level ON-OFF differences next to the step-level ones that should explain them.

    TTFT ≈ queueing + prefill step + CPU-side handling; ITL ≈ decode step + host gap.
    A request-level difference much larger than its step-level parts points to the CPU
    side outside vLLM's engine loop (frontend, client)."""
    dom = out.get("dominant_memory_state_mhz")
    a: dict[str, Any] = {"memory_state_mhz": dom}
    rq = out.get("requests_within_dominant_state", {})
    t, i = rq.get("ttft_ms", {}), rq.get("itl_ms", {})
    if {"on", "off"} <= set(t):
        a["ttft_ms_on_minus_off"] = round(t["on"]["median"] - t["off"]["median"], 2)
    if {"on", "off"} <= set(i):
        a["itl_ms_on_minus_off"] = round(i["on"]["median"] - i["off"]["median"], 3)
    pfx = out.get("prefill_elapsed_within_dominant_state", {})
    if "weighted_diff_ms_on_minus_off" in pfx:
        a["prefill_step_ms_on_minus_off"] = pfx["weighted_diff_ms_on_minus_off"]
    dec = out.get("gpu_elapsed_within_memory_state", {}).get(str(dom), {})
    if "weighted_diff_ms_on_minus_off" in dec:
        a["decode_step_ms_on_minus_off"] = dec["weighted_diff_ms_on_minus_off"]
    dist = out.get("host_gap", {}).get("distribution_ms", {})
    if {"on", "off"} <= set(dist):
        a["host_gap_mean_ms_on_minus_off"] = round(dist["on"]["mean"] - dist["off"]["mean"], 3)
    if {"itl_ms_on_minus_off", "decode_step_ms_on_minus_off", "host_gap_mean_ms_on_minus_off"} <= set(a):
        a["itl_unexplained_ms"] = round(a["itl_ms_on_minus_off"] - a["decode_step_ms_on_minus_off"]
                                        - a["host_gap_mean_ms_on_minus_off"], 3)  # fmt: skip
    if {"ttft_ms_on_minus_off", "prefill_step_ms_on_minus_off"} <= set(a):
        a["ttft_unexplained_by_prefill_step_ms"] = round(a["ttft_ms_on_minus_off"]
                                                         - a["prefill_step_ms_on_minus_off"], 2)  # fmt: skip
    return a


def calibrate(steps: pd.DataFrame, tel: pd.DataFrame | None = None,
              reference_state: bool = False) -> dict[str, Any]:  # fmt: skip
    """Fit the step cost model on a calibration run, assuming constant capacity (s = 1).

    The assumption is checked, not trusted: the SM clock spread and the residual
    spread during calibration are reported, and a calibration with a drifting
    clock should be rejected and repeated.

    With `reference_state`, only steps taken in one hardware state are used: the
    fastest memory-clock state with >= 20 % of steps, at the power-limit ceiling.
    s = 1 then means "this state", and s(t) in later runs is relative to it. Used
    when the platform switches states during serving (LOG L017), which a cool
    start does not prevent.
    """
    out: dict[str, Any] = {}
    if reference_state:
        if tel is None or tel.empty:
            raise SystemExit("reference-state calibration needs telemetry")
        j = join_state(steps, tel)
        ref = reference_mem_clock(j)
        ceiling = float(tel["power_limit_w"].quantile(0.99))
        keep = (j["mem_clock_mhz"] == ref) & (j["power_limit_w"] >= ceiling - 2.0)
        out["reference_state"] = {"mem_clock_mhz": ref, "power_limit_w_at_least": ceiling - 2.0,
                                  "steps_kept": int(keep.sum()), "steps_total": int(len(j)),
                                  "frac_kept": round(float(keep.mean()), 3)}  # fmt: skip
        steps = j[keep].reset_index(drop=True)
    X, names = design_matrix(steps)
    y = steps["elapsed_ms"].to_numpy()
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y / np.clip(X @ beta, 1e-6, None)
    out.update({
        "beta_ms": dict(zip(names, beta.tolist(), strict=False)),
        "residual_cv": float(np.std(resid) / np.mean(resid)),
        "steps": int(len(steps)),
        "ranges": {c: [float(steps[c].min()), float(steps[c].max())] for c in STEP_FEATURES},
    })  # fmt: skip
    if tel is not None and not tel.empty and "sm_clock_mhz" in tel:
        clk = tel["sm_clock_mhz"].dropna()
        clk = clk[(tel["t_wall"] >= steps["t_wall"].min()) & (tel["t_wall"] <= steps["t_wall"].max())]
        if len(clk):
            out["sm_clock_cv"] = float(clk.std() / clk.mean())
            out["sm_clock_p5_p95"] = [float(clk.quantile(0.05)), float(clk.quantile(0.95))]
    return out


def fit_capacity(
    steps: pd.DataFrame, bin_s: float = 1.0, iters: int = 50, reference: dict | None = None
):
    """Capacity trace s(t): observed step time / step time predicted by the cost model.

    With `reference` (a calibration from a separate run at stable capacity), beta is
    fixed and s(t) is the slowdown relative to that reference. This is the method
    for real experiments.

    Without it, beta and s are fitted jointly by alternating least squares. That is
    only identifiable when the work mix varies *within* each time bin. In a serving
    run, batch size changes slowly and rises when capacity falls (the queue grows),
    so the joint fit attributes part of a slowdown to the bigger batches and
    under-estimates it. The summary flags this case.
    """
    t0 = steps["t_wall"].iloc[0]
    b = ((steps["t_wall"] - t0) // bin_s).astype(int).to_numpy()
    y = steps["elapsed_ms"].to_numpy()
    if reference is not None:
        names = list(reference["beta_ms"])
        X, _ = design_matrix(steps, names)
        beta = np.array([reference["beta_ms"][c] for c in names])
        pred = np.clip(X @ beta, 1e-6, None)
        s_med = pd.Series(y / pred).groupby(b).median()
        s_bin = np.full(b.max() + 1, np.nan)
        s_bin[s_med.index.to_numpy()] = s_med.to_numpy()
        method = "reference"
    else:
        X, names = design_matrix(steps)
        s_bin = np.ones(b.max() + 1)
        beta = np.zeros(X.shape[1])
        for _ in range(iters):
            beta, *_ = np.linalg.lstsq(X / s_bin[b][:, None], y / s_bin[b], rcond=None)
            pred = np.clip(X @ beta, 1e-6, None)
            s_new = pd.Series(y / pred).groupby(b).median()
            s_bin = np.ones(b.max() + 1)
            s_bin[s_new.index.to_numpy()] = s_new.to_numpy()
            s_bin /= np.nanpercentile(s_bin[s_new.index.to_numpy()], 10)
        pred = np.clip(X @ beta, 1e-6, None)
        present = np.zeros(b.max() + 1, bool)
        present[np.unique(b)] = True
        s_bin = np.where(present, s_bin, np.nan)
        method = "joint (confounded; use a calibration reference)"
    resid = y / (pred * np.nan_to_num(s_bin[b], nan=1.0))
    trace = pd.DataFrame({"t": t0 + np.arange(b.max() + 1) * bin_s, "s": s_bin})
    fit = {
        "method": method,
        "beta_ms": dict(zip(names, beta.tolist(), strict=False)),
        "within_bin_residual_cv": float(np.std(resid) / np.mean(resid)),
        "bin_s": bin_s,
    }
    if reference is not None:
        outside = {
            c: float(((steps[c] < lo) | (steps[c] > hi * 1.1)).mean())
            for c, (lo, hi) in reference.get("ranges", {}).items()
            if c in steps
        }
        fit["frac_steps_outside_calibration_range"] = outside
    return trace, fit, steps.assign(step_ratio=y / pred)


# ---------- 2. drift ----------


def drift_summary(trace: pd.DataFrame) -> dict[str, Any]:
    s = trace.set_index("t")["s"].interpolate(limit_direction="both")
    out: dict[str, Any] = {}
    for w in (1, 10, 60):
        r = s.rolling(w, min_periods=max(1, w // 2)).median().dropna()
        if len(r) < 3:
            continue
        out[f"{w}s"] = {
            "cv": float(r.std() / r.mean()),
            "p5": float(r.quantile(0.05)),
            "p50": float(r.median()),
            "p95": float(r.quantile(0.95)),
            "max_over_min": float(r.max() / r.min()),
            "frac_time_slower_10pct": float((r > 1.1).mean()),
            "frac_time_slower_25pct": float((r > 1.25).mean()),
        }
    x = s - s.mean()
    ac = [float((x * x.shift(k)).mean() / x.var()) if x.var() > 0 else np.nan for k in range(1, 301)]
    below = [k for k, v in enumerate(ac, start=1) if v < 1 / np.e]
    out["autocorr_efold_s"] = below[0] if below else None
    return out


# ---------- 3. lead/lag ----------


def bin_telemetry(tel: pd.DataFrame, trace: pd.DataFrame) -> pd.DataFrame:
    bin_s = trace["t"].diff().median() if len(trace) > 1 else 1.0
    t0 = trace["t"].iloc[0]
    tel = tel[(tel["t_wall"] >= t0) & (tel["t_wall"] < trace["t"].iloc[-1] + bin_s)].copy()
    tel["bin"] = ((tel["t_wall"] - t0) // bin_s).astype(int)
    cols = [c for c in TELEMETRY_COLS + ["throttled"] if c in tel and tel[c].notna().any()]
    g = tel.groupby("bin")[cols].mean()
    df = trace.copy()
    df["bin"] = np.arange(len(df))
    return df.merge(g, left_on="bin", right_index=True, how="left")


def lead_lag(df: pd.DataFrame, max_lag: int = 30) -> dict[str, Any]:
    s = df["s"].interpolate(limit_direction="both")
    out = {}
    for c in [c for c in TELEMETRY_COLS + ["throttled"] if c in df]:
        x = df[c].interpolate(limit_direction="both")
        if x.std() == 0 or s.std() == 0:
            out[c] = {"note": "constant"}
            continue
        # corr(x(t), s(t + lag)); positive lag = x moves before s
        cc = {lag: float(x.corr(s.shift(-lag))) for lag in range(-max_lag, max_lag + 1)}
        best = max(cc, key=lambda k: abs(cc[k]) if not np.isnan(cc[k]) else -1)
        out[c] = {"peak_lag_s": best, "peak_corr": cc[best], "corr_at_0": cc[0]}
    return out


# ---------- 4. added predictive value ----------


def predictive_value(df: pd.DataFrame, horizons=(1, 5, 10, 30)) -> dict[str, Any]:
    s = df["s"].interpolate(limit_direction="both")
    # The reactive baseline includes the current value (persistence) as well as EMAs,
    # so it can never be weaker than persistence by construction of its features.
    base = pd.DataFrame(
        {"s_now": s, **{f"ema_{a}": s.ewm(alpha=a).mean() for a in (0.5, 0.1, 0.02)}}
    )
    tcols = [c for c in TELEMETRY_COLS + ["throttled"] if c in df and df[c].notna().any()]
    tel = df[tcols].interpolate(limit_direction="both") if tcols else pd.DataFrame(index=df.index)
    feats = tel.copy()
    for c in tcols:
        feats[f"d5_{c}"] = tel[c] - tel[c].shift(5)
    out = {"telemetry_features": tcols}
    n = len(df)
    for h in horizons:
        y = s.shift(-h)
        ok = y.notna() & feats.notna().all(axis=1) & base.notna().all(axis=1)
        idx = np.where(ok)[0]
        if len(idx) < 50:
            continue
        cut = idx[int(0.6 * len(idx))]
        tr, te = idx[idx < cut], idx[idx >= cut]
        res = {"persistence_mae": float(np.abs(s.iloc[te] - y.iloc[te]).mean())}
        for name, F in {"reactive": base, "reactive+telemetry": pd.concat([base, feats], axis=1)}.items():
            A = np.column_stack([np.ones(n), F.to_numpy()])
            mu, sd = A[tr].mean(0), A[tr].std(0)
            sd[sd == 0] = 1
            mu[0], sd[0] = 0, 1
            An = (A - mu) / sd
            lam = 1e-2 * np.eye(An.shape[1])
            lam[0, 0] = 0
            w = np.linalg.solve(An[tr].T @ An[tr] + lam, An[tr].T @ y.iloc[tr].to_numpy())
            res[f"{name}_mae"] = float(np.abs(An[te] @ w - y.iloc[te].to_numpy()).mean())
        if tcols:
            # Gain is measured against the *best* telemetry-free predictor, never a weak one.
            best = min(res["persistence_mae"], res["reactive_mae"])
            res["best_baseline"] = (
                "persistence" if res["persistence_mae"] <= res["reactive_mae"] else "reactive"
            )
            res["telemetry_gain_vs_best_pct"] = float(
                100 * (1 - res["reactive+telemetry_mae"] / best)
            )
        out[f"h{h}s"] = res
    return out


# ---------- 5. prefill vs decode sensitivity ----------


def clock_elasticity(steps: pd.DataFrame, tel: pd.DataFrame) -> dict[str, Any]:
    if tel.empty or "sm_clock_mhz" not in tel or tel["sm_clock_mhz"].isna().all():
        return {"note": "no SM clock telemetry"}
    m = pd.merge_asof(
        steps.sort_values("t_wall"),
        tel[["t_wall", "sm_clock_mhz"]].dropna().sort_values("t_wall"),
        on="t_wall",
        direction="nearest",
        tolerance=0.2,
    ).dropna(subset=["sm_clock_mhz"])
    out = {}
    groups = {
        "decode_only": m["prefill_tokens"] == 0,
        "prefill_heavy": m["prefill_tokens"] >= 512,
    }
    for name, mask in groups.items():
        g = m[mask & (m["sm_clock_mhz"] > 0)]
        if len(g) < 30 or g["sm_clock_mhz"].nunique() < 3:
            out[name] = {"n": int(len(g)), "note": "not enough clock variation"}
            continue
        x, y = np.log(g["sm_clock_mhz"]), np.log(g["step_ratio"])
        slope, _ = np.polyfit(x, y, 1)
        out[name] = {"n": int(len(g)), "elasticity": float(slope)}
    out["reading"] = "-1 = step time scales inversely with SM clock (compute-bound); ~0 = insensitive"
    return out


# ---------- 6. SLO impact ----------


def slo_impact(req: pd.DataFrame, trace: pd.DataFrame, ttft_ms: float, itl_ms: float,
               accounting: dict[str, Any] | None = None):  # fmt: skip
    if req.empty:
        return {"note": "no AIPerf records"}
    r = req.copy()
    r["met"] = (
        ~r["error"]
        & r["ttft_ms"].notna()
        & (r["ttft_ms"] <= ttft_ms)
        & (r["itl_ms"].fillna(0) <= itl_ms)
    )
    tr = trace.dropna().sort_values("t")
    r = pd.merge_asof(r.sort_values("t_start"), tr, left_on="t_start", right_on="t", direction="backward")
    out: dict[str, Any] = {
        "slo": {"ttft_ms": ttft_ms, "itl_ms": itl_ms},
        "requests": int(len(r)),
        "errors_counted_as_failures": int(r["error"].sum()),
        "attainment": float(r["met"].mean()),
    }
    if accounting and "sent" in accounting:
        missing = max(0, accounting["sent"] - len(r))
        out["sent"] = accounting["sent"]
        out["unrecorded_counted_as_failures"] = missing
        # The headline number: every request sent, with unrecorded ones as failures.
        out["attainment_over_sent"] = float(r["met"].sum() / max(accounting["sent"], len(r)))
        if missing:
            out["warning"] = (f"{missing} sent requests have no record (cancelled at the end of the grace "
                              "period); the capacity-quartile breakdown below cannot include them")
    r = r.dropna(subset=["s"])
    if len(r) > 20 and r["s"].nunique() > 1:
        q = pd.qcut(r["s"].rank(method="first"), 4, labels=["q1_fastest", "q2", "q3", "q4_slowest"])
        out["attainment_by_capacity_quartile"] = {
            str(k): {"attainment": float(v["met"].mean()), "mean_s": float(v["s"].mean()), "n": int(len(v))}
            for k, v in r.groupby(q, observed=True)
        }
    return out, r


# ---------- report ----------


def plot(run: Path, df: pd.DataFrame, steps: pd.DataFrame, req: pd.DataFrame | None) -> list[str]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_dir = run / "analysis"
    files = []
    t = df["t"] - df["t"].iloc[0]
    tcols = [c for c in ("sm_clock_mhz", "power_w", "temp_c") if c in df and df[c].notna().any()]
    fig, axes = plt.subplots(1 + len(tcols), 1, figsize=(10, 2.2 * (1 + len(tcols))), sharex=True)
    axes = np.atleast_1d(axes)
    axes[0].plot(t, df["s"], lw=0.8, color="#2a6f97")
    axes[0].set_ylabel("slowdown s(t)")
    for ax, c in zip(axes[1:], tcols, strict=False):
        ax.plot(t, df[c], lw=0.8, color="#555")
        ax.set_ylabel(c)
    axes[-1].set_xlabel("time since start (s)")
    fig.tight_layout()
    fig.savefig(out_dir / "capacity_trace.png", dpi=120)
    plt.close(fig)
    files.append("capacity_trace.png")
    if req is not None and len(req) > 20:
        r = req.copy()
        r["tb"] = ((r["t_start"] - df["t"].iloc[0]) // 10) * 10
        g = r.groupby("tb").agg(att=("met", "mean"), s=("s", "mean"))
        fig, ax = plt.subplots(figsize=(10, 2.6))
        ax.plot(g.index, g["att"], color="#bc4749", label="SLO attainment (10 s)")
        ax.set_ylabel("attainment")
        ax.set_ylim(0, 1.05)
        ax2 = ax.twinx()
        ax2.plot(g.index, g["s"], color="#2a6f97", lw=0.8, label="slowdown")
        ax2.set_ylabel("slowdown")
        ax.set_xlabel("time since start (s)")
        fig.tight_layout()
        fig.savefig(out_dir / "slo_vs_capacity.png", dpi=120)
        plt.close(fig)
        files.append("slo_vs_capacity.png")
    return files


def versions() -> dict[str, str]:
    """Versions of the analysis stack, stored with every result so a number can be reproduced."""
    import platform
    import subprocess

    import matplotlib

    sha = subprocess.run(["git", "-C", str(Path(__file__).resolve().parents[2]), "rev-parse", "HEAD"],
                         capture_output=True, text=True).stdout.strip()  # fmt: skip
    return {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
            "matplotlib": matplotlib.__version__, "capdrift_git": sha}  # fmt: skip


def compare_calibrations(paths: list[Path]) -> dict[str, Any]:
    """Run-to-run spread of the cost model across repeated calibration runs (noise floor)."""
    cals = [load_reference(p) for p in paths]
    out: dict[str, Any] = {"runs": [str(p) for p in paths], "beta_ms": {}}
    for k in cals[0]["beta_ms"]:
        v = np.array([c["beta_ms"][k] for c in cals])
        out["beta_ms"][k] = {"values": v.tolist(), "cv": float(v.std(ddof=1) / abs(v.mean())) if len(v) > 1 else None}
    out["residual_cv"] = [c["residual_cv"] for c in cals]
    out["power_stable"] = [c.get("power_stability", {}).get("stable") for c in cals]
    return out


def load_reference(path: Path | None) -> dict | None:
    if path is None:
        return None
    p = path / "analysis" / "calibration.json" if path.is_dir() else path
    return json.loads(p.read_text())


def analyze(
    run: Path, ttft_ms: float, itl_ms: float, bin_s: float = 1.0, reference: Path | None = None
) -> dict[str, Any]:
    (run / "analysis").mkdir(exist_ok=True)
    steps = load_steps(run)
    if len(steps) < 100:
        raise SystemExit(f"only {len(steps)} timed steps in {run}; was vLLM started with "
                         "--enable-logging-iteration-details and the plugin installed?")  # fmt: skip
    ref = load_reference(reference)
    trace, fit, steps = fit_capacity(steps, bin_s, reference=ref)
    if ref is not None:
        fit["reference"] = str(reference)
    tel = load_telemetry(run)
    df = bin_telemetry(tel, trace) if not tel.empty else trace.assign(bin=range(len(trace)))
    req = load_requests(run)
    slo = slo_impact(req, trace, ttft_ms, itl_ms, aiperf_accounting(run))
    slo_summary, req_joined = slo if isinstance(slo, tuple) else (slo, None)
    summary = {
        "run": run.name,
        "steps": int(len(steps)),
        "duration_s": float(steps["t_wall"].iloc[-1] - steps["t_wall"].iloc[0]),
        "cost_model": fit,
        "drift": drift_summary(trace),
        "lead_lag": lead_lag(df) if not tel.empty else {"note": "no telemetry"},
        "predictive_value": predictive_value(df),
        "clock_elasticity": clock_elasticity(steps, tel),
        "power_stability": power_stability(tel, run, reference=ref),
        "versions": versions(),
        "slo_impact": slo_summary,
        "disturbance_effect": disturbance_effect(run, steps, tel, req=req),
        "memory_state_effect": memory_state_effect(steps, tel),
    }
    figs = plot(run, df, steps, req_joined)
    (run / "analysis" / "summary.json").write_text(json.dumps(summary, indent=2, default=float))
    df.to_csv(run / "analysis" / "capacity_trace.csv", index=False)
    (run / "analysis" / "report.md").write_text(render(summary, figs))
    return summary


def render(s: dict[str, Any], figs: list[str]) -> str:
    lines = [f"# E0 analysis: {s['run']}", "",
             f"{s['steps']} timed steps over {s['duration_s']:.0f} s.", "",
             "## Drift of the capacity trace", "", "| window | CV | p5 | p50 | p95 | max/min | >10% slower | >25% slower |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]  # fmt: skip
    for w, d in s["drift"].items():
        if isinstance(d, dict):
            lines.append(f"| {w} | {d['cv']:.3f} | {d['p5']:.3f} | {d['p50']:.3f} | {d['p95']:.3f} | "
                         f"{d['max_over_min']:.2f} | {d['frac_time_slower_10pct']:.1%} | "
                         f"{d['frac_time_slower_25pct']:.1%} |")  # fmt: skip
    lines += ["", f"Autocorrelation e-folding time: {s['drift'].get('autocorr_efold_s')} s", "",
              "## Lead/lag (positive lag = signal moves first)", "", "```",
              json.dumps(s["lead_lag"], indent=2), "```", "",
              "## Added predictive value of telemetry over a reactive (EMA) predictor", "", "```",
              json.dumps(s["predictive_value"], indent=2), "```", "",
              "## Power-state stability (a run with a changed limit mixes two machines)", "", "```",
              json.dumps(s["power_stability"], indent=2), "```", "",
              "## Disturbance ON vs OFF (model-free)", "", "```",
              json.dumps(s["disturbance_effect"], indent=2), "```", "",
              "## Memory-clock state effect (model-free)", "", "```",
              json.dumps(s["memory_state_effect"], indent=2), "```", "",
              "## Clock elasticity (H1b)", "", "```", json.dumps(s["clock_elasticity"], indent=2), "```", "",
              "## SLO impact (errors and rejections count as failures)", "", "```",
              json.dumps(s["slo_impact"], indent=2), "```", ""]  # fmt: skip
    lines += [f"![{f}]({f})" for f in figs]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("run", type=Path)
    p.add_argument("--slo-ttft-ms", type=float, default=2000.0, help="default: MLPerf server, Llama-3.1-8B")
    p.add_argument("--slo-itl-ms", type=float, default=100.0)
    p.add_argument("--bin-s", type=float, default=1.0)
    p.add_argument("--reference", type=Path, help="calibration run dir or calibration.json")
    p.add_argument("--calibrate", action="store_true",
                   help="fit the cost model on this run (assumes stable capacity) and stop")  # fmt: skip
    p.add_argument("--reference-state", action="store_true",
                   help="fit only on steps in the fastest common memory-clock state at the limit ceiling "
                        "(automatic when the limit was modulated)")  # fmt: skip
    p.add_argument("--allow-unstable-power", action="store_true",
                   help="calibrate even if the power limit or host power state changed (not for E0)")  # fmt: skip
    p.add_argument("--compare", type=Path, nargs="+", metavar="CAL_RUN",
                   help="compare the cost model of repeated calibration runs (noise floor) and stop")  # fmt: skip
    a = p.parse_args(argv)
    if not a.run.is_dir():
        raise SystemExit(f"no run directory {str(a.run)!r}: did the run start? (list runs with: ls -td runs/*)")
    if a.calibrate and len(load_steps(a.run)) < 100:
        raise SystemExit(f"{a.run} has fewer than 100 timed vLLM steps; the run failed or did not start "
                         "(see its manifest.json and vllm.log)")
    if a.compare:
        print(json.dumps(compare_calibrations([a.run, *a.compare]), indent=2))
        return
    if a.calibrate:
        (a.run / "analysis").mkdir(exist_ok=True)
        tel = load_telemetry(a.run)
        stab = power_stability(tel, a.run)
        steps = load_steps(a.run)
        if stab.get("same_regime") is False and not a.allow_unstable_power:
            print(json.dumps(stab, indent=2))
            raise SystemExit("power regime changed during the calibration run (power source/mode or "
                             "limit ceiling): repeat it in a verified configuration")
        # Modulation within the regime (state switching during serving, L017): fit on one state.
        use_ref = a.reference_state or (stab.get("calibration_grade") is False and not a.allow_unstable_power)
        cal = calibrate(steps, tel, reference_state=use_ref)
        cal["memory_state_effect"] = memory_state_effect(steps, tel)
        cal["power_stability"] = stab
        cal["versions"] = versions()
        (a.run / "analysis" / "calibration.json").write_text(json.dumps(cal, indent=2))
        print(json.dumps(cal, indent=2))
        return
    s = analyze(a.run, a.slo_ttft_ms, a.slo_itl_ms, a.bin_s, a.reference)
    print(json.dumps({k: s[k] for k in ("drift", "predictive_value", "slo_impact")}, indent=2, default=float))


if __name__ == "__main__":
    main()
