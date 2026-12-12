# Capacity drift and SLO scheduling for LLM serving (working title)

A measurement-first research project on GPU inference scheduling. The question:
when a GPU's effective capacity changes at runtime (power and thermal limits,
contention), do SLO-aware schedulers lose deadlines they could have kept, and
can hardware telemetry help them anticipate it? No algorithm is chosen until
the measurements show an opportunity.

**Project lead:** [Sayed Mahdi](https://github.com/Sayed-Mahdi). Implementation and analysis
were assisted by Claude (Anthropic), an AI assistant; see [Contributions](#contributions).

| Document | What it is |
| --- | --- |
| [docs/RESEARCH_DIRECTION.md](docs/RESEARCH_DIRECTION.md) | Literature review, critique, hypotheses H1/H1b with failure conditions, fallbacks; §9: what the first measurements changed, candidate hypothesis H4 |
| [docs/DECISION_CRITERIA.md](docs/DECISION_CRITERIA.md) | Pre-registered criteria for continuing, pivoting or stopping each line of work |
| [docs/EXPERIMENT_PROTOCOL.md](docs/EXPERIMENT_PROTOCOL.md) | Phase 0 and E0: definitions, run order, oracle, impact-based gates, benchmarks, data policy |
| [experiments/LOG.md](experiments/LOG.md) | Append-only experiment log, including failed hypotheses |
| [TECHNICAL_PROGRESS_REPORT.md](TECHNICAL_PROGRESS_REPORT.md) | Progress report for independent review |
| [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md) | Original plan (partly superseded) |

**Status (12 December 2026):** E0 is under way on the laptop. Done so far:
- calibration (3 runs), a CPU-coupling run and a saturation sweep;
- the serving simulator, validated on those runs;
- E1 analysis of the sweep;
- the first randomised prefill-burst run (LOG L031). Large prefills cause the GPU's switch to
  its slower memory clock, but each episode ends within about a second. Most slow time
  followed the laptop's shared CPU/GPU power limit.

Next: the near-saturation runs, a second burst run and the 512-token chunk run. The current
decision criteria and their status are in [docs/DECISION_CRITERIA.md](docs/DECISION_CRITERIA.md).

## Tooling (`capdrift`)

| Command | What it does |
| --- | --- |
| `capdrift-run CONFIG --var NAME=VALUE …` | One experiment: vLLM + step logger + NVML sampler + optional disturbance + AIPerf load; keeps every raw file |
| `capdrift-e0 RUN --calibrate` | Fit the step cost model on a calibration run |
| `capdrift-e0 RUN --reference CAL_RUN` | Capacity trace, drift, lead/lag, added predictive value of telemetry, clock elasticity, SLO impact |
| `capdrift-telemetry` | 50 ms NVML sampler (clocks, power, temperature, throttle reasons) |
| `capdrift-disturb` | Predictable (fixed schedule) or unpredictable (random) GPU contention |
| `capdrift-bursts` | Randomised prefill bursts against a running server (started by `capdrift-run` from a config's `bursts:` section) |
| `capdrift-sim validate RUN …` | Replay recorded runs in the vLLM serving simulator and compare with the measurements |
| `capdrift-e1` | Scheduling policies with static, reactive, nowcast and oracle capacity information on synthetic workloads |
| `capdrift-e1-replay RUN …` | The same policies on a run's own arrivals and capacity; `--fast-memory` adds the prevention oracle |
| `capdrift-estimators` | Online capacity estimators scored on real step logs |
| `capdrift-causal RUN …` | Causal analysis of the burst runs (`--arrivals`: natural experiment on open-loop runs) |
| `capdrift-mechanism RUN …` | Exploratory follow-up: how long burst-triggered slow episodes last, and slow share by power limit and recent prefill |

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

After pulling changes that add commands, reinstall into the venv with `uv pip install -e .`.
When uv is available, `scripts/phase0_check.sh` creates the venv with it, so the venv has no
`pip` of its own: plain `pip` reaches the system Python, which refuses with
"externally-managed-environment".

## Hardware

Development: NVIDIA GeForce RTX 5090 Laptop GPU (24 GB), WSL2. Validation on at
least one non-laptop GPU is required before any claim is made.

## Contributions

**Sayed Mahdi, project lead** ([GitHub](https://github.com/Sayed-Mahdi))

- **Research direction.**
  - Set the research question, its ambition and the priorities of each phase.
  - Set the requirements the methods must meet ([RESEARCH_DIRECTION.md](docs/RESEARCH_DIRECTION.md) §7):
    - the information oracle as the upper bound;
    - impact-based gates instead of a fixed threshold;
    - NVIDIA AIPerf from day one, and compatibility with MLPerf and InferenceX;
    - separate treatment of predictable and unpredictable capacity changes;
    - validation on a non-laptop GPU;
    - an experiment log that keeps failures.
  - Makes the decisions to continue or pivot
    ([DECISION_CRITERIA.md](docs/DECISION_CRITERIA.md)).
- **Hardware experimentation.**
  - Set up the RTX 5090 Laptop GPU environment under WSL2.
  - Ran every experiment on it: the Phase 0 tooling check, the power probes and the
    power-reproducibility protocol, the calibration runs, the CPU-coupling run and the
    saturation sweep.
  - Runs the randomised and near-saturation experiments that come next.
  - Raw data: `runs/`, `phase0/`, `power_probe/`.
- **Benchmarking.** Runs the serving benchmarks: vLLM under load from NVIDIA AIPerf, scored
  against MLPerf-style latency targets, with the power source, power mode and ambient conditions
  recorded for every run.
- **Technical evaluation.** Reviews the methods, analyses and results, and decides from them how
  the project proceeds.

**Claude (Anthropic), AI assistant: implementation and analysis.** Used through Claude Code,
under the project lead's direction:

- wrote most of the code in `capdrift/`:
  - the experiment runner, telemetry and step logging;
  - the analyses;
  - the vLLM serving simulator and scheduling policies;
  - the burst injector;
- wrote the tests and the experiment configs;
- analysed the recorded runs;
- drafted the documents in `docs/`, `TECHNICAL_PROGRESS_REPORT.md` and the entries of
  `experiments/LOG.md`, including the literature searches behind them.

**Commit history.** The history is kept unedited, so the commit ID that each run records still
points to the code that produced it.
- Commits authored by "Claude" were made in Claude Code sessions.
- Commits of run data come from the project lead's machine.
- From 11 December 2026, commits made with Claude Code are made under the project lead's name.
