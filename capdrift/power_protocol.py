"""Reproducibility protocol for the GPU power limit vs Windows power source and power mode.

One continuous recording: NVML at 50 ms and the Windows host state at ~2 s run for
the whole session. You switch the power mode when prompted, and the tool *measures*
that the host actually reached the requested state before it counts the step. This gives:

- the enforced limit per (source, mode), with repeats in counterbalanced order
  (default A B B A), so time, temperature and order are not confused with mode;
- the lag from the host's mode change to the NVML limit change;
- an "as found" step first (nothing touched) and an optional soak at the end
  (long load, nothing touched) to see whether the limit changes on its own.

Read-only on the GPU. It never changes a Windows setting itself.

    capdrift-power-repro                       # AC best performance / balanced, ABBA
    capdrift-power-repro --battery             # add a battery step at the end
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from capdrift import hoststate

MODES = {"A": ("ac", "best_performance"), "B": ("ac", "balanced")}
SETTINGS_HINT = {
    "best_performance": "Settings > System > Power & battery > Power mode: Best performance",
    "balanced": "Settings > System > Power & battery > Power mode: Balanced",
    "best_power_efficiency": "Settings > System > Power & battery > Power mode: Best power efficiency",
}


class Session:
    def __init__(self, out: Path):
        self.out = out
        self.events = open(out / "events.jsonl", "w", buffering=1)

    def event(self, name: str, **kw: Any) -> None:
        rec = {"event": name, "t_wall": time.time(), **kw}
        self.events.write(json.dumps(rec) + "\n")
        print(f"[{dt.datetime.now().strftime('%H:%M:%S')}] {name} {kw if kw else ''}", flush=True)

    def smi(self, tag: str) -> None:
        txt = subprocess.run(["nvidia-smi", "-q", "-d", "POWER,CLOCK,PERFORMANCE"],
                             capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout  # fmt: skip
        (self.out / f"nvidia-smi_{tag}.txt").write_text(txt)

    def phase(self, step: str, idle_s: float, load_s: float, cool_s: float) -> None:
        self.smi(f"{step}_start")
        self.event("idle_start", step=step)
        time.sleep(idle_s)
        self.event("load_start", step=step)
        subprocess.run([sys.executable, "-m", "capdrift.disturb", "--mode", "preheat",
                        "--duration-s", str(load_s), "--out", str(self.out / f"load_{step}.jsonl")],
                       check=True, stdin=subprocess.DEVNULL)  # fmt: skip
        self.event("load_end", step=step)
        time.sleep(cool_s)
        self.event("cool_end", step=step)
        self.smi(f"{step}_end")


def wait_for_host(target: tuple[str, str], timeout_s: float) -> dict[str, Any] | None:
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        h = hoststate.snapshot()
        if h.get("available") and (h.get("power_source"), h.get("power_mode")) == target:
            return h
        time.sleep(2)
    return None


def run(a: argparse.Namespace) -> Path:
    out = a.out or Path("power_probe") / (dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ") + "_repro")
    out.mkdir(parents=True)
    h0 = hoststate.snapshot()
    (out / "host_initial.json").write_text(json.dumps(h0, indent=2))
    if not h0.get("available"):
        raise SystemExit(f"cannot read the Windows host state ({h0.get('reason')}); this protocol needs WSL")
    plan = [("as_found", None)] + [(f"{i:02d}_{c}", MODES[c]) for i, c in enumerate(a.order, 1)]
    if a.battery:
        plan.append((f"{len(plan):02d}_battery", ("battery", "balanced")))
    (out / "plan.json").write_text(json.dumps({"args": {k: str(v) for k, v in vars(a).items()},
                                               "plan": plan}, indent=2))  # fmt: skip
    s = Session(out)
    telem = subprocess.Popen([sys.executable, "-m", "capdrift.telemetry", "--out",
                              str(out / "telemetry.jsonl"), "--interval-ms", "50"],
                             stdin=subprocess.DEVNULL)  # fmt: skip
    poller = hoststate.Poller(out / "host.jsonl", interval_s=a.host_interval_s)
    poller.start()
    s.event("recording_started", host=(h0.get("power_source"), h0.get("power_mode")))
    try:
        for step, target in plan:
            if target is not None:
                src, mode = target
                how = SETTINGS_HINT.get(mode, mode)
                plug = "Plug in the charger" if src == "ac" else "Unplug the charger"
                s.event("prompt_shown", step=step, target=list(target))
                input(f"\n>>> {step}: {plug}; set {how}.\n    Leave any OEM/vendor app mode unchanged. "
                      "Press Enter when done... ")  # fmt: skip
                s.event("user_confirmed", step=step)
                h = wait_for_host(target, a.verify_timeout_s)
                if h is None:
                    s.event("host_not_verified", step=step, target=list(target))
                    if input("    Host does not report that state. Record anyway as UNVERIFIED? [y/N] ").lower() != "y":
                        s.event("step_skipped", step=step)
                        continue
                else:
                    s.event("host_verified", step=step, source=h["power_source"], mode=h["power_mode"],
                            overlay=h.get("overlay_effective"))  # fmt: skip
                s.event("settle_start", step=step)
                time.sleep(a.settle_s)
            s.phase(step, a.idle_s, a.load_s, a.cool_s)
        if a.soak_s > 0:
            s.event("soak_note", text="nothing touched during the soak")
            s.phase("soak", a.idle_s, a.soak_s, a.cool_s)
    except KeyboardInterrupt:
        s.event("interrupted")
    finally:
        s.event("recording_stopping")
        telem.terminate()
        telem.wait(30)
        poller.stop()
        s.events.close()
    report = analyse(out)
    print(json.dumps(report["steps"], indent=1))
    print(f"saved: {out}")
    return out


def analyse(out: Path) -> dict[str, Any]:
    """Per step: verified host state, the limit during idle and load, and the mode→limit lag."""
    import pandas as pd

    from capdrift.analysis.power import change_points, load_trace, utc

    tr = load_trace(out / "telemetry.jsonl")
    df = tr["df"]
    host = pd.DataFrame(hoststate_rows(out / "host.jsonl"))
    ev = [json.loads(x) for x in (out / "events.jsonl").read_text().splitlines() if x.strip()]
    cps = change_points(df)
    steps: dict[str, dict[str, Any]] = {}
    for e in ev:
        if "step" in e:
            steps.setdefault(e["step"], {"step": e["step"]})[e["event"]] = e["t_wall"]
            for k in ("source", "mode", "target"):
                if k in e:
                    steps[e["step"]][k] = e[k]

    def lim(t0: float, t1: float) -> dict[str, Any]:
        w = df[(df["t_wall"] >= t0) & (df["t_wall"] < t1)]["power_limit_w"].dropna()
        return {} if w.empty else {"median": float(w.median()), "min": float(w.min()), "max": float(w.max())}

    rows = []
    for st in steps.values():
        if "load_start" not in st:
            rows.append({**{k: v for k, v in st.items() if not isinstance(v, float)}, "measured": False})
            continue
        t_prompt = st.get("prompt_shown", st.get("idle_start"))
        r = {"step": st["step"], "target": st.get("target"),
             "host_verified": "host_verified" in st,
             "host_source": st.get("source"), "host_mode": st.get("mode"),
             "limit_idle_w": lim(st["idle_start"], st["load_start"]),
             "limit_load_w": lim(st["load_start"] + 5, st["load_end"]),
             "limit_changes_in_step": [
                 {"utc": utc(c["t_wall_after"]), "before": c["before"], "after": c["after"],
                  "s_after_prompt": round(c["t_wall_after"] - t_prompt, 2),
                  "s_after_load_start": round(c["t_wall_after"] - st["load_start"], 2)}
                 for c in cps if t_prompt <= c["t_wall_after"] < st.get("cool_end", float("inf"))]}  # fmt: skip
        if not host.empty and st.get("target"):
            tgt = tuple(st["target"])
            hit = host[(host["t_wall"] >= t_prompt)
                       & (host[["power_source", "power_mode"]].apply(tuple, axis=1) == tgt)]  # fmt: skip
            if not hit.empty:
                t_host = float(hit["t_wall"].iloc[0])
                r["host_reached_target_utc"] = utc(t_host)
                after = [c for c in cps if c["t_wall_after"] >= t_host - a_host_res(host)]
                if after and after[0]["t_wall_after"] < st.get("cool_end", float("inf")):
                    r["lag_host_to_limit_s"] = round(after[0]["t_wall_after"] - t_host, 2)
        rows.append(r)
    by_target: dict[str, list[float]] = {}
    for r in rows:
        if r.get("measured", True) and r.get("target") and r.get("host_verified") and r["limit_load_w"]:
            by_target.setdefault(str(tuple(r["target"])), []).append(r["limit_load_w"]["median"])
    report = {"steps": rows, "load_limit_by_verified_target_w": by_target,
              "reproducible_within_target": {k: len(set(v)) == 1 for k, v in by_target.items() if len(v) > 1},
              "all_limit_changes": [{"utc": utc(c["t_wall_after"]), "before": c["before"], "after": c["after"]}
                                    for c in cps]}  # fmt: skip
    (out / "protocol_report.json").write_text(json.dumps(report, indent=1, default=float))
    return report


def a_host_res(host) -> float:
    """Host-state sampling interval: a limit change this close before the first host record
    showing the new mode may still have been caused by it."""
    t = host["t_wall"].diff().dropna()
    return float(t.median()) if len(t) else 0.0


def hoststate_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", type=Path)
    p.add_argument("--order", default="ABBA", help="A = AC best performance, B = AC balanced")
    p.add_argument("--battery", action="store_true", help="add a battery + balanced step at the end")
    p.add_argument("--settle-s", type=float, default=60.0, help="idle after the host is verified")
    p.add_argument("--idle-s", type=float, default=20.0)
    p.add_argument("--load-s", type=float, default=120.0)
    p.add_argument("--cool-s", type=float, default=20.0)
    p.add_argument("--soak-s", type=float, default=600.0, help="final long load, nothing touched; 0 to skip")
    p.add_argument("--host-interval-s", type=float, default=2.0)
    p.add_argument("--verify-timeout-s", type=float, default=90.0)
    p.add_argument("--analyse", type=Path, help="only re-analyse an existing protocol directory")
    a = p.parse_args(argv)
    if a.analyse:
        print(json.dumps(analyse(a.analyse), indent=1, default=float))
        return
    if set(a.order) - set(MODES):
        raise SystemExit(f"--order may only use {sorted(MODES)}")
    run(a)


if __name__ == "__main__":
    main()
