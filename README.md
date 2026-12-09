# Capacity drift and SLO scheduling for LLM serving (working title)

A measurement-first research project on GPU inference scheduling. The question:
when a GPU's effective capacity changes at runtime (power and thermal limits,
contention), do SLO-aware schedulers lose deadlines they could have kept, and
can hardware telemetry help them anticipate it? No algorithm is chosen until
the measurements show an opportunity.

| Document | What it is |
| --- | --- |
| [docs/RESEARCH_DIRECTION.md](docs/RESEARCH_DIRECTION.md) | Literature review, critique, hypotheses H1/H1b with failure conditions, fallbacks |
| [docs/EXPERIMENT_PROTOCOL.md](docs/EXPERIMENT_PROTOCOL.md) | Phase 0 and E0: definitions, run order, oracle, impact-based gates, benchmarks, data policy |
| [experiments/LOG.md](experiments/LOG.md) | Append-only experiment log, including failed hypotheses |
| [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md) | Original plan (partly superseded) |

**Status:** Phase 0 and E0 tooling ready and tested without a GPU. No GPU
measurements yet.

## Tooling (`capdrift`)

| Command | What it does |
| --- | --- |
| `capdrift-run CONFIG --var NAME=VALUE …` | One experiment: vLLM + step logger + NVML sampler + optional disturbance + AIPerf load; keeps every raw file |
| `capdrift-e0 RUN --calibrate` | Fit the step cost model on a calibration run |
| `capdrift-e0 RUN --reference CAL_RUN` | Capacity trace, drift, lead/lag, added predictive value of telemetry, clock elasticity, SLO impact |
| `capdrift-telemetry` | 50 ms NVML sampler (clocks, power, temperature, throttle reasons) |
| `capdrift-disturb` | Predictable (fixed schedule) or unpredictable (random) GPU contention |

Pinned: vLLM 0.35.0 (in `.venv`) and AIPerf 0.14.0 (in `.venv-aiperf`; their dependencies conflict, and AIPerf only talks to vLLM over HTTP). Step timing comes from vLLM's own CUDA-event
iteration records through a stat-logger plugin; vLLM's scheduler is not modified.

## Quick start (WSL2 or Linux with an NVIDIA GPU)

```bash
bash scripts/phase0_check.sh --smoke
```

Then follow the run order in docs/EXPERIMENT_PROTOCOL.md §4.2, for example:

```bash
source .venv/bin/activate
capdrift-run configs/e0/01_calibration.yaml --var MODEL=meta-llama/Llama-3.1-8B-Instruct \
  --var POWER_SOURCE=ac --var POWER_MODE=best-performance --var AMBIENT="desk, ~22C"
capdrift-e0 runs/<calibration run> --calibrate
```

## Hardware

Development: NVIDIA GeForce RTX 5090 Laptop GPU (24 GB), WSL2. Validation on at
least one non-laptop GPU is required before any claim is made.
