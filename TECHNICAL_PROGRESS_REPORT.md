# Technical progress report

*Prepared 2026-12-09 for independent review. Repository: `Sayed-Mahdi/Neuroserve`, branch `main`.
State reviewed: commit `377dd05` plus this report and two additional fake-engine run directories
(see Section 5.4). Written by the AI assistant that did the work; the project owner directs it.
Every quantitative claim below points to a file, a commit or a command you can rerun.*

> **The one-line state:** measurement tooling for Phase 0 and E0 is built and tested **without a
> GPU**. **No real GPU measurement exists yet.** The first two Phase 0 attempts on the target
> laptop failed at environment setup; the cause of each is fixed and verified offline, but the
> third attempt has not been run.

---

## 1. Executive summary

### 1.1 Current phase

**Phase 0 (experimental infrastructure): in progress, not passed.** The tooling exists and passes
all offline tests. The Phase 0 pass criteria (protocol §4.1) require measurements on the GPU,
which have not happened.

### 1.2 Completed, in progress, pending

| Status | Item | Evidence |
| --- | --- | --- |
| Done | Research direction after literature review; hypotheses H1/H1b with failure conditions | `docs/RESEARCH_DIRECTION.md` (commits `206e828`, `f477145`) |
| Done | Experiment protocol v1 (definitions, run order, oracle, gates, data policy) | `docs/EXPERIMENT_PROTOCOL.md` (`f477145`) |
| Done | Measurement package `capdrift` (step logger, telemetry, disturbance, runner, analysis, fake engine) | `capdrift/` (`f477145`, `84bf598`, `377dd05`) |
| Done | 14 unit tests, all passing; lint clean | Section 5.1 |
| Done | End-to-end pipeline on a **fake engine** (no GPU), including planted-truth recovery | Section 5.3, `runs/` |
| Done | E0 configurations (8 files) | `configs/e0/0*.yaml` |
| In progress | Phase 0 on the RTX 5090 Laptop GPU: 2 attempts, both failed at setup | `experiments/LOG.md` L007, L008 |
| Pending | Phase 0 pass; all of E0; E1 (simulator, oracle, baselines); everything after | Section 8 |

### 1.3 Significant discoveries and changes from the original plan

1. **The original plan was not original.** The first plan (`docs/PROJECT_PLAN.md`, `7759f87`)
   proposed a deadline-aware gateway (EDF, least-slack-first, admission control, chunked prefill).
   The literature pass in `206e828` found these, plus self-calibrating latency predictors,
   KV-pressure-aware preemption and uncertainty-aware length prediction, already published in
   2025–2026 (Section 3.1). The project was narrowed to one specific, unverified gap: SLO
   schedulers on GPUs whose capacity changes at runtime.
2. **Measurement first.** No algorithm is chosen until E0 and E1 show an opportunity. Kill
   criteria were revised from a fixed 5% variation threshold to an SLO-impact criterion (protocol §7).
3. **A failed assumption in our own method (LOG L005).** Fitting the step cost model and the
   capacity trace from the same run is confounded: during slowdowns batch size grows, so the
   slowdown is partly attributed to batch size. On a planted 1.5× slowdown it recovered 1.29×
   (correlation 0.82). A separate calibration run fixes it (1.500×, correlation 1.0000). This
   changed the experimental procedure: every E0 analysis now needs a calibration run.
4. **vLLM and AIPerf cannot share a Python environment** (LOG L008): vLLM 0.35.0 needs
   `huggingface-hub>=2`, AIPerf 0.14.0 needs `<2`. They now live in separate environments.
5. **Hardware observation (not a measurement of capacity):** `nvidia-smi` on the laptop reports
   `power.limit [N/A]`, `power.max_limit 175 W`, max SM clock 3090 MHz (LOG L007). An earlier
   idle reading of 55 W is therefore not a fixed cap. Whether the effective limit varies under
   load is unknown.

---

## 2. Technical implementation

### 2.1 Architecture and data flow (one E0 run)

```
                    capdrift-run CONFIG --var ...            (capdrift/runner.py)
                               │ starts, in order
   ┌───────────────────────────┼──────────────────────────────────────────────┐
   │                           │                                              │
   ▼                           ▼                                              ▼
 NVML sampler (50 ms)     vLLM 0.35.0 server (.venv)                   AIPerf 0.14.0 (.venv-aiperf)
 capdrift/telemetry.py    --enable-logging-iteration-details           open/closed-loop load over HTTP
   │                         │ per iteration: CUDA-event GPU time        │
   │                         ▼                                           │
   │                     StepLogger plugin (entry point                 │
   │                     vllm.stat_logger_plugins)                      │
   │                     capdrift/vllm_steplog.py                       │
   ▼                         ▼                                           ▼
 telemetry.jsonl         steps.jsonl                          aiperf/profile_export.jsonl (per request)
                                                              + summary, time slices, GPU telemetry
   optional: capdrift/disturb.py (contention on a fixed or random schedule) → disturbance.jsonl
                               │
                               ▼  all .jsonl gzip-compressed; manifest.json; env/; logs
                    capdrift-e0 RUN [--calibrate | --reference CAL_RUN]   (capdrift/analysis/e0.py)
                               ▼
   analysis/summary.json, report.md, capacity_trace.csv, figures
```

For tests without a GPU, `engine: fake` in a config replaces vLLM with `capdrift/fake_engine.py`,
which writes the same step-log format plus a synthetic telemetry file
(`runner.py:182-196`, `fake_engine.py:144`).

### 2.2 Repository structure (tracked files, excluding `runs/`)

```
.gitignore
README.md                          entry point; commands; status
TECHNICAL_PROGRESS_REPORT.md       this report
pyproject.toml                     package, extras (vllm / aiperf / dev), entry points, lint rules
capdrift/
  __init__.py
  vllm_steplog.py      109 lines   vLLM stat-logger plugin: one JSON line per engine iteration
  telemetry.py         158         NVML sampler: clocks, power, limit, temperature, throttle reasons
  disturb.py           142         GPU contention on a fixed (predictable) or random (unpredictable) schedule
  runner.py            295         runs one experiment from YAML; keeps every artefact; manifest
  fake_engine.py       244         OpenAI-compatible fake engine with planted capacity trace (test fixture)
  analysis/
    __init__.py
    e0.py              498         calibration, capacity trace, drift, lead/lag, predictive value,
                                   clock elasticity, SLO impact, report and figures
configs/e0/
  00_smoke.yaml                    Phase 0 smoke test (Qwen2.5-0.5B, 90 s)
  01_calibration.yaml              cost-model calibration, 6 phases
  02_saturation_sweep.yaml         Poisson rates 1–12 req/s
  03_sustained_decode.yaml         E0a, 45 min, concurrency 64
  04_sustained_prefill.yaml        E0b, 20 min, 3072-token prompts
  05_near_saturation.yaml          E0c, 30 min at ${RATE}
  06_predictable_disturbance.yaml  E0d, periodic contention
  07_unpredictable_disturbance.yaml E0e, random contention
  fake_calibration.yaml            fake-engine calibration
  fake_pipeline_test.yaml          fake-engine drift test
docs/
  PROJECT_PLAN.md / .pdf           original plan (partly superseded; banner at top)
  RESEARCH_DIRECTION.md / .pdf     literature review, critique, hypotheses, requirements
  EXPERIMENT_PROTOCOL.md / .pdf    Phase 0 / E0 protocol v1
experiments/LOG.md                 append-only experiment log L001–L009
scripts/phase0_check.sh            Phase 0 environment and tooling check
tests/
  test_analysis.py                 8 tests for the analysis
  test_tools.py                    6 tests for telemetry, disturbance, step logger
  fixtures/make_tokenizer.py       offline tokenizer for fake-engine tests
runs/                              6 fake-engine run directories (raw data; Section 5.3–5.4)
```

### 2.3 Files and their purpose, with key code

**`capdrift/vllm_steplog.py`** — observes, does not change scheduling. vLLM calls `record()` with
`SchedulerStats`; each `iteration_records` entry carries `elapsed_ms` measured with CUDA events by
the output worker. The plugin flattens them (`vllm_steplog.py:48-77`):

```python
for rec in getattr(scheduler_stats, "iteration_records", None) or []:
    if getattr(rec, "is_dummy", False):
        continue
    row = dict(shared)          # t_wall, t_mono, running/waiting/preempted, kv_cache_usage
    row.update({"iter": rec.iteration_index, "elapsed_ms": rec.elapsed_ms,
                "prefill_reqs": rec.num_ctx_requests, "prefill_tokens": rec.num_ctx_tokens,
                "decode_reqs": rec.num_generation_requests, "decode_tokens": rec.num_generation_tokens})
    row.update(_workload(rec))  # KV context sums/variances when available
```

Registered in `pyproject.toml` under `[project.entry-points."vllm.stat_logger_plugins"]`. Output
path from `CAPDRIFT_STEPLOG`; inactive without it.

**`capdrift/telemetry.py`** — `NvmlReader.sample()` (`telemetry.py:94-107`) queries SM, memory and
graphics clocks, power, enforced power limit, temperature, clock-event ("throttle") reason mask,
P-state, utilisation, memory used and total energy. A query that raises once is marked unsupported
and written as `null` from then on, and listed in the footer record, so missing signals are
visible. Fixed-rate loop without catch-up bursts (`telemetry.py:109-143`).

**`capdrift/disturb.py`** — fp16 4096×4096 matmul loop with a duty cycle. `periodic` schedule
(`disturb.py:37`) is fixed and known in advance; `random` (`disturb.py:45`) draws exponential
on/off times from a seeded RNG. The header records `"predictable": mode in ("periodic", "preheat")`.

**`capdrift/runner.py`** — `run()` (`runner.py:145-279`): renders `${VAR}` placeholders and
refuses to start with any left (`render_config`, `runner.py:135`); refuses configs without
`power_source`, `power_mode`, `ambient_note` (`runner.py:33`); captures environment (git SHA, dirty
flag, `nvidia-smi -q`, `pip freeze`, versions, binaries; `runner.py:64-97`); starts telemetry,
vLLM (with `--enable-logging-iteration-details`, `runner.py:188`), optional preheat and
disturbance, then one or more AIPerf phases; always writes `manifest.json` and compresses raw
JSONL in `finally` (`runner.py:267-277`). `tool()` (`runner.py:37-54`) locates `vllm` and `aiperf`
in their separate environments.

**`capdrift/analysis/e0.py`** — see Section 2.4.

**`capdrift/fake_engine.py`** — continuous-batching step loop; step time
`(base + per_seq·batch + per_prefill_tok·prefill_tokens) · slowdown(t)`, where `slowdown` is a
planted square wave and the planted SM clock drops `lead_s` seconds earlier (`fake_engine.py:46-55`).
Each step row includes `planted_slowdown` as ground truth. It is a test fixture, not a model of vLLM.

**`scripts/phase0_check.sh`** — read-only hardware checks, environment creation (uv or venv
fallback), installation of both environments, PyTorch/vLLM/plugin/AIPerf checks, 15 s idle and
15 s loaded NVML sampling with a summary, `nsys`/`ncu` presence, unit tests, optional smoke run.
Stops on setup failure (added in `84bf598` after attempt 1 cascaded).

### 2.4 Important algorithms

**Capacity trace (`e0.py:151-212`).** Model per step *i* in time bin *b*:
`elapsed_i = s_b · (x_i · β)`, with `x = [1, prefill_tokens, decode_reqs, sum_decode_kv_tokens,
sum_prefill_kv_tokens]`.

- *Reference method (required):* β from a calibration run where `s ≡ 1` by definition
  (`calibrate`, `e0.py:125-148`, ordinary least squares), then `s_b = median_i∈b(elapsed_i / x_i·β)`.
- *Joint method (fallback, flagged):* alternating least squares on β and `s`, normalised so the
  10th percentile of `s` is 1. Shown to be confounded (Section 5.3).
- Reports the fraction of steps outside the calibrated feature range (`e0.py:203-209`).

**Drift (`e0.py:215-238`).** Rolling medians of `s` at 1, 10, 60 s; CV, p5/p50/p95, max/min, share
of time >10% and >25% slower; autocorrelation e-folding time (lags up to 300 s).

**Lead/lag (`e0.py:253-268`).** Telemetry binned to the same 1 s grid; `corr(x(t), s(t+lag))` for
lag −30…+30 s; positive peak lag = signal moves first. Resolution is 1 s.

**Added predictive value (`e0.py:271-308`).** Target `s(t+h)` for h ∈ {1,5,10,30} s. Ridge
regression (λ = 0.01 on standardised features), chronological 60/40 split. "Reactive" features:
EMAs of `s` (α = 0.5, 0.1, 0.02). "Reactive+telemetry": plus telemetry levels and 5 s deltas.
Also reports persistence MAE. *See Section 10: the reported gain is relative to the reactive model,
which can be worse than persistence.*

**Clock elasticity (`e0.py:311-338`).** Steps joined to the nearest telemetry sample (±200 ms);
slope of `log(step_ratio)` on `log(sm_clock)` separately for decode-only steps and steps with ≥512
prefill tokens.

**SLO impact (`e0.py:341-369`).** A request meets the SLO iff no error/cancellation, TTFT present
and ≤ threshold, and mean inter-token latency ≤ threshold (missing ITL treated as 0). Attainment =
met / all profiling-phase records. Joined to `s` at request start; attainment per capacity quartile.

### 2.5 Dependencies and environment

| Environment | Contents | Resolved versions (checked with `uv pip compile`, Linux x86-64, Python 3.12) |
| --- | --- | --- |
| `.venv` | capdrift, vLLM 0.35.0, dev tools | torch 2.14.0, transformers 5.25.1, huggingface-hub 2.6.0, numpy 2.3.5, pandas 3.1.2, nvidia-ml-py 13.615.71 |
| `.venv-aiperf` | AIPerf 0.14.0 only | huggingface-hub 1.33.0, transformers 5.24.1 |

Declared in `pyproject.toml`: `nvidia-ml-py>=12.560`, `pyyaml>=6`, `numpy>=1.26`, `pandas>=2.2`,
`matplotlib>=3.8`; extras `vllm`, `aiperf`, `dev` (`pytest>=8`, `ruff>=0.6`).
Note that only vLLM and AIPerf are pinned exactly; the analysis stack is not (Section 10).

Target machine (from LOG L007): RTX 5090 Laptop GPU 24 GB, driver 610.88, CUDA toolkit 12.9, WSL2
kernel 6.18.33.2, Intel Core Ultra 9 275HX, 47 GiB RAM, Python 3.12.3, uv 0.13.13, Nsight Systems
2025.1.3, Nsight Compute present.

Development container (where all tests ran): no GPU; Hugging Face and the tiktoken host blocked;
tests run under Python 3.13 (pandas 2.3.3) and Python 3.12 (pandas 3.1.2, numpy 2.3.5).

### 2.6 Git history and branch status

| Commit | Time (UTC) | Content |
| --- | --- | --- |
| `7759f87` | 21:48:50 | Original project plan |
| `16b6b82` | 21:49:24 | PDF of the plan |
| `206e828` | 21:55:34 | Research direction: literature review, critique, hypothesis, kill criteria |
| `f477145` | 22:16:40 | Phase 0 / E0 tooling, protocol, configs, experiment log, fake-engine runs |
| `84bf598` | 22:17:50 | Phase 0 script falls back to venv/pip, stops on setup failure; LOG L007 |
| `377dd05` | 22:23:11 | Separate environments for vLLM and AIPerf; LOG L008 |

Single branch `main`, in sync with `origin/main` before this report. No tags, no releases, no CI.
All six run directories were produced from a dirty working tree (`git_dirty: true` in each
`manifest.json`), because they were run before the code was committed.

---

## 3. Research and technical decisions

### 3.1 Literature and implementations investigated

All findings come from web search summaries and abstracts. **No paper has been read in full**
(Section 7.4). Full list with links: `docs/RESEARCH_DIRECTION.md` §8.

| Area | Works | Relevance |
| --- | --- | --- |
| SLO-aware scheduling | JITServe (NSDI 2026), SlidingServe, FlowPrefill, SLOs-Serve, Tempo, FairBatching, SLO-aware scheduling via simulated annealing, Cascade, PackServe | Baselines; make deadline-aware ordering/admission non-novel |
| Online latency predictors | PackServe (per-batch-size EMA correction; reported MAPE 17.5%→2.5%), SlidingServe (background recalibration), SOLA (via ServeCast), NexusSched, HEADWAY | Make a "self-calibrating predictor" non-novel; PackServe-style EMA is the reactive baseline |
| Output-length uncertainty | TIE (ICML 2026, in vLLM), SageSched, URSA, LEAP | TIE is a required baseline |
| KV pressure / preemption | PKAS, Cascade, UniBoost, queueing analysis of memory-coupled preemption, an open vLLM V1 cost-aware preemption scheduler | KV pressure is an input, not a contribution |
| Frequency / thermal | throttLL'eM, GreenLLM (energy), HeatCache, ETCInfer, TAWS (datacenter cooling), frequency-aware serverless dispatch | Treat frequency as a control knob; none found treating it as an uncontrolled disturbance to admission |
| Single-GPU / edge | HorizonServe, HALO, MACE, LLMStation, layer-wise CPU–GPU scheduling on consumer GPUs | Context; not the same problem |
| Engines | vLLM 0.35.0 source (wheel inspected), NVIDIA Dynamo docs (priority is not admission control, no capacity reservation, no preemption of admitted work) | Integration point; gap evidence |
| Public reference projects | `JayeshNikam36/NeuroServe` and `cuda-llm-engine` (public, Apache-2.0 / MIT) were read early on as context | **No code was copied** (see 7.1) |

### 3.2 Findings from inspecting vLLM 0.35.0 (wheel source, not run)

- `SchedulerConfig.scheduler_cls` accepts a custom class; vLLM logs that the interface is not
  public and that subclassing `Scheduler` instead of `AsyncScheduler` disables async scheduling
  (`vllm/config/scheduler.py:304-329` in the wheel). Relevant for Phase 1, not used yet.
- `--enable-logging-iteration-details` produces per-iteration records (prefill/decode request and
  token counts, KV workload summaries), and on CUDA the output worker times each iteration with
  CUDA events (`elapsed_ms`), gated by `VllmConfig.gpu_iteration_timing`
  (`vllm/config/vllm.py:631-652`): requires a single API process, `uni`/`mp` executor,
  `VLLM_ENABLE_V1_MULTIPROCESSING`, device `cuda`.
- Stat-logger plugins are loaded automatically from the `vllm.stat_logger_plugins` entry point
  (`vllm/v1/engine/async_llm.py:167`), unless `VLLM_PLUGINS` excludes them.
- `SchedulerStats` / `IterationStats` are documented as unstable interfaces.

**Decision:** capture step timing through this plugin instead of a scheduler subclass. E0 then
measures stock vLLM with no modification and no loss of async scheduling.

### 3.3 Findings from AIPerf 0.14.0 (installed and run against the fake engine)

- Load: concurrency (closed loop), request rate with constant/Poisson/gamma arrivals, rate series,
  trace replay with fixed schedules (Mooncake, Weka formats), public datasets (`sharegpt`).
- Metrics: per-request records (`profile_export.jsonl`: `metadata` with ns timestamps and phase;
  `metrics` with TTFT, ITL, latency, ISL/OSL, …), summary JSON/CSV, time slices
  (`--slice-duration`), goodput with explicit SLOs (`--goodput`, DistServe definition).
- GPU telemetry via DCGM endpoints or `pynvml`; scrapes vLLM `/metrics`.
- Scenario lock `--scenario inferencex-agentx-mvp` (InferenceX AgentX).
- Its built-in tokenizer downloads tiktoken data (blocked in the container; LOG L005b).

### 3.4 Other benchmarks

- **MLPerf Inference:** Llama-3.1-8B server constraints TTFT ≤ 2 s / TPOT ≤ 100 ms and interactive
  0.5 s / 30 ms, from MLCommons' v5.1 description. An AMD v6.1 write-up mentions 3 s / 80 ms; which
  applies now is **unverified**. Official submission is out of scope.
- **InferenceX:** official results only from SemiAnalysis's repository on their hardware;
  compatibility means reusing its workloads via the AIPerf scenario. Not yet run.

### 3.5 Significant decisions, alternatives and reasons

| Decision | Alternatives considered | Why |
| --- | --- | --- |
| Narrow to capacity drift (H1) | Build a deadline-aware gateway (original plan); self-calibrating predictor; KV-aware scheduling | Alternatives already published (3.1) |
| Measurement first with gates | Build a scheduler and benchmark it | Avoid building on an unverified premise |
| Step timing via stat-logger plugin | Subclass vLLM `Scheduler`; Nsight traces; wall-clock timing in the frontend | Plugin uses vLLM's own CUDA-event timing, no behaviour change; subclass disables async scheduling; Nsight is too heavy for 45-minute runs |
| AIPerf as the only load generator | Own load generator (planned in the original plan); vLLM's `benchmark_serving` | Requirement; AIPerf covers goodput, slices, traces, InferenceX scenario |
| Own 50 ms NVML sampler in addition to AIPerf's telemetry | AIPerf telemetry only | AIPerf's sampling interval is not documented in its help text; lead/lag needs a known, fine interval. *Unverified whether AIPerf's is already fine enough.* |
| Calibration run defines `s = 1` | Joint fit (ALS) | Joint fit is confounded (5.3) |
| Contention disturbance for controlled capacity changes | Changing the power limit with `nvidia-smi -pl`; external heat; unplugging AC | Power limit needs root and may not be supported on a laptop GPU (reported `[N/A]`); contention is controllable and repeatable. Cost: it is not the same mechanism as throttling (7.5) |
| Separate venvs for vLLM and AIPerf | Pin older vLLM; patch AIPerf | Pins conflict; AIPerf only uses HTTP |
| MLPerf latency constraints as SLO classes | Our own thresholds | Avoids choosing thresholds that favour our method |
| vLLM first; TensorRT-LLM and Dynamo later | Three engines at once (original plan) | Scope |

### 3.6 Do any findings challenge the hypothesis?

- **No GPU evidence either way.** H1 is untested.
- **Literature narrows it:** a reactive EMA corrector already exists (PackServe), so H1 only holds
  if capacity changes are faster than or anticipated better than such correction. This is the most
  likely failure mode (RESEARCH_DIRECTION F2).
- **The power-limit observation** (`[N/A]` limit, 175 W max) weakens one early speculation that the
  laptop runs under a low fixed cap; it does not test H1.
- **Methodological finding:** capacity cannot be measured from a single serving run (L005). Any
  similar measurement in the literature that does not calibrate separately may be biased; not
  checked.

---

## 4. Benchmarking infrastructure

### 4.1 AIPerf integration

Each config's `aiperf.args` (or `aiperf.phases[]` with `common_args`) is passed to
`aiperf profile`, with the runner adding `--model`, `--url`, `--artifact-dir`, `--random-seed`
(= `seed_base + repeat`), `--ui-type simple`, and `--gpu-telemetry pynvml` (`--no-gpu-telemetry`
for the fake engine) (`runner.py:196-216`). Multiple phases run sequentially, each into
`aiperf/NN_name/`. AIPerf runs from `.venv-aiperf`.

### 4.2 Step timing, prefill/decode and telemetry

- **Step GPU time:** `elapsed_ms` from vLLM's CUDA events (3.2). Not yet observed on the target GPU.
- **Prefill/decode composition:** `prefill_reqs/tokens` and `decode_reqs/tokens` per iteration
  from vLLM's iteration details; plus KV context sums when vLLM provides `scheduled_workload`.
- **Queue state:** running, waiting, preempted counts and KV-cache usage from `SchedulerStats`.
- **Timestamps:** `t_wall` is when the frontend received the record, not GPU completion. It is used
  only to align with telemetry; the protocol assumes ~10 ms skew, **unmeasured**.
- **Telemetry:** 50 ms NVML samples (4.1 lists fields). Achieved interval and field support on WSL2
  are Phase 0 checks, not yet done.

### 4.3 Workload generation and trace replay

E0 uses AIPerf synthetic prompts with controlled lengths (e.g. ISL 1024 ± 512, OSL 256 ± 128),
closed-loop concurrency for characterisation (E0a, E0b, calibration) and open-loop Poisson for
SLO impact (sweep, E0c–E0e). **No trace replay has been run.** ShareGPT and Mooncake-format traces
and the InferenceX AgentX scenario are planned for E1.

### 4.4 SLO attainment, goodput, rejections

- Attainment, our definition (`e0.py:341-369`): met / all profiling records; errors and
  cancellations count as failures; missing TTFT counts as failure.
- Goodput: reported by AIPerf (`--goodput`); also derivable as met requests per second. AIPerf's
  `good_request_fraction` denominator has **not been checked** against ours.
- Rejections: stock vLLM does not reject by default; AIPerf would record HTTP errors as errors.
  **Unverified:** whether AIPerf writes a record for requests still in flight when the benchmark
  duration and grace period end. If it drops them, failures under overload are undercounted
  (Section 6.2).
- TPOT is approximated by AIPerf's per-request mean inter-token latency; MLPerf's exact TPOT
  definition has not been compared.

### 4.5 Current benchmark configurations

| Config | Load | Duration | Model | Notes |
| --- | --- | --- | --- | --- |
| `00_smoke` | concurrency 16, ISL 256 / OSL 128 | 90 s | Qwen2.5-0.5B | gpu-mem 0.5 |
| `01_calibration` | 6 phases: c=1, 8, 32, 96 decode; c=2 prefill 4096; c=24 mixed | 6 × 45 s | `${MODEL}` | cool start required |
| `02_saturation_sweep` | Poisson 1, 2, 3, 4, 6, 8, 10, 12 req/s | 8 × 90 s | `${MODEL}` | goodput 2000/100 ms |
| `03_sustained_decode` (E0a) | concurrency 64, ISL 256 / OSL 512 | 2700 s | `${MODEL}` | |
| `04_sustained_prefill` (E0b) | concurrency 8, ISL 3072 / OSL 8 | 1200 s | `${MODEL}` | |
| `05_near_saturation` (E0c) | Poisson `${RATE}` | 1800 s | `${MODEL}` | 70/85/95% of knee |
| `06_predictable` (E0d) | as E0c + periodic contention 30 s / 120 s | 1200 s | `${MODEL}` | gpu-mem 0.75 |
| `07_unpredictable` (E0e) | as E0c + random contention (mean 30 s on / 90 s off) | 1200 s | `${MODEL}` | seeded per repeat |

All vLLM configs: `--max-model-len 8192 --max-num-seqs 128`. Flag names were checked against
AIPerf 0.14.0 `--help` and vLLM 0.35.0 `arg_utils.py`; **none of these configs has run on vLLM.**

### 4.6 Limitations affecting validity (summary; details in Sections 6 and 7)

Unverified GPU-side timing on WSL2; frontend timestamps; possible NVML power averaging (would make
power appear to lag); 1 s lag resolution; linear cost model possibly misspecified for vLLM (CUDA
graph batch-size buckets, attention cost); calibration validity depends on a "cool" start;
contention ≠ throttling; possible undercount of unfinished requests; `request_start_ns` rather
than scheduled arrival (`credit_issued_ns`) as arrival time; synthetic prompts only.

---

## 5. Testing and results

**Everything in this section is from the fake engine or synthetic data, except 5.5, which is
setup output from the real laptop. No GPU performance has been measured.**

### 5.1 Unit tests

Command (development container, Python 3.12, pandas 3.1.2, numpy 2.3.5):

```
$ python -m pytest -v
tests/test_analysis.py::test_fit_capacity_recovers_planted_slowdown PASSED
tests/test_analysis.py::test_no_drift_gives_flat_trace PASSED
tests/test_analysis.py::test_lead_lag_finds_planted_lead PASSED
tests/test_analysis.py::test_leading_telemetry_improves_short_horizon_prediction PASSED
tests/test_analysis.py::test_lagging_telemetry_adds_little PASSED
tests/test_analysis.py::test_slo_counts_errors_and_missing_ttft_as_failures PASSED
tests/test_analysis.py::test_joint_fit_is_confounded_and_flagged PASSED
tests/test_analysis.py::test_calibration_reference_removes_the_confound PASSED
tests/test_tools.py::test_decode_throttle PASSED
tests/test_tools.py::test_nvml_reader_marks_unsupported_fields PASSED
tests/test_tools.py::test_periodic_schedule_is_fixed PASSED
tests/test_tools.py::test_random_schedule_is_seeded_and_bounded PASSED
tests/test_tools.py::test_iteration_rows_skip_dummy_iterations PASSED
tests/test_tools.py::test_steplogger_writes_jsonl PASSED
============================== 14 passed in 0.61s ==============================
$ ruff check capdrift tests
All checks passed!
```

Also passed earlier under Python 3.13 / pandas 2.3.3 (LOG L006). What the tests do **not** cover:
`runner.py` (only exercised end to end, 5.3), `telemetry.run()` loop, `disturb.burn()` (needs a
GPU), plotting, `clock_elasticity`, and the real vLLM plugin integration (the plugin is tested with
fake `SchedulerStats` objects only).

### 5.2 Synthetic analysis checks (in-process, not tests)

Noise-free synthetic steps with a planted 1.5× square-wave slowdown, joint method:
`corr 0.9999999997976415 slow/fast 1.4999984120009244` (session output; reproduced by
`test_fit_capacity_recovers_planted_slowdown`). This works because the synthetic batch size was
random per step, i.e. not confounded, which is why it did not catch L005.

### 5.3 Fake-engine pipeline runs (committed in `f477145`)

Commands (container; offline tokenizer from `tests/fixtures/make_tokenizer.py`):

```
capdrift-run <fake_pipeline_test.yaml with tokenizer path> --runs-root runs
capdrift-run <fake_calibration.yaml with tokenizer path>   --runs-root runs
capdrift-e0 runs/<calibration> --calibrate
capdrift-e0 runs/<drift run> --reference runs/<calibration> --slo-ttft-ms 200 --slo-itl-ms 40
```

Planted truth: slowdown 1.5× for 15 s every 40 s (from t = 10 s), SM clock drops 3 s earlier.

| Run directory | Status | What it shows |
| --- | --- | --- |
| `runs/20261209T220227Z_fake_pipeline_test_r1` | **failed** (`aiperf_failed`) | AIPerf could not download the tiktoken tokenizer (blocked host). `aiperf.log` |
| `runs/20261209T220250Z_fake_pipeline_test_r1` | ok | Analysed with the **joint** method (code before the fix). Recovered slow/fast ≈ 1.27–1.29 vs 1.5 planted; lead peak at 2 s vs 3 s planted. Its `analysis/` is from the old code and is kept as the record of the failure |
| `runs/20261209T220728Z_fake_pipeline_test_r1` | ok | Analysed with the **reference** method against the calibration below: correlation with planted truth **1.0000**, slow/fast **1.5000**, lead peak **3 s** (corr −0.9999). Steps contain `planted_slowdown` |
| `runs/20261209T221054Z_fake_calibration_r1` | ok | 3 phases (137, 764, 309 requests). Fitted β = 8.000 ms + 0.02000·prefill_tok + 0.2500·decode_req (planted 8, 0.02, 0.25), residual CV 2.5e-15 |

The 0.82 correlation and 1.29× figures for the joint method (LOG L005) were first computed in-session
on `…220250Z…` by aligning the planted schedule to the manifest's start time (approximate). After
the ground-truth field was added, the joint method was re-checked on `…220728Z…`: correlation 0.8244, slow/fast 1.294 for 20, 100 and 400 ALS iterations
(converged, not under-iterated). That re-check's output is in the session, not in a file; it can be
reproduced with `fit_capacity(load_steps(run))` without a reference.

### 5.4 Fake-engine runs after the environment split (added with this report)

AIPerf from a separate environment (`CAPDRIFT_AIPERF_BIN`), analysis under pandas 3.1.2:
`runs/20261209T221913Z_fake_calibration_r1` and `runs/20261209T222049Z_fake_pipeline_test_r1`.
Result: method `reference`, correlation 1.0000, slow/fast 1.5000, lead 3 s, `aiperf_version
0.14.0`, `pandas_version 3.1.2` in the manifest. These two directories were not in any commit
before this report.

### 5.5 Expected versus observed, and a noise observation

| Check | Expected | Observed |
| --- | --- | --- |
| Recovered slowdown (reference) | 1.5× | 1.5000× (both drift runs) |
| Recovered lead (sm_clock) | 3 s | 3 s (both) |
| Telemetry gain over reactive, h = 1 s | positive | +52.3% / +46.6% — **but persistence MAE 0.0217 beats both** reactive (0.0657) and reactive+telemetry (0.0313 / 0.0351) |
| SLO attainment, identical config and seed (200 ms / 40 ms) | similar | **0.9960** (`…220728Z…`) vs **0.9613** (`…222049Z…`); slowest-quartile attainment 0.989 vs 0.861 |
| AIPerf goodput fraction | — | 0.9928 (`…220250Z…`), 0.9960, 0.9613 |

The 3.5-point spread between two runs of the same fake configuration has an unknown cause (most
likely host CPU contention in the container affecting the asyncio fake engine or the client). It is
not a GPU result, but it shows that run-to-run noise must be measured, not assumed, before any gate
is applied.

### 5.6 Real GPU: Phase 0 attempts (owner's laptop)

| Attempt | Command | Outcome |
| --- | --- | --- |
| 1 (LOG L007) | `POWER_SOURCE=ac POWER_MODE=best-performance AMBIENT="desk ~22C" bash scripts/phase0_check.sh --smoke` | `[FAIL] uv: … command not found`; every later Python step failed; script did not stop. `[ok] nvidia-smi: NVIDIA GeForce RTX 5090 Laptop GPU, 610.88, 24463 MiB, [N/A], 175.00 W, 3090 MHz`; `[ok] nsys: … 2025.1.3.140…`; `[ok] ncu` |
| 2 (LOG L008) | same, after installing uv 0.13.13 | `error: No solution found when resolving dependencies … aiperf>=0.14.0 depends on huggingface-hub>=0.34.0,<2.0 and vllm>=0.35.0 depends on huggingface-hub>=2.0.0` |
| 3 | same, after `377dd05` | **not yet run** |

Raw report files are on the laptop (`phase0/20261209T221715Z/`, `phase0/20261209T221813Z/`), not
in the repository; the terminal output was pasted into the conversation and summarised in the log.

---

## 6. Problems and blockers

### 6.1 Resolved

| Problem | Resolution | Where |
| --- | --- | --- |
| Joint cost/capacity fit confounded | Separate calibration run | `e0.py:151`, LOG L005, tests |
| AIPerf tokenizer download blocked in container | Offline tokenizer for tests | LOG L005b |
| No `uv` on laptop; script cascaded failures | venv fallback, stop on failure | `84bf598` |
| vLLM / AIPerf dependency conflict | Two environments; `tool()` | `377dd05` |
| Lint findings (26 under an inherited rule set) | Explicit rule set; fixes | `f477145` |

### 6.2 Unresolved bugs and limitations

1. `predictive_value` measures gain against a reactive model that can be worse than persistence
   (5.5). The headline "telemetry gain" is therefore inflated. **Bug in the metric's design.**
2. Arrival time uses `request_start_ns`; under client overload this lags the scheduled time
   (`credit_issued_ns`), a coordinated-omission risk.
3. Unknown whether requests unfinished at the end of the grace period are recorded by AIPerf.
4. `clock_elasticity` uses natural clock variation, which is confounded with temperature and time;
   it returned "not enough clock variation" on the fake engine, so it is untested on varied clocks.
5. Missing ITL (single-token outputs) treated as passing.
6. Runner has no pre-run check that the GPU is idle or cool; the protocol relies on post-hoc
   telemetry.
7. `runs/` raw data is committed to git; policy says >50 MB goes to releases, but real runs of
   45 minutes may produce large step logs; not yet sized.
8. The analysis-stack dependencies are not pinned exactly (only lower bounds).

### 6.3 Environment and hardware constraints

- Development happens in a container **without a GPU** and with Hugging Face blocked. Everything
  GPU-side must be run by the owner on the laptop, and results relayed by pasting output.
- WSL2: NVML, CUDA-event timing and Nsight support are unverified there.
- Laptop: power/thermal behaviour depends on Windows power mode, AC/battery, ambient temperature;
  power limit cannot apparently be set (`[N/A]`).
- Llama-3.1-8B is gated; access not confirmed.
- No non-laptop GPU available yet.

### 6.4 Scientific and experimental weaknesses

- The effect under study (capacity change) is also a source of noise in every other comparison.
- Contention disturbances are not throttling; results from E0d/E0e cannot support claims about
  thermal behaviour.
- The linear step cost model may be misspecified for real vLLM; misspecification would leak into
  `s(t)`.
- Lead/lag by correlation on 1 s bins cannot detect sub-second leads and can be driven by a few
  large events.
- No statistical procedure (confidence intervals, number of repeats from a power analysis) is
  specified for the gates beyond "larger than the run-to-run spread".

---

## 7. Research integrity

### 7.1 Provenance and originality

Early in the project the owner reviewed a public project by another developer
(`JayeshNikam36/NeuroServe`). A request to copy it into the owner's repository **with the author's
name removed** was declined; nothing was copied, and the owner then chose to build a different
project. All code here was written from scratch in this project. **Open issue:** the repository is
still named `Neuroserve`, close to that project's name, which could mislead readers about
provenance. Renaming is recommended before anything is made public.

### 7.2 Following the revised direction?

Yes, as far as the work goes: no algorithm has been built; tooling is limited to E0 measurement;
the protocol encodes the impact-based gates, oracle, predictable/unpredictable split,
non-laptop validation and logging requirements. Deviations so far are logged (L008).

### 7.3 Fair and reproducible comparisons?

No comparison has been made yet. Provisions: MLPerf-derived SLOs; rejections and errors count as
failures; seeds from config + repeat; pinned vLLM/AIPerf; manifests with commit and dirty flag;
raw data kept. Gaps: analysis dependencies unpinned; dirty-tree runs exist (fake only);
baselines (TIE, PackServe-style EMA, vLLM priority) not yet implemented or located.

### 7.4 Unnecessary complexity?

Possibly: (a) a separate 50 ms sampler may duplicate AIPerf's pynvml telemetry; (b) the fake engine
is 244 lines of test fixture; (c) 8 E0 configs plus a multi-phase runner before a single GPU number
exists. See Section 10.

### 7.5 Unverified assumptions

1. vLLM populates `elapsed_ms` on the RTX 5090 under WSL2 with default flags.
2. NVML fields (clocks, power, temperature, throttle reasons) are readable at ≥10 Hz under WSL2,
   and power is not heavily time-averaged.
3. Capacity changes measurably during sustained serving on this laptop.
4. A linear cost model fits vLLM step times well enough (calibration residual CV unknown).
5. A "cool start" gives a stable reference (`s = 1`).
6. Frontend `t_wall` skew vs GPU completion is ~10 ms.
7. AIPerf records failures and unfinished requests in a way that matches our attainment definition.
8. MLPerf constraints as stated (v5.1) are current.
9. Literature claims are accurate (only abstracts/summaries read).
10. Contention is a reasonable proxy for "unpredictable capacity change".

### 7.6 What would invalidate the hypothesis

- E0: no condition where capacity changes coincide with an attainment drop larger than run-to-run
  spread (F1).
- E1: the information oracle does not beat the best reactive baseline by more than the spread at
  70–100% load (F2).
- Telemetry never leads step time (F3) — limits, but does not end, H1.
- Effect present only under contention, not under natural throttling, or only on the laptop (F4).

---

## 8. Progress tracker

| Stage | Status | Evidence | Remaining |
| --- | --- | --- | --- |
| **Phase 0** Experimental infrastructure | ~70% of work, **not passed** | Tooling in `capdrift/`; 14 tests; fake pipeline runs in `runs/`; two failed laptop attempts (L007, L008) | Successful `phase0_check.sh --smoke` on the laptop; verify `elapsed_ms`, NVML fields, sampling rate; decide WSL2 vs native Linux |
| **E0** GPU characterisation | 0% measured; configs and analysis ready | `configs/e0/01…07`, `e0.py`, protocol §4.2 | All runs, ≥3 repeats for E0c–E0e; noise measurement; gate decision |
| **E1** Existing scheduler failure analysis | 0% | Defined in protocol §6–7 only | Simulator, validation against real runs, information oracle, baselines (EMA-corrected, TIE, vLLM priority, FCFS), traces, InferenceX AgentX |
| **Phase 1** Algorithm development | Not started (by design) | — | Blocked on E0/E1 gates |
| **Phase 2** Benchmarking and evaluation | Not started | — | Non-laptop GPU access |
| **Phase 3** GPU optimisation | Not started | Rule: only after an Nsight-identified bottleneck | — |
| **Phase 4** Publication / open source | Not started | Repo private; docs only | Rename repo; licence; advisor |

---

## 9. Next steps

### 9.1 Immediate priorities

1. Phase 0 attempt 3 on the laptop (`git pull`, remove old venvs, rerun script). Collect
   `phase0/*/report.txt`.
2. If `elapsed_ms` is missing or NVML fields are unsupported under WSL2, decide between native
   Linux and adjusting the method, and log the decision.
3. Fix the `predictive_value` baseline (compare against the best of persistence and reactive) and
   pin the analysis stack — **before** E0 analysis, so results are not reinterpreted afterwards.
4. Check AIPerf's handling of unfinished/failed requests with a deliberately overloaded fake-engine
   run, and switch arrival time to the scheduled credit time if appropriate.

### 9.2 Required before Phase 0 is complete

Successful smoke run with timed steps; NVML field support and achieved interval recorded; first
calibration run with reported residual CV and SM-clock CV; a run-to-run noise estimate from at least
3 repeats of a short identical configuration.

### 9.3 Decisions for independent review

1. Is the calibration-reference approach sound, or should `s(t)` be estimated with a non-linear or
   per-bucket cost model (CUDA-graph batch buckets)?
2. Is "larger than run-to-run spread" an adequate gate, or should a pre-registered statistical test
   (e.g. bootstrap CI on attainment difference, fixed number of repeats) replace it?
3. Is contention an acceptable stand-in for unpredictable capacity change, or should unpredictable
   changes be restricted to natural events (AC unplug, background load)?
4. WSL2 vs native Linux for publishable measurements.
5. Whether the 50 ms custom sampler is needed given AIPerf's telemetry.
6. Whether H1 is worth pursuing if E0 shows only slow (minutes-scale) thermal drift, which reactive
   correction likely handles.

### 9.4 Recommended next experiments and success criteria

| Experiment | Success criterion |
| --- | --- |
| Phase 0 smoke | ≥95% of step rows have `elapsed_ms`; SM clock, power, temperature non-null; median sampling interval ≤ 60 ms |
| Calibration ×3 (cool, same day) | Residual CV reported; SM-clock CV small; β stable across the 3 repeats within a stated tolerance |
| Noise study: 3× short identical near-saturation run | Spread of attainment measured (sets the gate threshold) |
| Saturation sweep | Clear knee in attainment vs rate |
| E0a 45-min decode | Capacity trace with stated drift statistics; lead/lag reported with the corrected baseline |
| E0c at 85% ×3 | Early-vs-late and quartile attainment differences with CIs; gate decision logged |

---

## 10. Self-critique

1. **The first plan was written before any literature search.** It promised a contribution that
   was already published. The literature review should have come first.
2. **The project plan contains illustrative numbers** ("aim: from roughly 60% to 90%+") that could
   be mistaken for expectations or results. They should be removed or marked as illustrative.
3. **I built a lot before the first real measurement:** eight E0 configs, a multi-phase runner, a
   disturbance tool and a 244-line fake engine, while the most basic question — does vLLM report
   `elapsed_ms` on this GPU under WSL2? — is still open. A two-minute smoke test should have been
   the first deliverable; the rest could have waited.
4. **The `predictive_value` metric is misleading as written.** It reports "telemetry gain" against
   a ridge-on-EMA model that is worse than naive persistence on the fake data. A reader seeing
   "+52%" would be misled. It must compare against the strongest simple baseline.
5. **My synthetic test did not catch the confound** (L005) because I generated random batch sizes.
   Tests that do not reproduce the structure of real data give false confidence. Other synthetic
   tests (lead/lag, predictive value) have the same weakness.
6. **The fake engine's run-to-run noise (0.996 vs 0.961 attainment) went unnoticed until this
   report.** I had compared runs to planted truth, not to each other.
7. **The dependency conflict should have been caught by resolving the environment before handing
   the script over**; `uv pip compile` took seconds once I ran it.
8. **The Phase 0 script's first version continued after fatal errors**, producing a page of
   misleading failures.
9. **Literature claims are from search summaries.** Some specifics (e.g. PackServe's 17.5%→2.5%)
   are quoted in our documents as if verified. They should be marked as "reported by search
   summary" until the papers are read.
10. **The linear cost model is a convenience, not a justified choice.** vLLM's CUDA-graph capture
    sizes and attention kernels likely make step time piecewise and non-linear in batch size and
    context length. If calibration residuals are large, the capacity trace will contain model
    error that looks like drift.
11. **Contention-based disturbance may be a dead end for the paper's main claim**, since reviewers
    will ask about real throttling. It remains useful as a controlled positive control.
12. **Possible dead end overall:** if laptop drift is slow (thermal time constants of minutes),
    reactive correction will track it and H1 fails at F2. The protocol accounts for this, but the
    project's original framing assumed an effect that may not exist. That outcome would still be
    reportable as a measurement result, but not as an algorithmic contribution.
13. **What I would remove or simplify now:** drop the custom sampler if AIPerf's pynvml telemetry
    proves fine-grained enough; reduce E0 to calibration, saturation sweep, one sustained run and
    the noise study until Phase 0 data shows drift exists; keep the fake engine only for regression
    tests.
