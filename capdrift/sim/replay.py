"""Replay recorded runs through the simulator and check it against what was measured.

Protocol §6: the simulator is validated before the oracle experiment. For the
reactive baseline (stock vLLM, FCFS), simulated and measured attainment on the
same run must agree within the run-to-run spread; otherwise the simulator is
fixed first. The comparison is per AIPerf phase, on TTFT and TPOT percentiles,
attainment at the MLPerf server and interactive SLOs and throughput.

What a replay takes from the run: the recorded requests (send time, prompt and
output tokens, max_tokens, the HTTP ack delay), the KV cache size from vllm.log,
and two capacity traces from the step log, s_dec(t) and s_pf(t) (engine.py).
Closed-loop phases (AIPerf --concurrency) are replayed as closed loops: the k-th
simulated request carries the k-th recorded request's sizes and ack delay, and
the send times follow the simulated completions.

Ablations, to show what each modelled mechanism is worth: one scalar capacity
trace (s_dec = s_pf), constant capacity (the reference state throughout) and
synchronous scheduling.

Usage: capdrift-sim validate --reference <calibration run> RUN [RUN ...] [--out DIR]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from capdrift.analysis.e0 import load_reference, load_steps, read_jsonl
from capdrift.sim.engine import (
    Capacity,
    ClosedLoop,
    Engine,
    EngineConfig,
    OpenLoop,
    Request,
    request_rows,
)

# MLPerf Llama-3.1-8B: (TTFT ms, TPOT ms)
SLOS = {"server": (2000.0, 100.0), "interactive": (500.0, 30.0)}
# Step records reach the frontend about two decode steps after the GPU step ends:
# at concurrency 1 the prefill record arrives 55-60 ms after the first token
# (LOG L024). Records are moved back by this much before binning.
RECORD_LAG_S = 0.06
DELTA_OUT_MS = 2.5  # step end -> token at the client, measured at concurrency 1
MIN_PF_TOKENS = 64  # prefill steps used for s_pf (smaller chunks are mostly intercept)
STALL_RATIO = 1.8  # a step this much slower than expected (and by STALL_MIN_MS) is a stall
STALL_MIN_MS = 20.0

VARIANTS = {
    "full": {"split": True, "constant": False, "async_scheduling": True, "stalls": True},
    "scalar_capacity": {"split": False, "constant": False, "async_scheduling": True, "stalls": True},
    "constant_capacity": {"split": True, "constant": True, "async_scheduling": True, "stalls": True},
    "sync_scheduling": {"split": True, "constant": False, "async_scheduling": False, "stalls": True},
    "no_stalls": {"split": True, "constant": False, "async_scheduling": True, "stalls": False},
}


# ---------- loading ----------


@dataclass
class Phase:
    index: int
    name: str
    mode: str  # "closed" or "open"
    concurrency: int | None
    rate: float | None
    duration_s: float | None
    t_load_start: float | None
    t_load_end: float | None
    req: pd.DataFrame  # recorded requests, sorted by send time


def _arg(args: list, flag: str) -> str | None:
    args = [str(a) for a in args]
    for i, a in enumerate(args[:-1]):
        if a == flag:
            return args[i + 1]
    return None


def engine_limits(run: Path) -> dict[str, Any]:
    """KV blocks and scheduler limits of the run's vLLM (from vllm.log and the config)."""
    log = run / "vllm.log"
    text = log.read_text(errors="replace") if log.exists() else ""
    m = re.search(r"GPU KV cache size: ([\d,]+) tokens", text)
    kv_tokens = int(m.group(1).replace(",", "")) if m else None
    m = re.search(r"Extended KV cache to (\d+) blocks", text) or re.search(
        r"(\d+) KV cache blocks", text
    )
    blocks = int(m.group(1)) if m else None
    cfg = yaml.safe_load((run / "config.yaml").read_text())
    vargs = cfg.get("vllm", {}).get("args", [])
    if kv_tokens is not None and blocks is None:
        # --kv-cache-memory: vLLM logs only the size in tokens. Its blocks are 64 tokens
        # for this model (earlier runs: 22,016 tokens = 344 blocks) unless --block-size says otherwise.
        blocks = kv_tokens // int(_arg(vargs, "--block-size") or 64)
    if kv_tokens is None or blocks is None:
        raise SystemExit(f"{run}: KV cache size not found in vllm.log")
    return {
        "kv_tokens": kv_tokens,
        "kv_blocks": blocks,
        "block_size": kv_tokens // blocks,
        "max_num_seqs": int(_arg(vargs, "--max-num-seqs") or 256),
        "token_budget": int(_arg(vargs, "--max-num-batched-tokens") or 2048),
    }


def _sessions(d: Path) -> dict[str, list[tuple[int | None, str]]]:
    """Per AIPerf session: (max_tokens, prompt content hash) of each turn."""
    p = d / "inputs.json"
    if not p.exists():
        return {}
    out = {}
    for s in json.loads(p.read_text()).get("data", []):
        out[s.get("session_id")] = [
            (pl.get("max_completion_tokens", pl.get("max_tokens")),
             hashlib.sha1(json.dumps(pl.get("messages"), sort_keys=True).encode()).hexdigest()[:16])
            for pl in s.get("payloads", [])
        ]  # fmt: skip
    return out


def load_records(d: Path) -> pd.DataFrame:
    """AIPerf per-request records of one phase directory, with the prompt's identity
    (AIPerf draws prompts from a fixed set of sessions, so they repeat)."""
    sessions = _sessions(d)
    rows = []
    for r in read_jsonl(d / "profile_export.jsonl"):
        md = r.get("metadata", {})
        m = {k: (v.get("value") if isinstance(v, dict) else v) for k, v in (r.get("metrics") or {}).items()}
        ns = {k: md.get(k) for k in ("credit_issued_ns", "request_start_ns", "request_ack_ns", "request_end_ns")}
        out = m.get("usage_completion_tokens")
        osl = m.get("output_sequence_length")
        turns = sessions.get(md.get("conversation_id"), [])
        ti = md.get("turn_index", 0) or 0
        max_tok, prompt_id = turns[ti] if ti < len(turns) else (None, None)
        if max_tok is None and osl and m.get("osl_mismatch_diff_pct") is not None:
            max_tok = round(osl / (1 + m["osl_mismatch_diff_pct"] / 100))
        rows.append({
            "t_credit": (ns["credit_issued_ns"] or ns["request_start_ns"] or 0) / 1e9,
            "t_send": (ns["request_start_ns"] or 0) / 1e9,
            "t_ack": ns["request_ack_ns"] / 1e9 if ns["request_ack_ns"] else math.nan,
            "t_end": (ns["request_end_ns"] or 0) / 1e9,
            "prompt": m.get("usage_prompt_tokens"),
            "output": out,
            "osl": osl,
            "max_tokens": max_tok,
            "prompt_id": prompt_id,
            "ttft_ms": m.get("time_to_first_token"),
            "tpot_ms": m.get("inter_token_latency"),
            "latency_ms": m.get("request_latency"),
            "error": bool(r.get("error")) or bool(md.get("was_cancelled")),
            "profiling": md.get("benchmark_phase", "profiling") == "profiling",
        })  # fmt: skip
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.sort_values("t_send").reset_index(drop=True)


def load_phases(run: Path) -> list[Phase]:
    cfg = yaml.safe_load((run / "config.yaml").read_text())
    ai = cfg.get("aiperf", {})
    if "phases" in ai:
        specs = [(p["name"], list(ai.get("common_args", [])) + list(p.get("args", [])))
                 for p in ai["phases"]]  # fmt: skip
    else:
        specs = [("main", list(ai.get("args", [])))]
    ev: dict[int, dict[str, float]] = {}
    man = json.loads((run / "manifest.json").read_text())
    for e in man.get("events", []):
        if e.get("event") in ("load_start", "load_end"):
            ev.setdefault(int(e.get("phase", 0) or 0), {})[e["event"]] = e["t_wall"]
    phases = []
    for i, (name, args) in enumerate(specs):
        d = run / "aiperf" / f"{i:02d}_{name}"
        if not d.exists():
            d = run / "aiperf"
        conc, rate, dur = (_arg(args, f) for f in ("--concurrency", "--request-rate", "--benchmark-duration"))
        phases.append(Phase(
            index=i, name=name, mode="open" if rate else "closed",
            concurrency=int(conc) if conc else None, rate=float(rate) if rate else None,
            duration_s=float(dur) if dur else None,
            t_load_start=ev.get(i, {}).get("load_start"), t_load_end=ev.get(i, {}).get("load_end"),
            req=load_records(d),
        ))  # fmt: skip
    return phases


# ---------- capacity ----------


def _window_median(i: np.ndarray, v: np.ndarray, nb: int, w: int) -> np.ndarray:
    """Median of v over the entries whose bin is within +-w of each bin (NaN if none)."""
    order = np.argsort(i, kind="stable")
    i, v = i[order], v[order]
    lo = np.searchsorted(i, np.arange(nb) - w, side="left")
    hi = np.searchsorted(i, np.arange(nb) + w, side="right")
    return np.array([np.median(v[a:b]) if b > a else np.nan for a, b in zip(lo, hi, strict=True)])


def capacity_traces(steps: pd.DataFrame, beta: dict[str, float], bin_s: float = 1.0,
                    lag_s: float = RECORD_LAG_S, window_bins: int = 2) -> pd.DataFrame:  # fmt: skip
    """Per-bin capacity factors of a run, in the simulator's cost model (engine.Capacity).

    s_dec: median, over decode-only steps in the bin, of elapsed / memory-bound part.
    s_pf: median, over prefill steps within +-window_bins (prefill steps are sparse in
    decode-heavy load), of (elapsed - s_dec * memory-bound part) / compute-bound part.
    With several prefill chunks in a step, the split of the context between them is not
    logged; it is charged as if it belonged to a chunk of the mean size.
    s: the scalar alternative, median of elapsed / whole model per bin.
    Steps more than STALL_RATIO times slower than their local median are one-off stalls
    (the first step of a new batch shape: 270 ms for 70 tokens, 300 ms for 546; LOG L024).
    They are left out of the factors and returned in attrs["stalls"] as (step start,
    excess ms, was a prefill step) for replay. Bins without the steps a factor needs are
    interpolated in time."""
    cap = Capacity(beta)
    t_end = steps["t_wall"].to_numpy() - lag_s
    el = steps["elapsed_ms"].to_numpy()
    n_pf = steps["prefill_tokens"].to_numpy()
    reqs = np.maximum(steps["prefill_reqs"].fillna(1).to_numpy(), 1) if "prefill_reqs" in steps else np.ones(len(steps))
    ctx = steps["sum_prefill_kv_tokens"].to_numpy()
    mem, cmp = cap.base_ms(n_pf, steps["decode_reqs"].to_numpy(), steps["sum_decode_kv_tokens"].to_numpy(),
                           (n_pf / reqs) * ctx)  # fmt: skip
    t0 = float(t_end.min())
    i = ((t_end - t0) // bin_s).astype(int)
    nb = int(i.max()) + 1
    idx = pd.RangeIndex(nb)

    def per_bin(values) -> np.ndarray:
        return pd.Series(values, index=idx).interpolate(limit_direction="both").to_numpy()

    dec = n_pf == 0
    rd = el / mem
    med_dec = per_bin(pd.Series(rd[dec]).groupby(i[dec]).median().reindex(idx).to_numpy())
    stall_dec = dec & (rd > STALL_RATIO * med_dec[i]) & (el - med_dec[i] * mem > STALL_MIN_MS)
    keep = dec & ~stall_dec
    s_dec = per_bin(pd.Series(rd[keep]).groupby(i[keep]).median().reindex(idx).to_numpy())
    pred = s_dec[i] * mem
    ratio = (el - pred) / np.where(cmp > 0, cmp, np.nan)
    # a stall either way: far above the reference (the only prefill step near it may be
    # the stall itself, as at a phase start), or far above its neighbours
    stall_pf = (n_pf > 0) & (el - pred - cmp > np.maximum(STALL_MIN_MS, (STALL_RATIO - 1) * cmp))
    s_pf = np.full(nb, np.nan)
    cand = (n_pf >= MIN_PF_TOKENS) & np.isfinite(ratio) & ~stall_pf
    if cand.any():
        local = per_bin(_window_median(i[cand], ratio[cand], nb, window_bins))
        expect = pred + local[i] * cmp
        stall_pf |= (n_pf > 0) & (el > STALL_RATIO * expect) & (el - expect > STALL_MIN_MS)
        use = cand & ~stall_pf
        if use.any():
            s_pf = per_bin(_window_median(i[use], ratio[use], nb, window_bins))
    s_pf = np.where(np.isfinite(s_pf), s_pf, s_dec)
    s = per_bin(pd.Series(el / (mem + cmp)).groupby(i).median().reindex(idx).to_numpy())
    n = np.bincount(i, minlength=nb)
    npf = np.bincount(i[(n_pf >= MIN_PF_TOKENS) & ~stall_pf], minlength=nb)
    out = pd.DataFrame({"t": t0 + np.arange(nb) * bin_s, "s_dec": s_dec, "s_pf": s_pf, "s": s,
                        "n_steps": n, "n_prefill_steps": npf})  # fmt: skip
    stall = stall_dec | stall_pf
    excess = el - (pred + s_pf[i] * cmp)
    out.attrs["stalls"] = sorted(zip((t_end - el / 1000.0)[stall].tolist(), excess[stall].tolist(),
                                     (n_pf > 0)[stall].tolist(), strict=True))  # fmt: skip
    return out


def make_capacity(tr: pd.DataFrame, beta: dict[str, float], variant: dict[str, Any],
                  bin_s: float = 1.0) -> Capacity:  # fmt: skip
    """A fresh Capacity for one simulation (it keeps track of the stalls it replayed)."""
    t0 = float(tr["t"].iloc[0])
    stalls = tr.attrs.get("stalls", []) if variant.get("stalls", True) else []
    if variant.get("constant"):
        return Capacity(beta, t0, bin_s, [1.0], [1.0], stalls)
    if variant.get("split", True):
        return Capacity(beta, t0, bin_s, tr["s_dec"], tr["s_pf"], stalls)
    return Capacity(beta, t0, bin_s, tr["s"], tr["s"], stalls)


# ---------- simulation of one recorded phase ----------


def _closed_loop_turnaround(rec: pd.DataFrame, n_users: int) -> float:
    """Client turnaround: a request ends -> the next credit (k-th end, k+N-th credit),
    plus credit -> send."""
    ends = np.sort(rec["t_end"].to_numpy())
    credits = np.sort(rec["t_credit"].to_numpy())
    k = min(len(ends), len(credits) - n_users)
    ta = (credits[n_users:n_users + k] - ends[:k]) if k > 0 else np.array([0.001])
    ta = ta[ta >= 0]
    send = (rec["t_send"] - rec["t_credit"]).clip(lower=0)
    return float(np.median(ta) if len(ta) else 0.001) + float(send.median())


def phase_source(ph: Phase, rid0: int = 0) -> ClosedLoop | OpenLoop:
    """The phase's requests as a source: its recorded open-loop arrivals, or closed-loop
    users whose k-th request carries the k-th recorded request's sizes, prompt and ack
    delay. Request ids start at rid0 (they must be unique across a replayed run)."""
    rec = ph.req.dropna(subset=["prompt", "output"]).reset_index(drop=True)
    rec = rec.assign(max_tokens=rec["max_tokens"].fillna(rec["output"]).clip(lower=rec["output"]))
    ack = (rec["t_ack"] - rec["t_send"]).clip(lower=0)
    ack = ack.fillna(ack.median() if ack.notna().any() else 0.0).to_numpy()
    prompt, output, max_tok, osl = (rec[c].to_numpy() for c in ("prompt", "output", "max_tokens", "osl"))
    pid = rec["prompt_id"].to_numpy() if "prompt_id" in rec else [None] * len(rec)
    n = len(rec)

    def make(k: int, t_send: float, t_arrive: float | None = None) -> Request:
        j = k % n
        out = int(output[j])
        o = osl[j]
        return Request(rid=rid0 + k, t_send=t_send, t_arrive=t_send + ack[j] if t_arrive is None else t_arrive,
                       prompt=int(prompt[j]), output=out, max_tokens=int(max_tok[j]),
                       osl=int(o) if o is not None and o == o else out, phase=ph.name,
                       prompt_id=pid[j] if isinstance(pid[j], str) else None)  # fmt: skip

    if ph.mode == "closed":
        users = ph.concurrency or 1
        first = rec["t_send"].iloc[:users].tolist()
        t_stop = float(rec["t_credit"].min()) + (ph.duration_s or math.inf)
        return ClosedLoop(first, make, _closed_loop_turnaround(rec, users), t_stop)
    return OpenLoop([make(k, float(rec["t_send"].iloc[k]), float(rec["t_send"].iloc[k] + ack[k]))
                     for k in range(n)])  # fmt: skip


def simulate_run(phases: list[Phase], limits: dict[str, Any], cap: Capacity, *,
                 async_scheduling: bool = True, delta_out_ms: float = DELTA_OUT_MS,
                 step_gap_ms: float = 0.0, admit=None) -> tuple[pd.DataFrame, Engine, dict]:  # fmt: skip
    """Replay a run's phases back to back through one engine, so the KV cache (and the
    prompts cached in it) carries over between phases as it did in the run.
    Returns per-request rows, the engine, and each phase's slice of the step log."""
    cfg = EngineConfig(kv_blocks=limits["kv_blocks"], block_size=limits["block_size"],
                       max_num_seqs=limits["max_num_seqs"], token_budget=limits["token_budget"],
                       async_scheduling=async_scheduling, step_gap_ms=step_gap_ms,
                       delta_out_ms=delta_out_ms)  # fmt: skip
    eng = Engine(cfg, cap, admit)
    slices: dict[str, tuple[int, int]] = {}
    rid0 = 0
    for ph in phases:
        if ph.req.empty:
            continue
        a = len(eng.step_log)
        eng.run(phase_source(ph, rid0))
        slices[ph.name] = (a, len(eng.step_log))
        rid0 += 10 * len(ph.req) + 1000
    return pd.DataFrame(request_rows(eng.finished + eng.rejected, delta_out_ms)), eng, slices


# ---------- metrics ----------


def phase_metrics(df: pd.DataFrame, measured: bool) -> dict[str, Any]:
    """Per-phase summary. Failed requests (errors, rejections) count against attainment."""
    if df.empty:
        return {"n": 0}
    failed = df["error"] if measured else df["rejected"]
    ok = df[~failed]
    out: dict[str, Any] = {"n": int(len(df)), "failed": int(failed.sum())}
    for c in ("ttft_ms", "tpot_ms", "latency_ms"):
        v = ok[c].dropna()
        if len(v):
            out[c] = {"mean": float(v.mean()), "p50": float(v.quantile(0.5)), "p90": float(v.quantile(0.9)),
                      "p99": float(v.quantile(0.99))}  # fmt: skip
    for name, (ttft, tpot) in SLOS.items():
        good = (ok["ttft_ms"] <= ttft) & (ok["tpot_ms"].fillna(0) <= tpot)
        out[f"attain_{name}"] = float(good.sum() / len(df))
    span = df["t_send"].max() - df["t_send"].min()
    out["sent_per_s"] = float((len(df) - 1) / span) if span > 0 else math.nan
    return out


def compare_run(run: Path, ref: dict[str, Any], variants: dict[str, dict[str, Any]] = VARIANTS,
                bin_s: float = 1.0) -> dict[str, Any]:  # fmt: skip
    limits = engine_limits(run)
    beta = ref["beta_ms"]
    steps = load_steps(run)
    tr = capacity_traces(steps, beta, bin_s)
    phases = [ph for ph in load_phases(run) if not ph.req.empty]
    res: dict[str, Any] = {"run": run.name, "limits": limits, "phases": {},
                           "stalls": [[round(a - float(tr["t"].iloc[0]), 2), round(b, 1), c]
                                      for a, b, c in tr.attrs.get("stalls", [])],
                           "largest_step_tokens": int((steps["prefill_tokens"]
                                                       + steps.get("decode_tokens", 0)).max())}  # fmt: skip
    sims = {}
    for vname, v in variants.items():
        cap = make_capacity(tr, beta, v, bin_s)
        sims[vname] = simulate_run(phases, limits, cap, async_scheduling=v["async_scheduling"])
        res.setdefault("stalls_replayed", {})[vname] = cap.stalls_used
    for ph in phases:
        meas = ph.req[ph.req["profiling"]]
        entry = {"mode": ph.mode, "concurrency": ph.concurrency, "rate": ph.rate,
                 "measured": phase_metrics(meas, measured=True), "sim": {}}  # fmt: skip
        if ph.t_load_start is not None:
            w = steps[(steps["t_wall"] >= ph.t_load_start) & (steps["t_wall"] <= ph.t_load_end)]
            if len(w):
                entry["measured"].update({
                    "steps": int(len(w)), "mean_running": float(w["num_running_reqs"].mean()),
                    "mean_kv_used_frac": float(w["kv_cache_usage"].mean()),
                    "prefill_tokens": int(w["prefill_tokens"].sum()),
                    "preempted_steps": int((w["num_preempted_reqs"].fillna(0) > 0).sum())})  # fmt: skip
        for vname, (df, eng, slices) in sims.items():
            m = phase_metrics(df[df["phase"] == ph.name], measured=False)
            a, b = slices.get(ph.name, (0, 0))
            if b > a:
                sl = np.array(eng.step_log[a:b])
                m.update({"steps": int(b - a), "mean_running": float(sl[:, 6].mean()),
                          "mean_kv_used_frac": float(sl[:, 8].mean() / limits["kv_blocks"]),
                          "prefill_tokens": int(sl[:, 2].sum())})  # fmt: skip
            sub = df[df["phase"] == ph.name]
            m["preemptions"] = int(sub["preemptions"].sum()) if len(sub) else 0
            entry["sim"][vname] = m
        res["phases"][ph.name] = entry
    logged = [int(m) for m in re.findall(r"Preemptions: (\d+)", (run / "vllm.log").read_text(errors="replace"))]
    res["preemptions_logged"] = sum(logged) if (run / "vllm.log").exists() else None
    res["preemptions_sim"] = int(sims["full"][1].n_preemptions)
    windows = _disturbance_windows(run)
    if windows:
        res["disturbance"] = {"on_windows_s": [[round(a - windows["t0"], 1), round(b - windows["t0"], 1)]
                                                for a, b in windows["on"]]}  # fmt: skip
        meas = pd.concat([ph.req[ph.req["profiling"]] for ph in phases])
        for name, df in [("measured", meas)] + [(v, sims[v][0]) for v in sims]:
            lab = _label_windows(df["t_send"].to_numpy(), windows)
            g = {k: df[lab == k] for k in ("off", "on")}
            res["disturbance"][name] = {
                k: {"n": int(len(d)), "ttft_mean_ms": float(d["ttft_ms"].mean()),
                    "tpot_mean_ms": float(d["tpot_ms"].mean())} for k, d in g.items()}  # fmt: skip
            res["disturbance"][name]["on_minus_off"] = {
                m: res["disturbance"][name]["on"][m] - res["disturbance"][name]["off"][m]
                for m in ("ttft_mean_ms", "tpot_mean_ms")}  # fmt: skip
    return res


def _disturbance_windows(run: Path) -> dict[str, Any] | None:
    recs = read_jsonl(run / "disturbance.jsonl")
    hdr = next((r for r in recs if r.get("type") == "header"), None)
    if not hdr or not hdr.get("schedule"):
        return None
    t0 = hdr.get("t_wall_start")
    ends = [r.get("t_wall") for r in recs if r.get("type") == "end" and r.get("t_wall")]
    t_end = ends[-1] if ends else math.inf
    on = [(t0 + a, min(t0 + b, t_end)) for a, b in hdr["schedule"] if t0 + a < t_end]
    return {"t0": t0, "t_end": t_end, "on": on}


def _label_windows(t: np.ndarray, w: dict[str, Any], edge_s: float = 5.0) -> np.ndarray:
    """on / off by send time; requests within edge_s of a switch, before the first
    edge_s or after the disturbance ended are 'excluded'."""
    lab = np.full(len(t), "off", dtype=object)
    for a, b in w["on"]:
        lab[(t >= a) & (t < b)] = "on"
    for a, b in w["on"]:
        for e in (a, b):
            lab[np.abs(t - e) < edge_s] = "excluded"
    lab[(t < w["t0"] + edge_s) | (t >= w["t_end"])] = "excluded"
    return lab


# ---------- report ----------

KEYS = [("ttft_ms", "p50"), ("ttft_ms", "p90"), ("tpot_ms", "p50"), ("tpot_ms", "p90"),
        ("attain_server", None), ("attain_interactive", None), ("n", None)]  # fmt: skip


def _get(m: dict, k: str, q: str | None) -> float:
    v = m.get(k)
    if q is not None:
        v = (v or {}).get(q)
    return math.nan if v is None else float(v)


def summarise(results: list[dict[str, Any]], variant: str = "full") -> pd.DataFrame:
    """One row per (phase, metric): measured per run, the spread across runs, and the
    simulated error per run, judged against that spread."""
    rows = []
    names = sorted({p for r in results for p in r["phases"]}, key=lambda x: x)
    for ph in names:
        rs = [r for r in results if ph in r["phases"]]
        for k, q in KEYS:
            meas = [_get(r["phases"][ph]["measured"], k, q) for r in rs]
            sim = [_get(r["phases"][ph]["sim"][variant], k, q) for r in rs]
            err = [s - m for s, m in zip(sim, meas, strict=True)]
            spread = float(np.nanmax(meas) - np.nanmin(meas)) if len(rs) > 1 else math.nan
            rows.append({"phase": ph, "metric": k + (f"_{q}" if q else ""), "runs": len(rs),
                         "measured": meas, "simulated": sim,
                         "max_abs_error": float(np.nanmax(np.abs(err))) if err else math.nan,
                         "spread": spread,
                         "within_spread": bool(np.nanmax(np.abs(err)) <= spread) if len(rs) > 1 else None})  # fmt: skip
    return pd.DataFrame(rows)


def render(results: list[dict[str, Any]]) -> str:
    lines = ["# Simulator validation (protocol §6)", "",
             "Runs: " + ", ".join(r["run"] for r in results), "",
             "Each metric is judged against the spread (max - min) of the measured value across "
             "the runs that have the phase; `within` means the largest simulated error on any run "
             "is no larger than that spread. A phase seen in only one run has no spread: it is "
             "listed (within = None) but not counted in the summary.", "",
             "## Summary by variant", "",
             "| variant | attainment within spread | max attainment error | TTFT/TPOT percentiles within | completed requests within |",
             "| --- | --- | --- | --- | --- |"]  # fmt: skip
    for v in VARIANTS:
        t = summarise(results, v)
        t = t[t["runs"] >= 2]  # a phase seen in one run has no spread to judge against
        att = t[t["metric"].str.startswith("attain")]
        lat = t[t["metric"].str.contains("ttft|tpot")]
        n = t[t["metric"] == "n"]
        lines.append(f"| {v} | {int(att['within_spread'].sum())}/{len(att)} | {att['max_abs_error'].max():.3f} | "
                     f"{int(lat['within_spread'].sum())}/{len(lat)} | {int(n['within_spread'].sum())}/{len(n)} |")  # fmt: skip

    def f(xs):
        return ", ".join("nan" if x != x else (f"{x:.3f}" if abs(x) < 10 else f"{x:.0f}") for x in xs)

    def table(tab: pd.DataFrame) -> list[str]:
        out = ["| phase | metric | measured (per run) | simulated (per run) | max abs error | spread | within |",
               "| --- | --- | --- | --- | --- | --- | --- |"]  # fmt: skip
        for _, r in tab.iterrows():
            out.append(f"| {r['phase']} | {r['metric']} | {f(r['measured'])} | {f(r['simulated'])} | "
                       f"{r['max_abs_error']:.3g} | {r['spread']:.3g} | {r['within_spread']} |")  # fmt: skip
        return out

    lines += ["", "## Full model, per phase", ""] + table(summarise(results, "full"))
    for v in VARIANTS:
        if v == "full":
            continue
        tab = summarise(results, v)
        lines += ["", f"## Ablation `{v}`: metrics outside the spread", ""]
        bad = tab[tab["within_spread"] == False]  # noqa: E712
        lines += table(bad) if len(bad) else ["none"]
    for r in results:
        d = r.get("disturbance")
        if not d:
            continue
        lines += ["", f"## Disturbance windows, {r['run']}", "",
                  "Mean TTFT and TPOT of requests sent in ON and OFF windows (5 s around each switch "
                  "excluded); the simulator must reproduce the difference through s_dec(t), s_pf(t).", "",
                  "| source | n off | n on | TTFT off | TTFT on | TTFT on-off | TPOT off | TPOT on | TPOT on-off |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]  # fmt: skip
        for name, x in d.items():
            if name == "on_windows_s":
                continue
            lines.append(f"| {name} | {x['off']['n']} | {x['on']['n']} | {x['off']['ttft_mean_ms']:.1f} | "
                         f"{x['on']['ttft_mean_ms']:.1f} | {x['on_minus_off']['ttft_mean_ms']:+.2f} | "
                         f"{x['off']['tpot_mean_ms']:.2f} | {x['on']['tpot_mean_ms']:.2f} | "
                         f"{x['on_minus_off']['tpot_mean_ms']:+.3f} |")  # fmt: skip
    lines += ["", "## Engine checks per run", ""]
    for r in results:
        lines.append(f"- {r['run']}: KV {r['limits']['kv_blocks']} blocks of {r['limits']['block_size']}, "
                     f"largest step {r['largest_step_tokens']} tokens (budget {r['limits']['token_budget']}), "
                     f"stalls replayed {len(r['stalls'])}: {r['stalls']}")  # fmt: skip
        for ph, e in r["phases"].items():
            m, sm = e["measured"], e["sim"]["full"]
            if "prefill_tokens" in m and "prefill_tokens" in sm:
                lines.append(f"  - {ph}: prefill tokens computed measured {m['prefill_tokens']}, simulated "
                             f"{sm['prefill_tokens']}; mean running {m.get('mean_running', float('nan')):.1f} vs "
                             f"{sm.get('mean_running', float('nan')):.1f}; KV used {m.get('mean_kv_used_frac', float('nan')):.3f} vs "
                             f"{sm.get('mean_kv_used_frac', float('nan')):.3f}; simulated preemptions {sm.get('preemptions')}")  # fmt: skip
        if r.get("preemptions_logged") is not None:
            lines.append(f"  - preemptions: vLLM logged {r['preemptions_logged']}, simulated {r['preemptions_sim']}")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="capdrift-sim", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", help="replay runs with FCFS and compare with the measurements")
    v.add_argument("runs", nargs="+", type=Path)
    v.add_argument("--reference", type=Path, required=True, help="calibration run or calibration.json")
    v.add_argument("--bin-s", type=float, default=1.0)
    v.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    ref = load_reference(a.reference)
    results = [compare_run(r, ref, VARIANTS, a.bin_s) for r in a.runs]
    text = render(results)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "results.json").write_text(json.dumps(results, indent=1, default=float))
        (a.out / "report.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
