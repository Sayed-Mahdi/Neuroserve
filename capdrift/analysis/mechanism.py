"""What drives the memory-clock state: exploratory follow-up to the prefill-burst runs (LOG L031).

`capdrift-causal` scores the pre-registered criteria of the randomised prefill-burst runs
(DECISION_CRITERIA.md §4). This module covers what those criteria leave open. **Nothing here
was pre-registered:** every result is exploratory and labelled so in the report.

- **Episodes.** Events that started in the fast state and switched within 5 s: when does the
  slow episode end, relative to the burst's last completion? C4 measured decode in the 10 s
  after the burst and found nothing; this shows why.
- **Event-locked profiles.** Per arm, by time since t0: share of telemetry samples in the slow
  state, mean GPU power limit, and decode-only step time over its median in the 5 s before t0.
- **Drivers over a whole run** (any run with steps and telemetry): lengths of slow and fast
  stretches; slow share by GPU power limit; at the full limit, slow share by the prefill tokens
  per second of the previous 2 s; correlations of 10 s means.
- **Decode step time by memory clock**, per decode batch size.

Samples at idle clocks (≤ 1000 MHz) are left out. 14001 MHz counts as fast, as in `causal`.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from capdrift.analysis.causal import (
    fisher_two_sided,
    IDLE_MAX_MHZ,
    PRIMARY_W,
    SLOW_MAX_MHZ,
    _md,
    _runs_with_state,
    event_table,
)
from capdrift.analysis.e0 import load_steps, load_telemetry
from capdrift.sim.replay import RECORD_LAG_S

FULL_LIMIT_W = 119.0  # "at the full limit": the laptop's ceiling is 120 W
BUSY_MIN = 0.5  # the engine was stepping for at least half of the previous window
LIMIT_BINS = (0, 100, 105, 110, 113, 116, 118, 119, 120.5)
RATE_BINS = (-1, 0, 250, 500, 1000, 2000, 4000, math.inf)
PROFILE_EDGES = (-4, -2, 0, 1, 2, 3, 4, 6, 8, 10, 15, 20, 30)
ARM_ORDER = ("sham", "tiny16", "b512", "b2k", "b8k", "paced8k")


def _steps_sorted(steps: pd.DataFrame) -> pd.DataFrame:
    s = steps.assign(t=steps["t_wall"].to_numpy() - RECORD_LAG_S)
    return s.sort_values("t").reset_index(drop=True)


def serving_frame(tel: pd.DataFrame, steps: pd.DataFrame, window_s: float = 2.0) -> pd.DataFrame:
    """Telemetry samples in the fast or slow state, with `slow` (0/1), and the engine's prefill
    tokens per second and busy share (step time / wall time) over the previous `window_s`."""
    t = (
        tel[tel["mem_clock_mhz"].notna() & (tel["mem_clock_mhz"] > IDLE_MAX_MHZ)]
        .sort_values("t_wall")
        .copy()
    )
    t["slow"] = (t["mem_clock_mhz"] < SLOW_MAX_MHZ).astype(float)
    s = _steps_sorted(steps)
    st = s["t"].to_numpy()
    cpf = np.concatenate([[0.0], np.cumsum(s["prefill_tokens"].to_numpy(float))])
    cel = np.concatenate([[0.0], np.cumsum(s["elapsed_ms"].to_numpy(float) / 1000.0)])
    tw = t["t_wall"].to_numpy()
    a, b = np.searchsorted(st, tw - window_s), np.searchsorted(st, tw)
    t["prefill_rate"] = (cpf[b] - cpf[a]) / window_s
    t["busy"] = (cel[b] - cel[a]) / window_s
    return t.reset_index(drop=True)


def state_stretches(tel: pd.DataFrame) -> pd.DataFrame:
    """Maximal stretches of one state (fast, slow or idle): state, start, end (first and last
    sample), dur. Unlike `causal.clock_runs`, 11001 and 14001 MHz form one fast stretch."""
    r = _runs_with_state(tel)
    if r.empty:
        return pd.DataFrame(columns=["state", "start", "end", "dur"])
    grp = (r["state"] != r["state"].shift()).cumsum()
    m = r.groupby(grp).agg(state=("state", "first"), start=("start", "first"), end=("end", "last"))
    m = m.reset_index(drop=True)
    m["dur"] = m["end"] - m["start"]
    return m


def stretch_stats(st: pd.DataFrame, long_s: float = 10.0) -> dict[str, dict[str, float]]:
    out = {}
    for s in ("fast", "slow"):
        d = st.loc[st["state"] == s, "dur"].to_numpy(float)
        out[s] = {"n": len(d),
                  "median_s": round(float(np.median(d)), 2) if len(d) else math.nan,
                  "p90_s": round(float(np.percentile(d, 90)), 1) if len(d) else math.nan,
                  f"share_of_time_in_stretches_over_{long_s:g}s": round(float(d[d > long_s].sum() / d.sum()), 3)
                  if d.sum() > 0 else math.nan}  # fmt: skip
    return out


def by_bins(fr: pd.DataFrame, col: str, bins, min_limit: float | None = None) -> pd.DataFrame:
    """Slow share among samples taken while serving, by bins of `col` (optionally at the full limit)."""
    s = fr[fr["busy"] >= BUSY_MIN]
    if min_limit is not None:
        s = s[s["power_limit_w"] >= min_limit]
    g = s.groupby(pd.cut(s[col], list(bins)), observed=True)
    agg = {"samples": ("slow", "size"), "slow_share": ("slow", "mean")}
    for c in ("power_w", "sm_clock_mhz"):
        if c in s:
            agg[c] = (c, "median")
    out = g.agg(**agg).reset_index()
    out[col] = out[col].astype(str)
    return out


def bin_correlations(fr: pd.DataFrame, width_s: float = 10.0) -> pd.DataFrame:
    cols = [
        c
        for c in ("slow", "power_limit_w", "prefill_rate", "cpu_util_pct", "temp_c", "power_w")
        if c in fr
    ]
    b = ((fr["t_wall"] - fr["t_wall"].iloc[0]) // width_s).astype(int)
    return fr.groupby(b)[cols].mean().corr()


def blocks(fr: pd.DataFrame, width_s: float = 300.0) -> pd.DataFrame:
    """Slow share, median power limit and median SM clock per block of `width_s`."""
    b = ((fr["t_wall"] - fr["t_wall"].iloc[0]) // width_s).astype(int).rename("block")
    agg = {"slow_share": ("slow", "mean"), "power_limit_w": ("power_limit_w", "median")}
    for c in ("sm_clock_mhz", "temp_c"):
        if c in fr:
            agg[c] = (c, "median")
    return fr.groupby(b).agg(**agg).reset_index()


def decode_by_clock(tel: pd.DataFrame, steps: pd.DataFrame, min_steps: int = 50) -> pd.DataFrame:
    """Median decode-only step time by memory clock (latest sample at the step's start) and
    decode batch size."""
    t = tel[["t_wall", "mem_clock_mhz"]].dropna().sort_values("t_wall")
    s = _steps_sorted(steps)
    s = s[s["prefill_tokens"] == 0]
    i = np.searchsorted(t["t_wall"].to_numpy(), s["t"].to_numpy(), side="right") - 1
    ok = i >= 0
    s = s[ok].assign(mem_clock_mhz=t["mem_clock_mhz"].to_numpy()[i[ok]].round().astype(int))
    g = (
        s.groupby(["decode_reqs", "mem_clock_mhz"])["elapsed_ms"]
        .agg(["size", "median"])
        .reset_index()
    )
    g = g[g["size"] >= min_steps]
    w = g.pivot(index="decode_reqs", columns="mem_clock_mhz", values="median")
    w.columns = [f"{c} MHz" for c in w.columns]
    return w


# ---------- burst events ----------


def episodes(
    ev: pd.DataFrame, st: pd.DataFrame, w: float = PRIMARY_W, stable_s: float = 1.0
) -> pd.DataFrame:
    """Events that started fast and switched within `w`: switch delay, how long the slow
    episode lasted (until a fast stretch of >= `stable_s`), and when it ended relative to the
    burst's last completion (t0 + span)."""
    fast = st[(st["state"] == "fast") & (st["dur"] >= stable_s - 0.06)]
    rows = []
    for e in ev[(ev["state0"] == "fast") & ev[f"switch_{w:g}s"]].itertuples():
        t_sw = e.t0 + e.delay_s
        back = fast[fast["start"] > t_sw]
        t_back = float(back["start"].iloc[0]) if len(back) else math.nan
        rows.append({"arm": e.arm, "span_s": e.span_s, "delay_s": e.delay_s, "slow_dwell_s": t_back - t_sw,
                     "end_after_burst_s": t_back - (e.t0 + e.span_s)})  # fmt: skip
    return pd.DataFrame(rows)


def event_profiles(ev: pd.DataFrame, fr: pd.DataFrame, steps: pd.DataFrame, state0: str,
                   edges=PROFILE_EDGES) -> pd.DataFrame:  # fmt: skip
    """Per arm and bin of time since t0 (events with `state0`): mean slow share, mean power
    limit, and the median and mean over events of (median decode-only step time in the bin)
    / (median in the 5 s before t0). An event enters a bin's ratio with >= 3 steps there."""
    tw, slow, lim = fr["t_wall"].to_numpy(), fr["slow"].to_numpy(), fr["power_limit_w"].to_numpy()
    s = _steps_sorted(steps)
    s = s[s["prefill_tokens"] == 0]
    stt, el = s["t"].to_numpy(), s["elapsed_ms"].to_numpy(float)
    rows = []
    for arm, g in ev[ev["state0"] == state0].groupby("arm"):
        for a, b in zip(edges[:-1], edges[1:], strict=True):
            sh, li, ratios = [], [], []
            for t0 in g["t0"]:
                m = (tw >= t0 + a) & (tw < t0 + b)
                if m.any():
                    sh.append(slow[m].mean())
                    li.append(lim[m].mean())
                base = el[(stt >= t0 - 5.0) & (stt < t0)]
                cur = el[(stt >= t0 + a) & (stt < t0 + b)]
                if len(base) >= 5 and len(cur) >= 3:
                    ratios.append(float(np.median(cur) / np.median(base)))
            rows.append({"arm": arm, "n": len(g), "bin": f"{a:g}..{b:g}",
                         "slow_share": float(np.mean(sh)) if sh else math.nan,
                         "power_limit_w": float(np.mean(li)) if li else math.nan,
                         "decode_ratio_median": float(np.median(ratios)) if ratios else math.nan,
                         "decode_ratio_mean": float(np.mean(ratios)) if ratios else math.nan,
                         "n_ratio": len(ratios)})  # fmt: skip
    return pd.DataFrame(rows)


POST_WINDOWS = ((0, 0.25), (0.25, 0.5), (0.5, 1), (1, 1.5), (1.5, 2), (2, 3), (3, 5), (5, 10))


def post_burst_slow(ev: pd.DataFrame, steps: pd.DataFrame, state0: str = "fast", threshold: float = 1.10,
                    windows=POST_WINDOWS) -> pd.DataFrame:  # fmt: skip
    """Per arm and window after the burst's last completion (t0 + span; t0 for sham): events
    whose median decode-only step time there is >= `threshold` x its median in the 5 s before
    t0, over events with >= 3 decode-only steps in the window. Reads the slow state from step
    times, which register a switch within a step; NVML samples it at 20 Hz and lags (L031)."""
    s = _steps_sorted(steps)
    s = s[s["prefill_tokens"] == 0]
    stt, el = s["t"].to_numpy(), s["elapsed_ms"].to_numpy(float)
    rows = []
    for arm, g in ev[ev["state0"] == state0].groupby("arm"):
        r: dict = {"arm": arm, "n": len(g)}
        for a, b in windows:
            k = m = 0
            for e in g.itertuples():
                te = e.t0 + e.span_s
                base = el[(stt >= e.t0 - 5.0) & (stt < e.t0)]
                cur = el[(stt >= te + a) & (stt < te + b)]
                if len(base) >= 5 and len(cur) >= 3:
                    m += 1
                    k += bool(np.median(cur) / np.median(base) >= threshold)
            r[f"{a:g}-{b:g} s"] = f"{k}/{m}"
        rows.append(r)
    out = pd.DataFrame(rows).set_index("arm")
    return out.loc[
        [a for a in ARM_ORDER if a in out.index] + [a for a in out.index if a not in ARM_ORDER]
    ].reset_index()


def criterion_c4b(ev: pd.DataFrame, steps: pd.DataFrame, arm: str = "b2k", w: float = 0.5) -> dict:
    """C4b (DECISION_CRITERIA.md §4; judged on repeat 2 only): among events that started fast,
    the share with decode-only steps >= 10 % slower in the `w` s after the burst's last
    completion, `arm` against sham. Passes if the difference is >= 0.30 with Fisher p < 0.01."""
    t = post_burst_slow(ev, steps, "fast", windows=((0, w),)).set_index("arm")
    col = f"0-{w:g} s"

    def km(a: str) -> tuple[int, int]:
        k, m = (int(x) for x in t.loc[a, col].split("/")) if a in t.index else (0, 0)
        return k, m

    (ka, ma), (ks, ms) = km(arm), km("sham")
    diff = ka / ma - ks / ms if ma and ms else math.nan
    p = fisher_two_sided(ka, ma - ka, ks, ms - ks) if ma and ms else math.nan
    return {"arm": arm, "arm_k": ka, "arm_n": ma, "sham_k": ks, "sham_n": ms, "difference": diff, "fisher_p": p,
            "pass": bool(np.isfinite(diff) and diff >= 0.30 and p < 0.01)}  # fmt: skip


def _wide(prof: pd.DataFrame, fmt) -> pd.DataFrame:
    p = prof.assign(cell=prof.apply(fmt, axis=1))
    w = p.pivot(index="arm", columns="bin", values="cell")
    w = w[list(dict.fromkeys(prof["bin"]))]
    w.insert(0, "n", p.groupby("arm")["n"].first())
    order = [a for a in ARM_ORDER if a in w.index] + [a for a in w.index if a not in ARM_ORDER]
    return w.loc[order].reset_index()


# ---------- report ----------


def analyse_run(run: Path, with_events: bool = True) -> dict:
    tel, steps = load_telemetry(run), load_steps(run)
    fr = serving_frame(tel, steps)
    st = state_stretches(tel)
    res = {"run": run.name, "frame": fr, "stretches": stretch_stats(st),
           "by_limit": by_bins(fr, "power_limit_w", LIMIT_BINS),
           "by_rate_full_limit": by_bins(fr, "prefill_rate", RATE_BINS, min_limit=FULL_LIMIT_W),
           "corr": bin_correlations(fr),
        "blocks": blocks(fr),
        "clock_shares": tel["mem_clock_mhz"].dropna().round().astype(int).value_counts(normalize=True).round(4).to_dict(), "decode_by_clock": decode_by_clock(tel, steps),
           "limit_quantiles": fr["power_limit_w"].quantile([0.01, 0.1, 0.5, 0.9, 0.99]).round(1).tolist()}  # fmt: skip
    if with_events and ((run / "bursts.jsonl").exists() or (run / "bursts.jsonl.gz").exists()):
        ev = event_table(run)
        res["events"] = ev
        res["episodes"] = episodes(ev, st)
        res["profile_fast"] = event_profiles(ev, fr, steps, "fast")
        res["profile_slow"] = event_profiles(ev, fr, steps, "slow")
        res["post_burst_fast"] = post_burst_slow(ev, steps, "fast")
        res["post_burst_slow_start"] = post_burst_slow(ev, steps, "slow")
        res["c4b"] = criterion_c4b(ev, steps)
    return res


def render(results: list[dict]) -> str:
    out = ["# What drives the memory-clock state (exploratory)", "",
           "Not pre-registered: these analyses were chosen after seeing the burst run's criteria "
           "(LOG L031). Pre-registered results are in `capdrift-causal`'s report.", ""]  # fmt: skip
    for r in results:
        out += [f"## {r['run']}", "",
                f"Power limit while serving, 1/10/50/90/99th percentiles: {r['limit_quantiles']} W.", "",
                "Stretches of one memory state (s), and the share of each state's time spent in stretches "
                "longer than 10 s:", "", "```", json.dumps(r["stretches"], indent=1), "```", "",
                "Slow share while serving (engine busy >= 50 % of the previous 2 s), by GPU power limit:", "",
                _md(r["by_limit"]), "",
                f"At the full limit (>= {FULL_LIMIT_W:g} W), by prefill tokens/s over the previous 2 s:", "",
                _md(r["by_rate_full_limit"]), "",
                "Correlations of 10 s means:", "", _md(r["corr"].round(2).reset_index()), "",
                "Per 5 min block (all fast and slow samples):", "", _md(r["blocks"]), "",
                f"Share of all telemetry samples by memory clock (MHz): {r['clock_shares']}", "",
                "Median decode-only step time (ms) by memory clock (columns, MHz) and decode batch size:", "",
                _md(r["decode_by_clock"].round(2).reset_index()), ""]  # fmt: skip
        if "episodes" in r:
            ep = r["episodes"]
            summ = ep.groupby("arm")[
                ["span_s", "delay_s", "slow_dwell_s", "end_after_burst_s"]
            ].median()
            summ.insert(0, "n", ep.groupby("arm").size())
            q = ep.groupby("arm")["end_after_burst_s"].quantile([0.25, 0.75]).unstack()
            summ["end_after_burst_q25"], summ["end_after_burst_q75"] = q[0.25], q[0.75]
            out += ["### Decode right after the burst, read from step times", "",
                    "Events (started fast) whose decode-only steps run >= 10 % slower than in the 5 s before "
                    "t0, by time after the burst's last completion (k of events with >= 3 such steps there). "
                    "Step times register the slow state within one step; the NVML clock reading lags it by "
                    "about 0.2 s and a switch counts in `capdrift-causal` only if it lasts >= 1 s.", "",
                    _md(r["post_burst_fast"]), "",
                    "Same, events that started slow (a ratio >= 1.10 against a slow baseline is rare):", "",
                    _md(r["post_burst_slow_start"]), "",
                    "C4b (pre-registered on 2026-12-12 for repeat 2 only; on repeat 1, where it was derived, "
                    f"for reference): {json.dumps(r['c4b'])}",
                    "",
                    "### Burst-triggered slow episodes (started fast, switched within 5 s; medians)", "",
                    "`end_after_burst_s`: the episode's end (first fast stretch of >= 1 s) minus the burst's "
                    "last completion. Negative: it ended before the burst did.", "",
                    _md(summ.round(2).reset_index()), "",
                    "### Event-locked profile, started fast", "",
                    "Cells: mean share of samples in the slow state | median over events of decode-only step "
                    "time relative to the 5 s before t0. Bins in s since t0. During b8k's prefill (about 0-2 s) "
                    "there are almost no decode-only steps: its 0-2 s ratios rest on one event.", "",
                    _md(_wide(r["profile_fast"], lambda x: f"{x.slow_share:.2f} / {x.decode_ratio_median:.2f}")), "",
                    "Same, mean over events of the decode ratio:", "",
                    _md(_wide(r["profile_fast"], lambda x: f"{x.decode_ratio_mean:.3f}")), "",
                    "### Event-locked profile, started slow", "",
                    "Cells: mean share of samples in the fast state | mean power limit (W).", "",
                    _md(_wide(r["profile_slow"], lambda x: f"{1 - x.slow_share:.2f} / {x.power_limit_w:.0f}")),
                    ""]  # fmt: skip
    return "\n".join(out)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--no-events", action="store_true", help="skip the burst-event analyses")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    results = [analyse_run(r, with_events=not a.no_events) for r in a.runs]
    for r in results:
        for k in (
            "by_limit",
            "by_rate_full_limit",
            "episodes",
            "profile_fast",
            "profile_slow",
            "post_burst_fast",
        ):
            if k in r:
                r[k].to_csv(a.out / f"{r['run']}_{k}.csv", index=False)
    (a.out / "report.md").write_text(render(results))
    print(f"wrote {a.out / 'report.md'}")


if __name__ == "__main__":
    main()
