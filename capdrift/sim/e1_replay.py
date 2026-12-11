"""E1 on recorded runs: every policy serves a real run's own arrivals on its own capacity.

The E1 pilot (LOG L025) served synthetic Poisson workloads on replayed capacity
traces. Here each run (meant for the E0c near-saturation runs, configs/e0/05) is
replayed as recorded: its requests (send times, prompt and output lengths, prompt
identity, ack delays; open-loop phases as sent, closed-loop phases as users) and
its own capacity traces s_dec(t), s_pf(t) with its one-off stalls (the simulator
validated in L024). Each scheduling variant of capdrift.sim.e1 serves them: fcfs
(vLLM as run), model, reactive (two-factor), reactive_scalar, packserve, nowcast,
oracle.

Hyperparameters (margin, KV reservation, EMA constants) are chosen per variant and
SLO by leave-one-run-out: on the other runs of the same label (repeats of one
config), else on all other runs given, else on the run itself (flagged in-sample).
The attainment the run actually measured is reported next to the simulated FCFS,
as a check of the replay. Requests sent in the first and last WARMUP_S of the
run's load are not scored."""

from __future__ import annotations

import argparse
import json
import math
import re
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from capdrift.analysis.e0 import load_reference, load_steps
from capdrift.sim.e1 import GRID, REFERENCE_ONLY, RIVALS, VARIANT_ORDER, WARMUP_S, _f, attach_policy, score
from capdrift.sim.engine import Capacity, Engine, EngineConfig, request_rows
from capdrift.sim.replay import SLOS, Phase, capacity_traces, engine_limits, load_phases, phase_source


@dataclass
class RunData:
    name: str
    label: str  # runs with the same label are repeats of one config
    phases: list[Phase]
    limits: dict[str, Any]
    t0: float
    s_dec: np.ndarray
    s_pf: np.ndarray
    stalls: list
    window: tuple[float, float]  # scored send times

    def capacity(self, beta: dict[str, float]) -> Capacity:
        return Capacity(beta, self.t0, 1.0, self.s_dec, self.s_pf, list(self.stalls))


def load_run(run: Path, beta: dict[str, float]) -> RunData:
    phases = [ph for ph in load_phases(run) if not ph.req.empty]
    tr = capacity_traces(load_steps(run), beta, 1.0)
    sends = pd.concat([ph.req["t_send"] for ph in phases])
    name = run.name.split("_", 1)[1] if "_" in run.name else run.name
    return RunData(name=name, label=re.sub(r"_r\d+$", "", name), phases=phases, limits=engine_limits(run),
                   t0=float(tr["t"].iloc[0]), s_dec=tr["s_dec"].to_numpy(float), s_pf=tr["s_pf"].to_numpy(float),
                   stalls=list(tr.attrs.get("stalls", [])),
                   window=(float(sends.min()) + WARMUP_S, float(sends.max()) - WARMUP_S))  # fmt: skip


def measured(rd: RunData, slo: str) -> float:
    """Attainment the run measured (AIPerf records; errors count as failures)."""
    rec = pd.concat([ph.req for ph in rd.phases])
    rec = rec[(rec["t_send"] >= rd.window[0]) & (rec["t_send"] < rd.window[1])]
    ttft, tpot = SLOS[slo]
    ok = ~rec["error"] & (rec["ttft_ms"] <= ttft) & (rec["tpot_ms"].fillna(0) <= tpot)
    return float(ok.mean()) if len(rec) else math.nan


def simulate_replay(rd: RunData, beta: dict[str, float], variant: str, params: dict[str, Any],
                    slo: str) -> pd.DataFrame:  # fmt: skip
    cap = rd.capacity(beta)
    lim = rd.limits
    eng = Engine(EngineConfig(kv_blocks=lim["kv_blocks"], block_size=lim["block_size"],
                              max_num_seqs=lim["max_num_seqs"], token_budget=lim["token_budget"]), cap)  # fmt: skip
    attach_policy(eng, cap, beta, variant, params, slo)
    rid0 = 0
    for ph in rd.phases:
        eng.run(phase_source(ph, rid0))
        rid0 += 10 * len(ph.req) + 1000
    return pd.DataFrame(request_rows(eng.finished + eng.rejected, eng.cfg.delta_out_ms))


def _job(args: tuple) -> dict[str, Any]:
    rd, beta, slo, variant, params, slo_defs = args
    SLOS.update(slo_defs)
    df = simulate_replay(rd, beta, variant, params, slo)
    return {"run": rd.name, "label": rd.label, "slo": slo, "variant": variant,
            "params": json.dumps(params, sort_keys=True), **score(df, slo, *rd.window)}  # fmt: skip


def run_all(runs: list[RunData], beta: dict[str, float], slos: list[str], variants: tuple[str, ...],
            workers: int) -> pd.DataFrame:  # fmt: skip
    defs = {s: SLOS[s] for s in slos}
    jobs = [(rd, beta, slo, v, p, defs) for rd in runs for slo in slos for v in variants for p in GRID[v]]
    t = time.time()
    with ProcessPoolExecutor(workers) as ex:
        res = pd.DataFrame(list(ex.map(_job, jobs, chunksize=2)))
    print(f"{len(jobs)} replays [{time.time() - t:.0f} s]", flush=True)
    return res


def loro(res: pd.DataFrame) -> pd.DataFrame:
    """Each run's attainment per variant with settings chosen on the other runs."""
    rows = []
    for (run, slo), g in res.groupby(["run", "slo"], sort=False):
        label = g["label"].iloc[0]
        same = res[(res["slo"] == slo) & (res["label"] == label) & (res["run"] != run)]
        other = res[(res["slo"] == slo) & (res["run"] != run)]
        pool, how = (same, "repeats") if len(same) else (other, "other runs") if len(other) else (g, "in-sample")
        for v, gv in g.groupby("variant", sort=False):
            pv = pool[pool["variant"] == v].groupby("params")["attain"].mean()
            best = pv.idxmax()
            r = gv[gv["params"] == best].iloc[0]
            rows.append({"run": run, "label": label, "slo": slo, "variant": v, "params": best, "tuned_on": how,
                         "attain": r["attain"], "goodput_per_s": r["goodput_per_s"], "rejected": r["rejected"],
                         "ttft_p90": r["ttft_p90"], "tpot_p90": r["tpot_p90"]})  # fmt: skip
    return pd.DataFrame(rows)


def summarise(ev: pd.DataFrame, runs: list[RunData]) -> pd.DataFrame:
    by = {rd.name: rd for rd in runs}
    rows = []
    for (run, slo), g in ev.groupby(["run", "slo"], sort=False):
        a = g.set_index("variant")["attain"]
        gp = g.set_index("variant")["goodput_per_s"]
        real = [v for v in a.index if v not in REFERENCE_ONLY]
        best = a[real].idxmax()
        row = {"run": run, "slo": slo, "tuned_on": g["tuned_on"].iloc[0], "measured": measured(by[run], slo),
               "closed_loop": any(ph.mode == "closed" for ph in by[run].phases),
               **{v: float(a[v]) for v in a.index}, **{f"{v}_goodput": float(gp[v]) for v in gp.index},
               "best_baseline": best}  # fmt: skip
        if "oracle" in a:
            row["oracle_gain"] = float(a["oracle"] - a[best])
        if "nowcast" in a and "oracle" in a:
            row["forecast_gain"] = float(a["oracle"] - a["nowcast"])
        for v in RIVALS:
            if "reactive" in a and v in a:
                row[f"two_factor_vs_{v}"] = float(a["reactive"] - a[v])
        rows.append(row)
    return pd.DataFrame(rows)


def render(summary: pd.DataFrame, meta: dict[str, Any]) -> str:
    out = ["# E1 on recorded runs (replayed arrivals and capacity)", "", f"Settings: {json.dumps(meta)}", ""]
    vs = [v for v in VARIANT_ORDER if v in summary.columns]
    extra = [c for c in ("oracle_gain", "forecast_gain", *[f"two_factor_vs_{v}" for v in RIVALS]) if c in summary]
    for slo in summary["slo"].unique():
        ttft, tpot = SLOS[slo]
        out.append(f"## SLO {slo} (TTFT <= {ttft:g} ms, TPOT <= {tpot:g} ms)")
        out.append("")
        out.append("Attainment over the scored window (rejections count as failures). `measured`: what the run "
                   "itself achieved under vLLM's FCFS, against the simulated `fcfs`.")  # fmt: skip
        out.append("")
        cols = ["run", "tuned on", "measured", *vs, "best baseline", *extra]
        out.append("| " + " | ".join(cols) + " |")
        out.append("|" + "---|" * len(cols))
        for r in summary[summary["slo"] == slo].to_dict("records"):
            cells = [r["run"], r["tuned_on"], _f(r["measured"]), *[_f(r.get(v)) for v in vs], r["best_baseline"],
                     *[_f(r.get(c), "+.3f") for c in extra]]  # fmt: skip
            out.append("| " + " | ".join(cells) + " |")
        out.append("")
        s = summary[summary["slo"] == slo]
        if s["closed_loop"].any():
            out.append("Runs with closed-loop phases: a rejected request frees its user, who sends the next one, "
                       "so the number of requests sent depends on the policy and attainment is not comparable "
                       "across variants. Compare goodput (requests meeting the SLO per second):")  # fmt: skip
            out.append("")
            out.append("| run | " + " | ".join(vs) + " |")
            out.append("|---|" + "---|" * len(vs))
            for r in s[s["closed_loop"]].to_dict("records"):
                out.append(f"| {r['run']} | " + " | ".join(_f(r.get(f"{v}_goodput")) for v in vs) + " |")
            out.append("")
        if "oracle_gain" in s and len(s) > 1:
            out.append(f"Oracle gain over the best realisable variant: mean {s['oracle_gain'].mean():+.3f}, "
                       f"min {s['oracle_gain'].min():+.3f}, max {s['oracle_gain'].max():+.3f} over {len(s)} runs.")  # fmt: skip
            out.append("")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="capdrift-e1-replay", description=__doc__.splitlines()[0])
    ap.add_argument("runs", type=Path, nargs="+")
    ap.add_argument("--reference", type=Path, required=True, help="calibration run or calibration.json")
    ap.add_argument("--slos", nargs="*", default=["server", "interactive"])
    ap.add_argument("--variants", nargs="*", default=list(VARIANT_ORDER), choices=list(VARIANT_ORDER))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    beta = load_reference(a.reference)["beta_ms"]
    runs = [load_run(r, beta) for r in a.runs]
    res = run_all(runs, beta, a.slos, tuple(a.variants), a.workers)
    ev = loro(res)
    summary = summarise(ev, runs)
    meta = {"runs": [rd.name for rd in runs], "reference": str(a.reference), "warmup_s": WARMUP_S,
            "variants": a.variants}  # fmt: skip
    text = render(summary, meta)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        res.to_csv(a.out / "replays.csv", index=False)
        ev.to_csv(a.out / "chosen.csv", index=False)
        summary.to_csv(a.out / "summary.csv", index=False)
        (a.out / "report.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
