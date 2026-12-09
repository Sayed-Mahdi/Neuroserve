#!/usr/bin/env bash
# Probe the GPU's enforced power limit and clocks under a fixed matmul load, in the
# power setting you are currently in. Read-only: changes no settings.
#
#   bash scripts/power_probe.sh <label>        e.g. ac_best-performance, battery_balanced
#
# Run it once per Windows power mode / power source you want to compare. Each run:
# 20 s idle, 120 s under load, then a summary. Output: power_probe/<time>_<label>/.
set -euo pipefail
LABEL=${1:?usage: power_probe.sh <label>}
OUT="power_probe/$(date -u +%Y%m%dT%H%M%SZ)_$LABEL"
mkdir -p "$OUT"
# shellcheck disable=SC1091
source .venv/bin/activate
nvidia-smi -q -d POWER,CLOCK,TEMPERATURE,PERFORMANCE > "$OUT/nvidia-smi-before.txt"
# Measured Windows power source and power mode (the label above is only what you typed).
capdrift-hoststate --once > "$OUT/host_before.json" || true
capdrift-hoststate --out "$OUT/host.jsonl" --interval-s 2 --duration-s 150 &
HPID=$!
capdrift-telemetry --out "$OUT/telemetry.jsonl" --interval-ms 50 --duration-s 145 &
TPID=$!
sleep 20
capdrift-disturb --mode preheat --duration-s 120 --out "$OUT/load.jsonl"
wait $TPID
kill $HPID 2>/dev/null || true; wait $HPID 2>/dev/null || true
nvidia-smi -q -d POWER,CLOCK,TEMPERATURE,PERFORMANCE > "$OUT/nvidia-smi-after.txt"
capdrift-hoststate --once > "$OUT/host_after.json" || true
python - "$OUT" "$LABEL" <<'PY'
import json, sys, statistics as st
out, label = sys.argv[1], sys.argv[2]
rows = [json.loads(l) for l in open(f"{out}/telemetry.jsonl")]
s = [r for r in rows if r.get("type") == "sample"]
t0 = s[0]["t_mono"]
load = [r for r in s if r["t_mono"] - t0 > 25]
first, last = load[: len(load) // 6], load[-len(load) // 6 :]
def med(rs, k):
    v = [r[k] for r in rs if r.get(k) is not None]
    return round(st.median(v), 1) if v else None
summary = {"label": label}
for k in ("power_limit_w", "power_w", "sm_clock_mhz", "mem_clock_mhz", "temp_c"):
    summary[k] = {"first_20s": med(first, k), "last_20s": med(last, k),
                  "min": min((r[k] for r in load if r.get(k) is not None), default=None),
                  "max": max((r[k] for r in load if r.get(k) is not None), default=None)}
summary["throttle_reasons"] = sorted({t for r in load for t in r.get("throttle", [])})
for tag in ("before", "after"):
    try:
        h = json.load(open(f"{out}/host_{tag}.json"))
        summary[f"host_{tag}"] = {k: h.get(k) for k in ("available", "power_source", "power_mode", "battery_percent")}
    except Exception:
        summary[f"host_{tag}"] = None
json.dump(summary, open(f"{out}/summary.json", "w"), indent=2)
print(json.dumps(summary, indent=2))
PY
echo "saved: $OUT"
