"""E1 pilot: how much would knowing capacity in advance help an SLO-aware scheduler?

The simulator (LOG L024) serves the E0c workload with the same SLO-aware admission
policy given capacity information of different kinds (sim/policy.py):

  fcfs      vLLM's scheduler (no admission control), for reference;
  model     the policy with the static cost model;
  reactive  the policy with the EMA-corrected cost model (the baseline to beat);
  nowcast   the policy with the true capacity at each decision, held constant
            (a reactive estimator without lag: not a realisable baseline, a bound
            on what better reactive estimation could gain);
  oracle    the policy with the true future capacity trace (the information oracle).

Capacity traces (per 1 s bin, s_dec for the memory-bound part of a step, s_pf for
the compute-bound part):

  flat          s = 1: a control. All information variants should tie.
  telegraph_T   s_dec switching between 1.0 and 1.2 at random, mean dwell T seconds:
                the size of the memory-clock switches seen in the E0 runs (L023).
  <run>         s_dec measured in an E0 run. s_pf is set to 1, because the measured
                s_pf below 1 in decode phases is the cost model's misfit for small
                chunks (their per-token cost is lower), not capacity. For the CPU
                coupling run, s_pf is 1.198 while the CPU load is on (L021).

This is a pilot: the arrivals are synthetic and the traces were measured under
other workloads, so the traces are treated as external (protocol §6). The gate
evaluation (protocol §7) replays E0c runs, with their own arrivals and traces.

Loads are fractions of the trace's own saturation throughput, the completion rate
of FCFS under overload. Hyperparameters (margin, KV reservation, EMA time constant)
are chosen per scenario for each variant on one arrival seed and evaluated on
others, so every variant gets its best setting."""

from __future__ import annotations

import argparse
import json
import math
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from capdrift.analysis.e0 import load_reference, load_steps
from capdrift.sim.engine import Capacity, Engine, EngineConfig, OpenLoop, Request, request_rows
from capdrift.sim.policy import (
    ModelCapacity,
    NowcastCapacity,
    OracleCapacity,
    PackServeCapacity,
    ReactiveCapacity,
    ScalarReactiveCapacity,
    SLOPolicy,
)
from capdrift.sim.replay import SLOS, _disturbance_windows, capacity_traces

# E0c engine and workload (configs/e0/05_near_saturation.yaml)
KV_BLOCKS = 384  # --kv-cache-memory 3 GiB = 24,576 tokens
TEMPLATE_TOKENS = 35  # chat template tokens vLLM adds to each synthetic prompt (L024)
ACK_S = 0.003  # send -> the request reaches the scheduler, at moderate load (L024)
N_ENTRIES = 100  # AIPerf samples prompts from 100 dataset entries, so prompts repeat
CPU_ON_PF = 1.198  # prefill slowdown with the CPU load on (L021)
WARMUP_S = 20.0  # requests sent in the first and last 20 s are not scored

MARGINS = (-0.1, 0.0, 0.1, 0.2)  # targets = SLO x (1 - margin)
DEFAULT_VARIANTS = ("fcfs", "model", "reactive", "nowcast", "oracle")
VARIANT_ORDER = ("fcfs", "model", "reactive", "reactive_scalar", "packserve", "nowcast", "oracle")
RIVALS = ("reactive_scalar", "packserve")  # single-factor estimators the two-factor one is compared with
REFERENCE_ONLY = ("nowcast", "oracle")  # not realisable: never the best baseline
GRID = {
    "fcfs": [{}],
    "model": [{"margin": m, "kv_reserve": k} for m in MARGINS for k in (False, True)],
    "reactive": [{"margin": m, "kv_reserve": k, "tau_s": tau}
                 for m in MARGINS for k in (False, True) for tau in (0.25, 1.0, 4.0)],
    "reactive_scalar": [{"margin": m, "kv_reserve": k, "tau_s": tau}
                        for m in MARGINS for k in (False, True) for tau in (0.25, 1.0, 4.0)],
    "packserve": [{"margin": m, "kv_reserve": k, "weight": w}  # PackServe uses weight 0.02
                  for m in MARGINS for k in (False, True) for w in (0.02, 0.1, 0.3)],
    "nowcast": [{"margin": m, "kv_reserve": k} for m in MARGINS for k in (False, True)],
    "oracle": [{"margin": m, "kv_reserve": k} for m in MARGINS for k in (False, True)],
}  # fmt: skip


@dataclass
class Trace:
    name: str
    s_dec: np.ndarray
    s_pf: np.ndarray
    bin_s: float = 1.0

    @property
    def duration(self) -> float:
        return len(self.s_dec) * self.bin_s

    def capacity(self, beta: dict[str, float]) -> Capacity:
        return Capacity(beta, 0.0, self.bin_s, self.s_dec, self.s_pf)


# ---------- traces ----------


def flat_trace(duration_s: float) -> Trace:
    n = int(duration_s)
    return Trace("flat", np.ones(n), np.ones(n))


def telegraph_trace(mean_dwell_s: float, duration_s: float, seed: int, lo: float = 1.0,
                    hi: float = 1.2) -> Trace:  # fmt: skip
    rng = np.random.default_rng(seed)
    n = int(duration_s)
    s = np.empty(n)
    state, i = rng.integers(2), 0
    while i < n:
        d = max(1, int(round(rng.exponential(mean_dwell_s))))
        s[i : i + d] = hi if state else lo
        i += d
        state ^= 1
    return Trace(f"telegraph_{mean_dwell_s:g}s", s, np.ones(n))


def independent_trace(mean_dwell_s: float, duration_s: float, seed: int, hi_dec: float = 1.2,
                      hi_pf: float = 1.2) -> Trace:  # fmt: skip
    """s_dec and s_pf switch independently (two telegraph processes): the case a single
    capacity factor cannot represent."""
    d = telegraph_trace(mean_dwell_s, duration_s, seed, 1.0, hi_dec).s_dec
    p = telegraph_trace(mean_dwell_s, duration_s, seed + 1000, 1.0, hi_pf).s_dec
    return Trace(f"independent_{mean_dwell_s:g}s", d, p)


def measured_trace(run: Path, beta: dict[str, float]) -> Trace:
    tr = capacity_traces(load_steps(run), beta, 1.0)
    s_dec = tr["s_dec"].to_numpy(float)
    s_pf = np.ones(len(s_dec))
    w = _disturbance_windows(run)
    if w:
        t = tr["t"].to_numpy(float)
        for a, b in w["on"]:
            s_pf[(t >= a) & (t < b)] = CPU_ON_PF
    name = run.name.split("_", 1)[1] if "_" in run.name else run.name
    return Trace(name, s_dec, s_pf)


# ---------- workload ----------


def workload(rate: float, duration_s: float, seed: int) -> list[Request]:
    """Poisson arrivals over [0, duration); each request is one of N_ENTRIES dataset
    entries: prompt ~ N(1024, 512), max_tokens ~ N(256, 128), as AIPerf generates
    them in E0c. Outputs run to max_tokens (calibration: median 256 of 256)."""
    rng = np.random.default_rng(seed)
    prompt = np.clip(np.round(rng.normal(1024, 512, N_ENTRIES)), 1, 6000).astype(int) + TEMPLATE_TOKENS
    out = np.clip(np.round(rng.normal(256, 128, N_ENTRIES)), 1, 2000).astype(int)
    reqs, t, k = [], 0.0, 0
    while True:
        t += rng.exponential(1.0 / rate)
        if t >= duration_s:
            break
        j = int(rng.integers(N_ENTRIES))
        reqs.append(Request(rid=k, t_send=t, t_arrive=t + ACK_S, prompt=int(prompt[j]),
                            output=int(out[j]), max_tokens=int(out[j]), osl=int(out[j]),
                            prompt_id=f"e{j}"))  # fmt: skip
        k += 1
    return reqs


# ---------- one simulation ----------


def make_info(variant: str, params: dict[str, Any], beta: dict[str, float], cap: Capacity) -> ModelCapacity:
    """The capacity information a policy variant gets (policy.py)."""
    return {"model": lambda: ModelCapacity(),
            "reactive": lambda: ReactiveCapacity(beta, params.get("tau_s", 1.0)),
            "reactive_scalar": lambda: ScalarReactiveCapacity(beta, params.get("tau_s", 1.0)),
            "packserve": lambda: PackServeCapacity(beta, params.get("weight", 0.02)),
            "nowcast": lambda: NowcastCapacity(cap),
            "oracle": lambda: OracleCapacity(cap)}[variant]()  # fmt: skip


def attach_policy(eng: Engine, cap: Capacity, beta: dict[str, float], variant: str, params: dict[str, Any],
                  slo: str) -> SLOPolicy | None:  # fmt: skip
    """Attach the variant's SLO policy to the engine (none for fcfs: stock vLLM)."""
    if variant == "fcfs":
        return None
    ttft, tpot = SLOS[slo]
    pol = SLOPolicy(beta, ttft, tpot, make_info(variant, params, beta, cap), params.get("margin", 0.0),
                    params.get("kv_reserve", False))  # fmt: skip
    pol.attach(eng)
    return pol


def simulate(trace: Trace, beta: dict[str, float], reqs: list[Request], variant: str,
             params: dict[str, Any], slo: str) -> tuple[pd.DataFrame, dict[str, Any]]:  # fmt: skip
    cap = trace.capacity(beta)
    eng = Engine(EngineConfig(kv_blocks=KV_BLOCKS), cap)
    pol = attach_policy(eng, cap, beta, variant, params, slo)
    eng.run(OpenLoop(reqs))
    df = pd.DataFrame(request_rows(eng.finished + eng.rejected, eng.cfg.delta_out_ms))
    extra = {"preemptions": eng.n_preemptions, "steps": len(eng.step_log),
             "decisions": dict(pol.decisions) if pol else {}}  # fmt: skip
    return df, extra


def score(df: pd.DataFrame, slo: str, t_lo: float, t_hi: float) -> dict[str, float]:
    """Attainment over the requests sent in [t_lo, t_hi): met SLO / sent, so rejected
    and unfinished requests count as failures."""
    d = df[(df["t_send"] >= t_lo) & (df["t_send"] < t_hi)]
    ttft, tpot = SLOS[slo]
    ok = ~d["rejected"] & (d["ttft_ms"] <= ttft) & (d["tpot_ms"].fillna(0) <= tpot)
    served = d[~d["rejected"]]
    return {"n": int(len(d)), "attain": float(ok.mean()) if len(d) else math.nan,
            "goodput_per_s": float(ok.sum() / (t_hi - t_lo)),
            "rejected": float(d["rejected"].mean()) if len(d) else math.nan,
            "ttft_p90": float(served["ttft_ms"].quantile(0.9)) if len(served) else math.nan,
            "tpot_p90": float(served["tpot_ms"].quantile(0.9)) if len(served) else math.nan}  # fmt: skip


def saturation(trace: Trace, beta: dict[str, float], seed: int = 0, overload: float = 4.0) -> float:
    """Completion rate of FCFS under overload: requests finished per second in the
    scored window."""
    reqs = workload(overload, trace.duration, seed)
    df, _ = simulate(trace, beta, reqs, "fcfs", {}, "server")
    lo, hi = WARMUP_S, trace.duration - WARMUP_S
    done = df[~df["rejected"]]
    t_done = done["t_send"] + done["latency_ms"] / 1000.0
    return float(((t_done >= lo) & (t_done < hi)).sum() / (hi - lo))


def _job(args: tuple) -> dict[str, Any]:
    trace, beta, load, rate, seed, slo, variant, params, slo_defs = args
    SLOS.update(slo_defs)  # worker processes may not share the parent's extra SLOs
    reqs = workload(rate, trace.duration, seed)
    df, extra = simulate(trace, beta, reqs, variant, params, slo)
    res = score(df, slo, WARMUP_S, trace.duration - WARMUP_S)
    return {"trace": trace.name, "load": load, "rate": rate, "seed": seed, "slo": slo,
            "variant": variant, "params": json.dumps(params, sort_keys=True), **res, **extra}  # fmt: skip


def run_pilot(traces: list[Trace], beta: dict[str, float], loads: list[float], slos: list[str],
              tune_seeds: list[int], eval_seeds: list[int], workers: int = 4,
              variants: tuple[str, ...] = DEFAULT_VARIANTS) -> pd.DataFrame:  # fmt: skip
    t_start = time.time()
    defs = {name: SLOS[name] for name in slos}
    with ProcessPoolExecutor(workers) as ex:
        sat = dict(zip([tr.name for tr in traces], ex.map(saturation, traces, [beta] * len(traces)), strict=True))
        print(f"saturation (req/s): {sat}  [{time.time() - t_start:.0f} s]", flush=True)
        jobs = [(tr, beta, ld, ld * sat[tr.name], s, slo, v, p, defs)
                for tr in traces for ld in loads for slo in slos for s in tune_seeds
                for v in variants for p in GRID[v]]  # fmt: skip
        tune = pd.DataFrame(list(ex.map(_job, jobs, chunksize=4)))
        print(f"tuning: {len(jobs)} simulations [{time.time() - t_start:.0f} s]", flush=True)
        best = (tune.groupby(["trace", "load", "slo", "variant", "params"])["attain"].mean()
                .reset_index().sort_values("attain", ascending=False)
                .drop_duplicates(["trace", "load", "slo", "variant"]))  # fmt: skip
        jobs = [(tr, beta, ld, ld * sat[tr.name], s, slo, b.variant, json.loads(b.params), defs)
                for tr in traces for ld in loads for slo in slos for s in eval_seeds
                for b in best[(best.trace == tr.name) & (best.load == ld) & (best.slo == slo)].itertuples()]  # fmt: skip
        ev = pd.DataFrame(list(ex.map(_job, jobs, chunksize=2)))
        print(f"evaluation: {len(jobs)} simulations [{time.time() - t_start:.0f} s]", flush=True)
    ev["saturation"] = ev["trace"].map(sat)
    tune["phase"], ev["phase"] = "tune", "eval"
    return pd.concat([tune, ev], ignore_index=True)


# ---------- report ----------


def summarise(res: pd.DataFrame) -> pd.DataFrame:
    """Per scenario: each variant's mean attainment on the evaluation seeds, and the
    oracle's gain over the best non-oracle variant, paired by seed."""
    ev = res[res["phase"] == "eval"]
    rows = []
    for (tr, ld, slo), g in ev.groupby(["trace", "load", "slo"], sort=False):
        piv = g.pivot_table(index="seed", columns="variant", values="attain")
        base = [v for v in piv.columns if v not in REFERENCE_ONLY]
        best_base = piv[base].mean().idxmax()
        gain = piv["oracle"] - piv[best_base] if "oracle" in piv else piv[best_base] * math.nan
        row = {"trace": tr, "load": ld, "slo": slo, "rate": float(g["rate"].iloc[0])}
        for v in piv.columns:
            row[v] = float(piv[v].mean())
            row[f"{v}_params"] = g[g["variant"] == v]["params"].iloc[0]
        for v in RIVALS:  # the two-factor estimator against single-factor rivals, paired by seed
            if "reactive" in piv and v in piv:
                d = piv["reactive"] - piv[v]
                row.update({f"two_factor_vs_{v}": float(d.mean()), f"two_factor_vs_{v}_min": float(d.min()),
                            f"two_factor_vs_{v}_max": float(d.max())})  # fmt: skip
        if "nowcast" in piv:  # share of the oracle's gain that needs a forecast, not a better nowcast
            row["forecast_gain"] = float((piv["oracle"] - piv["nowcast"]).mean())
            row["nowcast_gain"] = float((piv["nowcast"] - piv[best_base]).mean())
        row.update({"best_baseline": best_base, "oracle_gain": float(gain.mean()),
                    "gain_min": float(gain.min()), "gain_max": float(gain.max()),
                    "seed_sd_best_baseline": float(piv[best_base].std(ddof=1)) if len(piv) > 1 else math.nan})  # fmt: skip
        rows.append(row)
    return pd.DataFrame(rows)


def _f(x: Any, fmt: str = ".3f") -> str:
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else format(x, fmt)


def render(summary: pd.DataFrame, sat: dict[str, float], meta: dict[str, Any]) -> str:
    out = ["# E1: information oracle against reactive scheduling (simulated)", ""]
    out.append(f"Settings: {json.dumps(meta)}")
    out.append("")
    out.append("Saturation throughput per trace (FCFS under overload, req/s): "
               + ", ".join(f"{k} {v:.2f}" for k, v in sat.items()))  # fmt: skip
    out.append("")
    vs = [v for v in VARIANT_ORDER if v in summary.columns]
    real = [v for v in vs if v not in REFERENCE_ONLY]
    rivals = [v for v in RIVALS if f"two_factor_vs_{v}" in summary.columns]
    has_fc = "forecast_gain" in summary.columns
    for slo in summary["slo"].unique():
        ttft, tpot = SLOS[slo]
        out.append(f"## SLO {slo} (TTFT <= {ttft:g} ms, TPOT <= {tpot:g} ms)")
        out.append("")
        out.append("Attainment (met SLO / sent, rejections count as failures), mean over the evaluation "
                   f"seeds. Gain: oracle minus the best of {', '.join(real)}, paired by seed "
                   "(min to max over seeds).")  # fmt: skip
        out.append("")
        cols = ["trace", "load", "rate", *vs, "best baseline", "oracle gain", "gain range"]
        cols += ["of which forecast"] if has_fc else []
        out.append("| " + " | ".join(cols) + " |")
        out.append("|" + "---|" * len(cols))
        for r in summary[summary["slo"] == slo].to_dict("records"):
            cells = [r["trace"], f"{r['load']:.2f}", f"{r['rate']:.2f}", *[_f(r.get(v)) for v in vs],
                     r["best_baseline"], _f(r["oracle_gain"], "+.3f"),
                     f"{_f(r['gain_min'], '+.3f')} to {_f(r['gain_max'], '+.3f')}"]  # fmt: skip
            cells += [_f(r.get("forecast_gain"), "+.3f")] if has_fc else []
            out.append("| " + " | ".join(cells) + " |")
        out.append("")
        if rivals:
            out.append("Two-factor estimator (reactive) minus each single-factor rival, paired by seed "
                       "(mean, min to max):")  # fmt: skip
            out.append("")
            out.append("| trace | load | " + " | ".join(f"vs {v}" for v in rivals) + " |")
            out.append("|---|---|" + "---|" * len(rivals))
            for r in summary[summary["slo"] == slo].to_dict("records"):
                cells = [f"{_f(r[f'two_factor_vs_{v}'], '+.3f')} ({_f(r[f'two_factor_vs_{v}_min'], '+.3f')} to "
                         f"{_f(r[f'two_factor_vs_{v}_max'], '+.3f')})" for v in rivals]  # fmt: skip
                out.append(f"| {r['trace']} | {r['load']:.2f} | " + " | ".join(cells) + " |")
            out.append("")
    out.append("## Chosen settings (on the tuning seed)")
    out.append("")
    ps = [v for v in vs if v != "fcfs"]
    out.append("| trace | load | slo | " + " | ".join(ps) + " |")
    out.append("|---|---|---|" + "---|" * len(ps))
    for r in summary.to_dict("records"):
        out.append(f"| {r['trace']} | {r['load']:.2f} | {r['slo']} | "
                   + " | ".join(str(r.get(f"{v}_params", "–")) for v in ps) + " |")  # fmt: skip
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="capdrift-e1", description=__doc__.splitlines()[0])
    ap.add_argument("--reference", type=Path, required=True, help="calibration run or calibration.json")
    ap.add_argument("--runs", type=Path, nargs="*", default=[], help="E0 runs whose s_dec traces to replay")
    ap.add_argument("--telegraph", type=float, nargs="*", default=[5.0, 20.0, 60.0], help="mean dwell times (s)")
    ap.add_argument("--duration", type=float, default=600.0, help="length of flat and telegraph traces (s)")
    ap.add_argument("--loads", type=float, nargs="*", default=[0.3, 0.5, 0.7, 0.85, 0.95, 1.05])
    ap.add_argument("--slos", nargs="*", default=["server", "interactive"])
    ap.add_argument("--slo", action="append", default=[], metavar="NAME:TTFT_MS:TPOT_MS",
                    help="define an extra SLO (repeatable), e.g. tpot35:500:35; list it in --slos")
    ap.add_argument("--independent", type=float, nargs="*", default=[],
                    help="mean dwell times (s) of traces whose s_dec and s_pf switch independently")
    ap.add_argument("--variants", nargs="*", default=list(DEFAULT_VARIANTS), choices=list(VARIANT_ORDER))
    ap.add_argument("--no-flat", action="store_true", help="leave out the flat control trace")
    ap.add_argument("--tune-seeds", type=int, nargs="*", default=[0])
    ap.add_argument("--eval-seeds", type=int, nargs="*", default=[1, 2, 3])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    for spec in a.slo:
        name, ttft, tpot = spec.split(":")
        SLOS[name] = (float(ttft), float(tpot))
    unknown = [x for x in a.slos if x not in SLOS]
    if unknown:
        ap.error(f"unknown SLO {unknown}: define it with --slo NAME:TTFT_MS:TPOT_MS")
    beta = load_reference(a.reference)["beta_ms"]
    traces = [] if a.no_flat else [flat_trace(a.duration)]
    traces += [telegraph_trace(T, a.duration, seed=7) for T in a.telegraph]
    traces += [independent_trace(T, a.duration, seed=7) for T in a.independent]
    traces += [measured_trace(r, beta) for r in a.runs]
    res = run_pilot(traces, beta, a.loads, a.slos, a.tune_seeds, a.eval_seeds, a.workers, tuple(a.variants))
    sat = res[res["phase"] == "eval"].groupby("trace", sort=False)["saturation"].first().to_dict()
    summary = summarise(res)
    meta = {"loads": a.loads, "tune_seeds": a.tune_seeds, "eval_seeds": a.eval_seeds, "kv_blocks": KV_BLOCKS,
            "variants": a.variants,
            "traces": {t.name: {"duration_s": t.duration, "s_dec_mean": round(float(t.s_dec.mean()), 3),
                                "s_pf_mean": round(float(t.s_pf.mean()), 3)} for t in traces}}  # fmt: skip
    text = render(summary, sat, meta)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        res.to_csv(a.out / "simulations.csv", index=False)
        summary.to_csv(a.out / "summary.csv", index=False)
        (a.out / "report.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
