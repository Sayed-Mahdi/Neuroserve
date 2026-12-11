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
from capdrift.analysis.estimators import factor_by_state, step_table
from capdrift.sim.e1 import GRID, REFERENCE_ONLY, RIVALS, VARIANT_ORDER, WARMUP_S, _f, attach_policy, score
from capdrift.sim.engine import Capacity, Engine, EngineConfig, request_rows
from capdrift.sim.replay import SLOS, Phase, capacity_traces, engine_limits, load_phases, phase_source


PHASE_WARMUP_S = 10.0  # per-phase scoring (sweep phases are 120 s): skip the first and last 10 s


@dataclass
class Unit:
    """What one attainment number is computed over: a whole run, or one of its phases."""

    name: str
    label: str  # units with the same label are repeats of one condition (tuning pool)
    window: tuple[float, float]  # scored send times
    phases: list[str]
    closed: bool


@dataclass
class RunData:
    name: str
    phases: list[Phase]
    limits: dict[str, Any]
    t0: float
    s_dec: np.ndarray
    s_pf: np.ndarray
    stalls: list
    units: list[Unit]

    def capacity(self, beta: dict[str, float]) -> Capacity:
        return Capacity(beta, self.t0, 1.0, self.s_dec, self.s_pf, list(self.stalls))


def load_run(run: Path, beta: dict[str, float], per_phase: bool = False) -> RunData:
    phases = [ph for ph in load_phases(run) if not ph.req.empty]
    tr = capacity_traces(load_steps(run), beta, 1.0)
    sends = pd.concat([ph.req["t_send"] for ph in phases])
    name = run.name.split("_", 1)[1] if "_" in run.name else run.name
    label = re.sub(r"_r\d+$", "", name)
    units = [Unit(name, label, (float(sends.min()) + WARMUP_S, float(sends.max()) - WARMUP_S),
                  [ph.name for ph in phases], any(ph.mode == "closed" for ph in phases))]  # fmt: skip
    if per_phase and len(phases) > 1:
        units += [Unit(f"{name}:{ph.name}", f"{label}:{ph.name}",
                       (float(ph.req["t_send"].min()) + PHASE_WARMUP_S, float(ph.req["t_send"].max()) - PHASE_WARMUP_S),
                       [ph.name], ph.mode == "closed") for ph in phases]  # fmt: skip
    return RunData(name=name, phases=phases, limits=engine_limits(run), t0=float(tr["t"].iloc[0]),
                   s_dec=tr["s_dec"].to_numpy(float), s_pf=tr["s_pf"].to_numpy(float),
                   stalls=list(tr.attrs.get("stalls", [])), units=units)  # fmt: skip


def fast_memory_factors(s_dec: np.ndarray, s_pf: np.ndarray, slow_share: np.ndarray, r_dec: float,
                        r_pf: float) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """Per-bin factors with the slow memory state taken out: a bin that spent a share q of
    its steps in the slow state, whose factors are r times those of the fast state, had
    factor f = f_fast * (1 + q (r - 1)); return f_fast."""
    return s_dec / (1 + slow_share * (r_dec - 1)), s_pf / (1 + slow_share * (r_pf - 1))


def fast_memory(run: Path, rd: RunData, beta: dict[str, float]) -> dict[str, float]:
    """Prevention oracle (LOG L029): replace the run's capacity, in place, by what it would
    have been had the memory clock stayed in the fast state (11001 MHz). The slow/fast
    ratios of the implied factors are the run's own medians (sweep: decode x1.18, prefill
    x0.97, i.e. prefill is slightly faster in the slow state, as the power budget it frees
    goes to the cores). An approximate upper bound on what preventing the slow state could
    gain: it charges nothing for the prevention itself (no TTFT cost of holding prefills
    back) and no power taken from the cores beyond the measured prefill ratio."""
    df = step_table(run, beta)
    f = factor_by_state(df).set_index(["split", "value"])
    r_dec = float(f.loc[("mem_state", "slow"), "s_dec_median"] / f.loc[("mem_state", "fast"), "s_dec_median"])
    r_pf = float(f.loc[("mem_state", "slow"), "s_pf_median"] / f.loc[("mem_state", "fast"), "s_pf_median"])
    n = len(rd.s_dec)
    b = np.clip(((df["t_end"].to_numpy() - rd.t0) // 1.0).astype(int), 0, n - 1)
    slow = (df["mem_state"] == "slow").groupby(b).mean().reindex(range(n), fill_value=0.0).to_numpy(float)
    rd.s_dec, rd.s_pf = fast_memory_factors(rd.s_dec, rd.s_pf, slow, r_dec, r_pf)
    return {"run": rd.name, "slow_share": float(slow.mean()), "r_dec": r_dec, "r_pf": r_pf}


def prevention_table(fact: pd.DataFrame, cf: pd.DataFrame) -> pd.DataFrame:
    """Per unit and SLO: attainment as measured-capacity replay against fast-memory replay,
    for vLLM's FCFS and for the best realisable policy (chosen separately in each)."""
    rows = []
    for (unit, slo), g in fact.groupby(["run", "slo"], sort=False):
        a, c = g.iloc[0], cf[(cf["run"] == unit) & (cf["slo"] == slo)].iloc[0]
        rows.append({"run": unit, "slo": slo, "fcfs": a["fcfs"], "fcfs_fast": c["fcfs"],
                     "fcfs_gain": c["fcfs"] - a["fcfs"], "policy": a["best_baseline"], "policy_attain": a[a["best_baseline"]],
                     "policy_fast": c["best_baseline"], "policy_fast_attain": c[c["best_baseline"]],
                     "policy_gain": c[c["best_baseline"]] - a[a["best_baseline"]],
                     "information_oracle_gain": a.get("oracle_gain", math.nan)})  # fmt: skip
    return pd.DataFrame(rows)


def render_prevention(tab: pd.DataFrame, stats: list[dict[str, float]]) -> str:
    out = ["## Prevention oracle: the same runs with the memory clock held fast", "",
           "Capacity per 1 s bin with the slow-state share taken out (`fast_memory`): "
           + "; ".join(f"{s['run']}: slow share {s['slow_share']:.2f}, slow/fast decode x{s['r_dec']:.3f}, "
                       f"prefill x{s['r_pf']:.3f}" for s in stats)
           + ". No cost is charged for holding the clock, so the gains are upper bounds. "
           "`policy`: the best realisable variant, chosen separately on each capacity. "
           "`information oracle`: what knowing the measured capacity in advance adds (for comparison).", ""]  # fmt: skip
    for slo in tab["slo"].unique():
        ttft, tpot = SLOS[slo]
        out += [f"### SLO {slo} (TTFT <= {ttft:g} ms, TPOT <= {tpot:g} ms)", "",
                "| run | fcfs | fcfs, fast memory | gain | policy | policy, fast memory | gain | information oracle gain |",
                "|---|---|---|---|---|---|---|---|"]  # fmt: skip
        s = tab[tab["slo"] == slo]
        for r in s.to_dict("records"):
            out.append(f"| {r['run']} | {_f(r['fcfs'])} | {_f(r['fcfs_fast'])} | {_f(r['fcfs_gain'], '+.3f')} | "
                       f"{r['policy']} {_f(r['policy_attain'])} | {r['policy_fast']} {_f(r['policy_fast_attain'])} | "
                       f"{_f(r['policy_gain'], '+.3f')} | {_f(r['information_oracle_gain'], '+.3f')} |")  # fmt: skip
        out += ["", f"Mean gain over {len(s)} units: FCFS {s['fcfs_gain'].mean():+.3f} (max {s['fcfs_gain'].max():+.3f}); "
                f"best policy {s['policy_gain'].mean():+.3f} (max {s['policy_gain'].max():+.3f}).", ""]  # fmt: skip
    return "\n".join(out) + "\n"


def measured(rd: RunData, u: Unit, slo: str) -> float:
    """Attainment the run measured over the unit (AIPerf records; errors count as failures)."""
    rec = pd.concat([ph.req for ph in rd.phases if ph.name in u.phases])
    rec = rec[(rec["t_send"] >= u.window[0]) & (rec["t_send"] < u.window[1])]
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


def _job(args: tuple) -> list[dict[str, Any]]:
    rd, beta, slo, variant, params, slo_defs = args
    SLOS.update(slo_defs)
    df = simulate_replay(rd, beta, variant, params, slo)
    out = []
    for u in rd.units:
        d = df[df["phase"].isin(u.phases)] if "phase" in df else df
        out.append({"run": rd.name, "unit": u.name, "label": u.label, "slo": slo, "variant": variant,
                    "params": json.dumps(params, sort_keys=True), **score(d, slo, *u.window)})  # fmt: skip
    return out


def run_all(runs: list[RunData], beta: dict[str, float], slos: list[str], variants: tuple[str, ...],
            workers: int) -> pd.DataFrame:  # fmt: skip
    defs = {s: SLOS[s] for s in slos}
    jobs = [(rd, beta, slo, v, p, defs) for rd in runs for slo in slos for v in variants for p in GRID[v]]
    t = time.time()
    with ProcessPoolExecutor(workers) as ex:
        res = pd.DataFrame([row for rows in ex.map(_job, jobs, chunksize=2) for row in rows])
    print(f"{len(jobs)} replays [{time.time() - t:.0f} s]", flush=True)
    return res


def loro(res: pd.DataFrame, tune: str = "loro") -> pd.DataFrame:
    """Each unit's attainment per variant, with settings chosen on the other units of the
    same label (repeats), else on all other units, else on the unit itself; or on the
    unit itself for every variant (`tune="in-sample"`: an upper bound, equal for all)."""
    if "unit" not in res:
        res = res.assign(unit=res["run"])
    rows = []
    for (unit, slo), g in res.groupby(["unit", "slo"], sort=False):
        label = g["label"].iloc[0]
        same = res[(res["slo"] == slo) & (res["label"] == label) & (res["unit"] != unit)]
        other = res[(res["slo"] == slo) & (res["unit"] != unit)]
        if tune == "in-sample":
            pool, how = g, "in-sample"
        else:
            pool, how = (same, "repeats") if len(same) else (other, "other units") if len(other) else (g, "in-sample")
        for v, gv in g.groupby("variant", sort=False):
            pv = pool[pool["variant"] == v].groupby("params")["attain"].mean()
            best = pv.idxmax()
            r = gv[gv["params"] == best].iloc[0]
            rows.append({"run": r["run"], "unit": unit, "label": label, "slo": slo, "variant": v, "params": best,
                         "tuned_on": how, "attain": r["attain"], "goodput_per_s": r["goodput_per_s"],
                         "rejected": r["rejected"], "ttft_p90": r["ttft_p90"], "tpot_p90": r["tpot_p90"]})  # fmt: skip
    return pd.DataFrame(rows)


def summarise(ev: pd.DataFrame, runs: list[RunData]) -> pd.DataFrame:
    units = {u.name: (rd, u) for rd in runs for u in rd.units}
    rows = []
    for (unit, slo), g in ev.groupby(["unit", "slo"], sort=False):
        rd, u = units[unit]
        a = g.set_index("variant")["attain"]
        gp = g.set_index("variant")["goodput_per_s"]
        real = [v for v in a.index if v not in REFERENCE_ONLY]
        best = a[real].idxmax()
        row = {"run": unit, "slo": slo, "tuned_on": g["tuned_on"].iloc[0], "measured": measured(rd, u, slo),
               "closed_loop": u.closed, **{v: float(a[v]) for v in a.index},
               **{f"{v}_goodput": float(gp[v]) for v in gp.index}, "best_baseline": best}  # fmt: skip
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
    ap.add_argument("--slo", action="append", default=[], metavar="NAME:TTFT_MS:TPOT_MS",
                    help="define an extra SLO (repeatable), e.g. tpot35:500:35; list it in --slos")
    ap.add_argument("--variants", nargs="*", default=list(VARIANT_ORDER), choices=list(VARIANT_ORDER))
    ap.add_argument("--per-phase", action="store_true", help="also score each phase of multi-phase runs")
    ap.add_argument("--tune", choices=["loro", "in-sample"], default="loro")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--fast-memory", action="store_true",
                    help="also replay with the memory clock held fast (prevention oracle) and compare")  # fmt: skip
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    for spec in a.slo:
        name, ttft, tpot = spec.split(":")
        SLOS[name] = (float(ttft), float(tpot))
    unknown = [x for x in a.slos if x not in SLOS]
    if unknown:
        ap.error(f"unknown SLO {unknown}: define it with --slo NAME:TTFT_MS:TPOT_MS")
    beta = load_reference(a.reference)["beta_ms"]
    runs = [load_run(r, beta, a.per_phase) for r in a.runs]
    res = run_all(runs, beta, a.slos, tuple(a.variants), a.workers)
    ev = loro(res, a.tune)
    summary = summarise(ev, runs)
    meta = {"runs": [rd.name for rd in runs], "reference": str(a.reference), "warmup_s": WARMUP_S,
            "phase_warmup_s": PHASE_WARMUP_S, "tune": a.tune, "variants": a.variants}  # fmt: skip
    text = render(summary, meta)
    if a.fast_memory:
        fast = [load_run(r, beta, a.per_phase) for r in a.runs]
        stats = [fast_memory(r, rd, beta) for r, rd in zip(a.runs, fast, strict=True)]
        res_fast = run_all(fast, beta, a.slos, tuple(a.variants), a.workers)
        summary_fast = summarise(loro(res_fast, a.tune), fast)
        prevention = prevention_table(summary, summary_fast)
        text += "\n" + render_prevention(prevention, stats)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
        res.to_csv(a.out / "replays.csv", index=False)
        ev.to_csv(a.out / "chosen.csv", index=False)
        summary.to_csv(a.out / "summary.csv", index=False)
        if a.fast_memory:
            summary_fast.to_csv(a.out / "summary_fast_memory.csv", index=False)
            prevention.to_csv(a.out / "prevention.csv", index=False)
        (a.out / "report.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
