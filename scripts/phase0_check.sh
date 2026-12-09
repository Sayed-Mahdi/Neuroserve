#!/usr/bin/env bash
# Phase 0 tooling check. Run from the repository root, in WSL2, plugged in.
#
#   bash scripts/phase0_check.sh            # environment, install, NVML, tools, tests
#   bash scripts/phase0_check.sh --smoke    # also a 2-minute vLLM smoke run
#
# It only reads hardware state. It never changes clocks, power limits or
# drivers. Output: phase0/<timestamp>/report.txt plus raw files next to it.
set -uo pipefail

STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT="phase0/$STAMP"
mkdir -p "$OUT"
REPORT="$OUT/report.txt"
log() { echo "$*" | tee -a "$REPORT"; }
section() { log ""; log "== $* =="; }
check() { # check <label> <command...>
  if out=$("${@:2}" 2>&1); then log "[ok]   $1: $(echo "$out" | head -1)"; else log "[FAIL] $1: $(echo "$out" | tail -1)"; fi
}

section "System"
log "date_utc: $STAMP"
log "kernel: $(cat /proc/version)"
grep -qi microsoft /proc/version && log "wsl: yes" || log "wsl: no (native Linux)"
log "cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs)"
log "ram: $(free -g | awk '/Mem:/{print $2" GiB"}')"
log "disk_free_home: $(df -h ~ | awk 'NR==2{print $4}')"
nvidia-smi -q > "$OUT/nvidia-smi-q.txt" 2>&1
nvidia-smi -q -d POWER,CLOCK,TEMPERATURE,PERFORMANCE > "$OUT/nvidia-smi-power-clock.txt" 2>&1
check "nvidia-smi" nvidia-smi --query-gpu=name,driver_version,memory.total,power.limit,power.max_limit,clocks.max.sm --format=csv,noheader

section "Python environment"
# Prefer uv (fast); fall back to python3 -m venv + pip if uv is not installed.
if command -v uv >/dev/null 2>&1; then
  log "[ok]   uv: $(uv --version)"
  [ -d .venv ] || uv venv --python 3.12 .venv >>"$OUT/install.log" 2>&1
  PIP=(uv pip install)
else
  log "[info] uv not found; using python3 -m venv and pip (slower)"
  [ -d .venv ] || python3 -m venv .venv >>"$OUT/install.log" 2>&1
  PIP=(.venv/bin/python -m pip install)
fi
if [ ! -f .venv/bin/activate ]; then
  log "[FAIL] could not create .venv (see $OUT/install.log)."
  log "       On Ubuntu, fix with:  sudo apt install python3.12-venv"
  log "       or install uv:        curl -LsSf https://astral.sh/uv/install.sh | sh"
  log "Stopping: the remaining checks need the environment."
  exit 1
fi
# shellcheck disable=SC1091
source .venv/bin/activate
[ "${PIP[0]}" = "uv" ] || python -m pip install -q --upgrade pip >>"$OUT/install.log" 2>&1
# vLLM and AIPerf have conflicting dependencies (huggingface-hub), so AIPerf gets
# its own environment, .venv-aiperf. The runner finds both.
log "installing capdrift + vllm==0.35.0 into .venv; this takes several minutes; log in $OUT/install.log"
if "${PIP[@]}" -e '.[vllm,dev]' >>"$OUT/install.log" 2>&1; then
  log "[ok]   install .venv (capdrift, vLLM)"
else
  log "[FAIL] install .venv. Last lines of $OUT/install.log:"
  tail -15 "$OUT/install.log" | tee -a "$REPORT"
  log "Stopping: the remaining checks need the packages."
  exit 1
fi
if command -v uv >/dev/null 2>&1; then
  [ -d .venv-aiperf ] || uv venv --python 3.12 .venv-aiperf >>"$OUT/install.log" 2>&1
  AIPERF_INSTALL=(uv pip install --python .venv-aiperf/bin/python aiperf==0.14.0)
else
  [ -d .venv-aiperf ] || python3 -m venv .venv-aiperf >>"$OUT/install.log" 2>&1
  AIPERF_INSTALL=(.venv-aiperf/bin/python -m pip install aiperf==0.14.0)
fi
if "${AIPERF_INSTALL[@]}" >>"$OUT/install.log" 2>&1; then
  log "[ok]   install .venv-aiperf (AIPerf)"
else
  log "[FAIL] install .venv-aiperf. Last lines of $OUT/install.log:"
  tail -15 "$OUT/install.log" | tee -a "$REPORT"
  exit 1
fi

section "CUDA, PyTorch, vLLM, AIPerf"
check "torch+cuda" python -c "import torch;assert torch.cuda.is_available();p=torch.cuda.get_device_properties(0);print(torch.__version__,'cuda',torch.version.cuda,p.name,'sm_%d%d'%(p.major,p.minor),round(p.total_memory/2**30,1),'GiB')"
check "vllm" python -c "import vllm;print(vllm.__version__)"
check "vllm step-log plugin registered" python -c "from importlib.metadata import entry_points as e;n=[x.name for x in e(group='vllm.stat_logger_plugins')];assert 'capdrift_steplog' in n,n;print(n)"
check "aiperf (.venv-aiperf)" .venv-aiperf/bin/aiperf --version

section "NVML telemetry (15 s idle, then 15 s under a matmul load)"
capdrift-telemetry --out "$OUT/telemetry_idle.jsonl" --interval-ms 50 --duration-s 15 2>>"$OUT/telemetry.log"
capdrift-telemetry --out "$OUT/telemetry_load.jsonl" --interval-ms 50 --duration-s 18 2>>"$OUT/telemetry.log" &
TPID=$!
sleep 1
capdrift-disturb --mode preheat --duration-s 15 --out "$OUT/load.jsonl" 2>>"$OUT/telemetry.log"
wait $TPID
python - "$OUT" <<'EOF' | tee -a "$REPORT"
import json, sys, statistics as st
out = sys.argv[1]
def load(name):
    rows = [json.loads(l) for l in open(f"{out}/{name}")]
    hdr = rows[0]; foot = rows[-1]; s = [r for r in rows if r.get("type") == "sample"]
    return hdr, foot, s
hdr, foot, idle = load("telemetry_idle.jsonl")
_, foot2, busy = load("telemetry_load.jsonl")
print("static:", {k: hdr.get(k) for k in ("name", "driver", "max_sm_clock_mhz", "power_limit_default_w", "power_limit_range_w")})
print("unsupported fields:", foot2.get("unsupported"))
dt = [b["t_mono"] - a["t_mono"] for a, b in zip(busy, busy[1:])]
print(f"achieved interval: median {st.median(dt)*1000:.1f} ms, max {max(dt)*1000:.1f} ms")
for k in ("sm_clock_mhz", "mem_clock_mhz", "power_w", "power_limit_w", "temp_c"):
    a = [r[k] for r in idle if r.get(k) is not None]; b = [r[k] for r in busy if r.get(k) is not None]
    if a and b:
        print(f"{k:15s} idle median {st.median(a):8.1f} | load median {st.median(b):8.1f}  min {min(b):8.1f}  max {max(b):8.1f}")
    else:
        print(f"{k:15s} NOT AVAILABLE")
reasons = sorted({t for r in busy for t in r.get("throttle", [])})
print("throttle reasons seen under load:", reasons or "none")
EOF

section "Profilers"
check "nsys" nsys --version
check "ncu" ncu --version

section "Unit tests"
check "pytest" python -m pytest -q

if [ "${1:-}" = "--smoke" ]; then
  section "vLLM smoke run (Qwen2.5-0.5B, ~3 min)"
  capdrift-run configs/e0/00_smoke.yaml --runs-root "$OUT/runs" \
    --var POWER_SOURCE="${POWER_SOURCE:-unknown}" --var POWER_MODE="${POWER_MODE:-unknown}" \
    --var AMBIENT="${AMBIENT:-unknown}" 2>&1 | tail -1 | tee -a "$REPORT"
  RUN=$(ls -d "$OUT"/runs/* | tail -1)
  python - "$RUN" <<'EOF' | tee -a "$REPORT"
import gzip, json, sys
run = sys.argv[1]
rows = [json.loads(l) for l in gzip.open(f"{run}/steps.jsonl.gz", "rt") if '"iter"' in l]
timed = [r for r in rows if r.get("elapsed_ms")]
print(f"step rows: {len(rows)}, with GPU elapsed_ms: {len(timed)}")
if timed:
    e = sorted(r["elapsed_ms"] for r in timed)
    print(f"elapsed_ms p50 {e[len(e)//2]:.2f}  p99 {e[int(len(e)*0.99)]:.2f}")
EOF
fi

section "Done"
log "Report: $REPORT"
log "Send the report back (it has no personal data beyond hardware and OS versions)."
