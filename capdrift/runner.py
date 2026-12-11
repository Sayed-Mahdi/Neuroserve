"""Run one E0 experiment from a YAML config and keep everything it produced.

One run = vLLM server + step logger + NVML sampler + optional disturbance +
an AIPerf load. The run directory holds the exact config, the environment,
every raw file, and a manifest with timestamps and exit codes. Nothing is
deleted on failure: a failed run is still a logged run.

    capdrift-run configs/e0/e0a_decode_sustained.yaml --repeat 1

Runs go to `runs/<UTC timestamp>_<name>_r<repeat>/`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

import yaml

from capdrift import hoststate

REQUIRED_CONDITIONS = ("power_source", "power_mode", "ambient_note")
REPO = Path(__file__).resolve().parents[1]


def tool(name: str) -> str:
    """Path of the `vllm` or `aiperf` executable.

    They live in different virtual environments (their dependencies conflict):
    vLLM next to this Python (.venv), AIPerf in .venv-aiperf. Override with
    CAPDRIFT_VLLM_BIN / CAPDRIFT_AIPERF_BIN.
    """
    override = os.environ.get(f"CAPDRIFT_{name.upper()}_BIN")
    candidates = [
        override,
        str(Path(sys.executable).parent / name),
        str(REPO / f".venv-{name}" / "bin" / name),
        shutil.which(name),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return name


def _sh(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout
    except Exception as exc:  # noqa: BLE001
        return f"<failed: {exc!r}>"


def capture_environment(run_dir: Path, repo: Path) -> dict[str, Any]:
    (run_dir / "env").mkdir(exist_ok=True)
    (run_dir / "env" / "nvidia-smi-q.txt").write_text(_sh(["nvidia-smi", "-q"]))
    (run_dir / "env" / "pip-freeze.txt").write_text(_sh([sys.executable, "-m", "pip", "freeze"]))
    git_sha = _sh(["git", "-C", str(repo), "rev-parse", "HEAD"]).strip()
    dirty = bool(_sh(["git", "-C", str(repo), "status", "--porcelain"]).strip())
    env = {
        "git_sha": git_sha,
        "git_dirty": dirty,
        "python": sys.version,
        "platform": platform.platform(),
        "kernel": Path("/proc/version").read_text().strip() if Path("/proc/version").exists() else None,
        "cpu": next(
            (
                line.split(":", 1)[1].strip()
                for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")
            ),
            None,
        )
        if Path("/proc/cpuinfo").exists()
        else None,
    }
    for pkg in ("vllm", "torch", "pandas", "nvidia-ml-py"):
        try:
            from importlib.metadata import version

            env[f"{pkg}_version"] = version(pkg)
        except Exception:  # noqa: BLE001
            env[f"{pkg}_version"] = None
    env["vllm_bin"] = tool("vllm")
    env["aiperf_bin"] = tool("aiperf")
    env["aiperf_version"] = _sh([tool("aiperf"), "--version"]).strip()[-200:] or None
    return env


def wait_for_health(url: str, timeout_s: float, proc: subprocess.Popen) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(2)
    return False


def stop(proc: subprocess.Popen | None, timeout_s: float = 30) -> int | None:
    if proc is None:
        return None
    if proc.poll() is None:
        proc.send_signal(signal.SIGINT)
        try:
            proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
    return proc.returncode


def compress_jsonl(run_dir: Path) -> None:
    for p in run_dir.rglob("*.jsonl"):
        with open(p, "rb") as src, gzip.open(str(p) + ".gz", "wb") as dst:
            shutil.copyfileobj(src, dst)
        p.unlink()


def render_config(text: str, variables: dict[str, str]) -> str:
    """Substitute ${NAME} placeholders; refuse to run with any left unset."""
    for k, v in variables.items():
        text = text.replace("${" + k + "}", v)
    left = sorted(set(re.findall(r"\$\{([A-Z0-9_]+)\}", text)))
    if left:
        raise SystemExit(f"config needs --var for: {', '.join(left)}")
    return text


def run(
    cfg_path: Path,
    repeat: int,
    runs_root: Path,
    dry_run: bool = False,
    variables: dict[str, str] | None = None,
    allow_condition_mismatch: bool = False,
) -> Path:
    text = render_config(cfg_path.read_text(), variables or {})
    cfg = yaml.safe_load(text)
    missing = [k for k in REQUIRED_CONDITIONS if not cfg.get("conditions", {}).get(k)]
    if missing:
        raise SystemExit(
            f"config 'conditions' must record {missing}: they decide whether runs are comparable"
        )
    fake = cfg.get("engine", "vllm") == "fake"
    # Measure the host power state instead of trusting the typed conditions (LOG L012).
    host0 = hoststate.snapshot() if not dry_run else {"available": False, "reason": "dry run"}
    mismatches = hoststate.check_declared(cfg["conditions"], host0)
    if mismatches and not fake and not allow_condition_mismatch:
        raise SystemExit("declared conditions do not match the host:\n  " + "\n  ".join(mismatches)
                         + "\nfix the setting or the --var, or pass --allow-condition-mismatch")
    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    run_dir = runs_root / f"{stamp}_{cfg['name']}_r{repeat}"
    run_dir.mkdir(parents=True)
    (run_dir / "config.yaml").write_text(text)  # as run, placeholders filled
    repo = REPO
    manifest: dict[str, Any] = {
        "name": cfg["name"],
        "repeat": repeat,
        "config_path": str(cfg_path),
        "variables": variables or {},
        "conditions": cfg["conditions"],
        "env": capture_environment(run_dir, repo),
        "host_state": {"snapshots": [host0], "mismatches": mismatches,
                       "mismatch_allowed": bool(mismatches and (fake or allow_condition_mismatch))},
        "events": [],
    }

    def event(name: str, **kw: Any) -> None:
        manifest["events"].append({"event": name, "t_wall": time.time(), **kw})

    aff = cfg.get("cpu_affinity") or {}

    def pin(cmd: list[str], who: str) -> list[str]:
        """Restrict a process to CPU list `aff[who]` (e.g. "0-7") with taskset."""
        return ["taskset", "-c", str(aff[who]), *cmd] if aff.get(who) else cmd

    port = int(cfg["vllm"].get("port", 8000))
    seed = int(cfg.get("seed_base", 0)) + repeat
    if fake:  # pipeline test without a GPU; see capdrift/fake_engine.py
        vllm_cmd = [sys.executable, "-m", "capdrift.fake_engine", "--port", str(port),
                    *map(str, cfg["vllm"].get("args", []))]  # fmt: skip
    else:
        vllm_cmd = [
            tool("vllm"), "serve", cfg["model"]["name"],
            "--port", str(port),
            "--seed", str(seed),
            "--enable-logging-iteration-details",
            *map(str, cfg["vllm"].get("args", [])),
        ]  # fmt: skip
        if cfg["model"].get("revision"):
            vllm_cmd += ["--revision", cfg["model"]["revision"]]
    # One AIPerf invocation, or several in sequence ("phases", e.g. a calibration sweep).
    phases = cfg["aiperf"].get("phases") or [{"name": "main", "args": cfg["aiperf"]["args"]}]
    aiperf_cmds = []
    for i, ph in enumerate(phases):
        out = run_dir / "aiperf" if len(phases) == 1 else run_dir / "aiperf" / f"{i:02d}_{ph['name']}"
        aiperf_cmds.append([
            tool("aiperf"), "profile",
            "--model", cfg["model"]["name"],
            "--url", f"http://127.0.0.1:{port}",
            "--artifact-dir", str(out),
            "--random-seed", str(seed),
            "--ui-type", "simple",
            *(["--no-gpu-telemetry"] if fake else ["--gpu-telemetry", "pynvml"]),
            *map(str, cfg["aiperf"].get("common_args", [])),
            *map(str, ph["args"]),
        ])  # fmt: skip
    telem_cmd = [
        sys.executable, "-m", "capdrift.telemetry",
        "--out", str(run_dir / "telemetry.jsonl"),
        "--interval-ms", str(cfg.get("telemetry", {}).get("interval_ms", 50)),
    ]  # fmt: skip
    vllm_cmd = pin(vllm_cmd, "vllm")
    aiperf_cmds = [pin(c, "aiperf") for c in aiperf_cmds]
    manifest["commands"] = {"vllm": vllm_cmd, "aiperf": aiperf_cmds, "telemetry": telem_cmd,
                            "cpu_affinity": aff}  # fmt: skip
    dist = cfg.get("disturbance") or {"mode": "none"}
    dcmd = bcmd = None  # built here so that a dry run lists them too
    if dist["mode"] != "none":
        dcmd = [sys.executable, "-m", "capdrift.disturb", "--out",
                str(run_dir / "disturbance.jsonl"), "--seed", str(seed)]  # fmt: skip
        for k, v in dist.items():
            dcmd += [f"--{k.replace('_', '-')}", str(v)]
        manifest["commands"]["disturbance"] = dcmd
    bcfg = cfg.get("bursts")
    if bcfg:  # randomized prefill bursts (capdrift/bursts.py, LOG L027)
        bcmd = [sys.executable, "-m", "capdrift.bursts", "--out", str(run_dir / "bursts.jsonl"),
                "--seed", str(seed), "--url", f"http://127.0.0.1:{port}", "--model", cfg["model"]["name"]]  # fmt: skip
        for k, v in bcfg.items():
            bcmd += [f"--{k.replace('_', '-')}", str(v)]
        manifest["commands"]["bursts"] = bcmd
    if dry_run:
        (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
        print(json.dumps(manifest["commands"], indent=2))
        return run_dir

    env = dict(os.environ, CAPDRIFT_STEPLOG=str(run_dir / "steps.jsonl"))
    if fake:
        env["CAPDRIFT_FAKE_TELEMETRY"] = str(run_dir / "telemetry.jsonl")
    telem = vllm = disturb = bursts = None
    status = "failed"
    poller = hoststate.Poller(run_dir / "host.jsonl", interval_s=5.0)
    manifest["host_state"]["polling"] = host0.get("available", False) and poller.start()
    try:
        if not fake:
            telem = subprocess.Popen(telem_cmd)
            event("telemetry_started")
        with open(run_dir / "vllm.log", "w") as vlog:
            vllm = subprocess.Popen(vllm_cmd, env=env, stdout=vlog, stderr=subprocess.STDOUT)
        event("vllm_started")
        if not wait_for_health(f"http://127.0.0.1:{port}/health", 900, vllm):
            event("vllm_not_healthy", returncode=vllm.poll())
            raise RuntimeError("vLLM did not become healthy; see vllm.log")
        event("vllm_healthy")

        preheat_s = float(cfg.get("preheat_s", 0))
        if preheat_s > 0:
            event("preheat_start", seconds=preheat_s)
            subprocess.run(
                [sys.executable, "-m", "capdrift.disturb", "--mode", "preheat",
                 "--duration-s", str(preheat_s), "--out", str(run_dir / "preheat.jsonl")],
                check=True,
            )  # fmt: skip
            event("preheat_end")

        if dcmd:
            disturb = subprocess.Popen(pin(dcmd, "disturbance"))
            event("disturbance_started")

        if bcmd:
            bursts = subprocess.Popen(pin(bcmd, "bursts"))
            event("bursts_started")

        rcs = []
        with open(run_dir / "aiperf.log", "w") as alog:
            for i, cmd in enumerate(aiperf_cmds):
                event("load_start", phase=i)
                rc = subprocess.run(cmd, stdout=alog, stderr=subprocess.STDOUT).returncode
                event("load_end", phase=i, returncode=rc)
                rcs.append(rc)
        status = "ok" if all(rc == 0 for rc in rcs) else "aiperf_failed"
    except Exception as exc:  # noqa: BLE001
        manifest["error"] = repr(exc)
    finally:
        manifest["exit"] = {
            "disturbance": stop(disturb),
            "bursts": stop(bursts),
            "vllm": stop(vllm),
            "telemetry": stop(telem),
        }
        manifest["host_state"]["poll_records"] = poller.stop()
        host1 = hoststate.snapshot()
        manifest["host_state"]["snapshots"].append(host1)
        late = hoststate.check_declared(cfg["conditions"], host1)
        if late:
            manifest["host_state"]["mismatches"] += [f"at end: {m}" for m in late]
        manifest["status"] = status
        event("run_end")
        (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
        compress_jsonl(run_dir)
    print(f"{status}: {run_dir}")
    return run_dir


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("config", type=Path)
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--runs-root", type=Path, default=Path("runs"))
    p.add_argument("--dry-run", action="store_true", help="write the manifest and print commands")
    p.add_argument("--var", action="append", default=[], metavar="NAME=VALUE",
                   help="fill a ${NAME} placeholder in the config; repeatable")  # fmt: skip
    p.add_argument("--allow-condition-mismatch", action="store_true",
                   help="run even if the measured host power state differs from the declared one")  # fmt: skip
    a = p.parse_args(argv)
    variables = dict(v.split("=", 1) for v in a.var)
    run(a.config, a.repeat, a.runs_root, a.dry_run, variables, a.allow_condition_mismatch)


if __name__ == "__main__":
    main()
