"""Characterise GPU power-limit changes in NVML traces (hardware characterisation, not inference).

For each trace (a power-probe directory, an E0 run directory, or a telemetry
JSONL file) this finds every change of the *enforced* power limit and reports:

- when: wall-clock time (UTC), seconds since the trace started and since the load
  started, bracketed by the last sample at the old value and the first at the new
  one, so the timing uncertainty is explicit (one sampling interval);
- the hardware response: how long SM clock and board power took to reach 90 % of
  their new steady level;
- what preceded it: every throttle-reason and P-state change, and the median
  power, power/limit headroom, clocks, temperature and utilisation in the window
  before, compared with the window after;
- the host's power state around it, if a host-state log (`host.jsonl`) exists.

It also lists the state each trace starts and ends in, in time order, so a change
that persists from one probe into the next is visible as one change, not several.

    capdrift-power power_probe/*/ --out power_probe/report
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

SIGNALS = ["power_w", "power_limit_w", "sm_clock_mhz", "mem_clock_mhz", "temp_c",
           "util_gpu_pct", "pstate"]  # fmt: skip


def _jsonl(path: Path) -> list[dict[str, Any]]:
    for p in (path, Path(str(path) + ".gz")):
        if p.exists():
            with (gzip.open if p.suffix == ".gz" else open)(p, "rt") as f:
                return [json.loads(x) for x in f if x.strip()]
    return []


def utc(t: float) -> str:
    return dt.datetime.fromtimestamp(t, dt.UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")[:-4] + "Z"


def load_trace(src: Path) -> dict[str, Any]:
    """Telemetry samples plus whatever context sits next to them."""
    d = src if src.is_dir() else src.parent
    tel = src if src.is_file() else d / "telemetry.jsonl"
    rows = _jsonl(tel)
    header = next((r for r in rows if r.get("type") == "header"), {})
    df = pd.DataFrame([r for r in rows if r.get("type") == "sample"])
    if df.empty:
        raise SystemExit(f"no telemetry samples in {tel}")
    df = df.sort_values("t_wall").reset_index(drop=True)
    df["t"] = df["t_wall"] - df["t_wall"].iloc[0]
    load = [r for r in _jsonl(d / "load.jsonl") + _jsonl(d / "preheat.jsonl") if r.get("type") == "header"]
    host = pd.DataFrame(_jsonl(d / "host.jsonl") + _jsonl(d / "hoststate.jsonl"))
    smi = {k: (d / f"nvidia-smi-{k}.txt").read_text() for k in ("before", "after")
           if (d / f"nvidia-smi-{k}.txt").exists()}  # fmt: skip
    summary = json.loads((d / "summary.json").read_text()) if (d / "summary.json").exists() else {}
    return {"name": d.name, "df": df, "header": header,
            "load_start": load[0]["t_wall_start"] if load else None,
            "host": host, "smi": smi, "label": summary.get("label")}  # fmt: skip


def change_points(df: pd.DataFrame, col: str = "power_limit_w", tol: float = 0.5) -> list[dict]:
    """Every sample-to-sample change of a piecewise-constant signal larger than `tol`."""
    s = df[col]
    out = []
    prev_i = None
    for i in s.index:
        if pd.isna(s[i]):
            continue
        if prev_i is not None and abs(s[i] - s[prev_i]) > tol:
            out.append({"i_before": int(prev_i), "i_after": int(i),
                        "before": float(s[prev_i]), "after": float(s[i]),
                        "t_before": float(df.at[prev_i, "t"]), "t_after": float(df.at[i, "t"]),
                        "t_wall_before": float(df.at[prev_i, "t_wall"]),
                        "t_wall_after": float(df.at[i, "t_wall"])})  # fmt: skip
        prev_i = i
    return out


def discrete_events(df: pd.DataFrame, t0: float, t1: float) -> list[dict]:
    """Throttle-reason and P-state changes in [t0, t1)."""
    w = df[(df["t"] >= t0) & (df["t"] < t1)]
    ev, last = [], {}
    for _, r in w.iterrows():
        for key in ("throttle_mask", "pstate"):
            v = r.get(key)
            if v is None or (isinstance(v, float) and np.isnan(v)):
                continue
            if key in last and v != last[key]:
                ev.append({"t": round(float(r["t"]), 3), "signal": key, "from": _fmt(key, last[key]),
                           "to": _fmt(key, v)})  # fmt: skip
            last[key] = v
    return ev


def _fmt(key: str, v: Any) -> Any:
    if key == "throttle_mask":
        from capdrift.telemetry import decode_throttle

        return decode_throttle(int(v)) or ["none"]
    return int(v)


def window_stats(df: pd.DataFrame, t0: float, t1: float) -> dict[str, Any]:
    w = df[(df["t"] >= t0) & (df["t"] < t1)]
    out: dict[str, Any] = {"t": [round(t0, 2), round(t1, 2)], "samples": int(len(w))}
    for c in SIGNALS:
        if c in w and w[c].notna().any():
            out[c] = round(float(w[c].median()), 2)
    if {"power_w", "power_limit_w"} <= set(w) and len(w):
        ratio = (w["power_w"] / w["power_limit_w"]).dropna()
        if len(ratio):
            out["power_over_limit_median"] = round(float(ratio.median()), 3)
            out["frac_at_limit"] = round(float((ratio > 0.95).mean()), 3)
    return out


def response_time(df: pd.DataFrame, cp: dict, col: str, settle_s: float = 10.0,
                  t_end: float | None = None) -> float | None:  # fmt: skip
    """Seconds from the limit change until `col` first covers 90 % of its step."""
    t_c = cp["t_after"]
    t_end = df["t"].iloc[-1] if t_end is None else t_end
    pre = df[(df["t"] < cp["t_before"] + 1e-9) & (df["t"] >= cp["t_before"] - settle_s)][col].median()
    post_w = df[(df["t"] >= t_end - settle_s) & (df["t"] <= t_end)][col]
    if post_w.empty or pd.isna(pre):
        return None
    post = post_w.median()
    if abs(post - pre) < 1e-6:
        return 0.0
    target = pre + 0.9 * (post - pre)
    after = df[df["t"] >= t_c]
    hit = after[(after[col] >= target) if post > pre else (after[col] <= target)]
    return None if hit.empty else round(float(hit["t"].iloc[0] - t_c), 3)


def host_around(host: pd.DataFrame, t_wall: float, span_s: float = 120) -> list[dict]:
    if host.empty or "t_wall" not in host:
        return []
    h = host[(host["t_wall"] > t_wall - span_s) & (host["t_wall"] < t_wall + span_s)]
    cols = [c for c in ("t_wall", "power_source", "power_mode", "overlay_ac", "overlay_dc",
                        "overlay_effective", "battery_percent") if c in h]  # fmt: skip
    rows = h[cols].to_dict("records")
    for r in rows:
        r["dt_s"] = round(r.pop("t_wall") - t_wall, 1)
    return rows


def smi_power_lines(text: str) -> list[str]:
    keep = re.compile(r"(Power Limit|Power Draw|Power Management|Performance State|Clocks Event|"
                      r"SW Power Cap|HW Slowdown|Thermal|Power Brake|Graphics|SM  |Memory  )")  # fmt: skip
    return [ln.strip() for ln in text.splitlines() if keep.search(ln)]


def analyse_trace(tr: dict[str, Any], window_s: float = 10.0) -> dict[str, Any]:
    df = tr["df"]
    load_t = tr["load_start"] - df["t_wall"].iloc[0] if tr["load_start"] else None
    dts = np.diff(df["t"].to_numpy())
    res: dict[str, Any] = {
        "name": tr["name"], "label_typed_by_user": tr["label"],
        "t_wall_start": utc(df["t_wall"].iloc[0]), "t_wall_end": utc(df["t_wall"].iloc[-1]),
        "duration_s": round(float(df["t"].iloc[-1]), 2), "samples": int(len(df)),
        "sample_interval_ms": {"median": round(float(np.median(dts)) * 1e3, 1),
                               "max": round(float(dts.max()) * 1e3, 1)},
        "load_start_s": None if load_t is None else round(load_t, 2),
        "static": {k: tr["header"].get(k) for k in ("name", "driver", "power_limit_default_w",
                                                     "power_limit_range_w", "max_sm_clock_mhz")},
        "limit_first": float(df["power_limit_w"].dropna().iloc[0]),
        "limit_last": float(df["power_limit_w"].dropna().iloc[-1]),
        "limit_values_s": {str(k): round(float(v), 2) for k, v in
                           df.groupby("power_limit_w")["t"].count().mul(np.median(dts)).items()},
        "host_state_records": int(len(tr["host"])),
    }  # fmt: skip
    if load_t is not None:
        res["idle"] = window_stats(df, 0, load_t)
        res["load"] = window_stats(df, load_t + 5, df["t"].iloc[-1] + 1)
    cps = change_points(df)
    t_end = float(df["t"].iloc[-1])
    out = []
    for k, cp in enumerate(cps):
        nxt = cps[k + 1]["t_before"] if k + 1 < len(cps) else t_end
        c = dict(cp)
        c["utc_after"] = utc(cp["t_wall_after"])
        c["timing_uncertainty_s"] = round(cp["t_after"] - cp["t_before"], 3)
        if load_t is not None:
            c["s_since_load_start"] = round(cp["t_after"] - load_t, 3)
        c["before_window"] = window_stats(df, cp["t_before"] - window_s, cp["t_before"] + 1e-9)
        c["after_window"] = window_stats(df, cp["t_after"], min(cp["t_after"] + window_s, nxt))
        c["events_before"] = discrete_events(df, cp["t_before"] - window_s, cp["t_after"] + 1e-9)
        c["events_after"] = discrete_events(df, cp["t_after"], min(cp["t_after"] + window_s, nxt))
        c["response_s"] = {col: response_time(df, cp, col, t_end=nxt)
                           for col in ("power_w", "sm_clock_mhz", "mem_clock_mhz")}  # fmt: skip
        c["host_state"] = host_around(tr["host"], cp["t_wall_after"])
        out.append(c)
    res["limit_changes"] = out
    if not tr["host"].empty and "power_source" in tr["host"]:
        h = tr["host"]
        res["host_observed"] = {
            "power_source": sorted(h["power_source"].dropna().astype(str).unique().tolist()),
            "power_mode": sorted(h["power_mode"].dropna().astype(str).unique().tolist()),
        }
    res["nvidia_smi"] = {k: smi_power_lines(v) for k, v in tr["smi"].items()}
    return res


def chronology(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for r in sorted(results, key=lambda r: r["t_wall_start"]):
        rows.append({"trace": r["name"], "label": r["label_typed_by_user"],
                     "start": r["t_wall_start"], "end": r["t_wall_end"],
                     "limit_first": r["limit_first"], "limit_last": r["limit_last"],
                     "changes": len(r["limit_changes"])})  # fmt: skip
    for a, b in zip(rows, rows[1:], strict=False):
        b["gap_from_previous_s"] = round(
            (dt.datetime.fromisoformat(b["start"].rstrip("Z"))
             - dt.datetime.fromisoformat(a["end"].rstrip("Z"))).total_seconds(), 1)  # fmt: skip
        b["limit_changed_between_traces"] = a["limit_last"] != b["limit_first"]
    return rows


def plot(tr: dict[str, Any], res: dict[str, Any], out: Path) -> str:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    df = tr["df"]
    fig, ax = plt.subplots(4, 1, figsize=(10, 9), sharex=True)
    ax[0].plot(df["t"], df["power_w"], lw=0.6, label="power")
    ax[0].plot(df["t"], df["power_limit_w"], lw=1.2, label="enforced limit")
    ax[0].set_ylabel("W")
    ax[0].legend(loc="upper left")
    ax[1].plot(df["t"], df["sm_clock_mhz"], lw=0.6)
    ax[1].set_ylabel("SM MHz")
    ax[2].plot(df["t"], df["mem_clock_mhz"], lw=0.6)
    ax[2].set_ylabel("mem MHz")
    ax[3].plot(df["t"], df["temp_c"], lw=0.8)
    ax[3].set_ylabel("°C")
    ax[3].set_xlabel("s since trace start")
    for a in ax:
        if res.get("load_start_s") is not None:
            a.axvline(res["load_start_s"], color="grey", ls="--", lw=0.8)
        for c in res["limit_changes"]:
            a.axvline(c["t_after"], color="red", lw=0.8)
    ax[0].set_title(f"{res['name']} (typed label: {res['label_typed_by_user']}); "
                    "dashed = load start, red = limit change")  # fmt: skip
    fig.tight_layout()
    path = out / f"{res['name']}.png"
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path.name


def render(results: list[dict[str, Any]], chron: list[dict[str, Any]], figs: list[str]) -> str:
    L = ["# Power-limit characterisation", "",
         "Hardware characterisation only: these traces say nothing about inference "
         "performance or SLOs. Labels were typed by the user; host state is shown only "
         "where it was measured.", "", "## Chronology", "",
         "| trace | typed label | start (UTC) | limit first→last (W) | changes | gap (s) | changed between traces |",
         "| --- | --- | --- | --- | --- | --- | --- |"]  # fmt: skip
    for c in chron:
        L.append(f"| {c['trace']} | {c['label']} | {c['start']} | {c['limit_first']:g}→{c['limit_last']:g} | "
                 f"{c['changes']} | {c.get('gap_from_previous_s', '')} | {c.get('limit_changed_between_traces', '')} |")
    for r in results:
        L += ["", f"## {r['name']}", "", "```json",
              json.dumps({k: v for k, v in r.items() if k != "limit_changes"}, indent=1), "```"]  # fmt: skip
        for i, c in enumerate(r["limit_changes"]):
            L += ["", f"### Limit change {i + 1}: {c['before']:g} W → {c['after']:g} W at {c['utc_after']}", "",
                  f"- bracketed between t = {c['t_before']:.3f} s and {c['t_after']:.3f} s "
                  f"(uncertainty {c['timing_uncertainty_s']} s)"
                  + (f"; {c['s_since_load_start']:.2f} s after load start" if "s_since_load_start" in c else ""),
                  f"- response to 90 % of the new level (s): {c['response_s']}",
                  "", "```json", json.dumps({k: c[k] for k in ("before_window", "after_window",
                                                              "events_before", "events_after", "host_state")},
                                            indent=1), "```"]  # fmt: skip
    L += [""] + [f"![{f}]({f})" for f in figs]
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("traces", type=Path, nargs="+")
    p.add_argument("--out", type=Path, default=Path("power_probe/report"))
    p.add_argument("--window-s", type=float, default=10.0)
    a = p.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    trs = [load_trace(t) for t in a.traces]
    results = [analyse_trace(t, a.window_s) for t in trs]
    chron = chronology(results)
    figs = [plot(t, r, a.out) for t, r in zip(trs, results, strict=True)]
    (a.out / "power_report.json").write_text(json.dumps({"chronology": chron, "traces": results},
                                                        indent=1, default=float))  # fmt: skip
    (a.out / "power_report.md").write_text(render(results, chron, figs))
    for c in chron:
        print(json.dumps(c))
    for r in results:
        for c in r["limit_changes"]:
            print(f"{r['name']}: {c['before']:g}→{c['after']:g} W at {c['utc_after']} "
                  f"(t={c['t_after']:.2f} s, {c.get('s_since_load_start', 'n/a')} s after load start, "
                  f"±{c['timing_uncertainty_s']} s); response {c['response_s']}")  # fmt: skip
    print(f"report: {a.out / 'power_report.md'}")


if __name__ == "__main__":
    main()
