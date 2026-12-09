# Experiment log

Append-only. Newest entries at the bottom. Every run, failure and change of
plan gets an entry, including hypotheses that turned out wrong.

Format: `ID · date (UTC) · type` then question, setup, outcome, decision.
Types: `plan`, `tooling`, `run`, `analysis`, `deviation`, `finding`.

---

### L001 · 2026-12-09 · plan
**Decision:** measurement first. No scheduling algorithm until E0 and E1 show an
opportunity. Main hypothesis H1 and H1b, fallbacks H2 and H3, as in
docs/RESEARCH_DIRECTION.md.

### L002 · 2026-12-09 · plan
**Requirements added:** information oracle as upper bound; impact-based gates
instead of a fixed 5% variation threshold; AIPerf from day one; check
compatibility with InferenceX and MLPerf; predictable and unpredictable
capacity changes evaluated separately; at least one non-laptop GPU; this log.
**Result:** docs/EXPERIMENT_PROTOCOL.md v1 written.

### L003 · 2026-12-09 · tooling
**Question:** can step-level GPU timing be captured from stock vLLM without
changing its scheduler?
**Finding:** yes. vLLM 0.35.0 times each iteration with CUDA events when started
with `--enable-logging-iteration-details`, and passes the records to stat-logger
plugins (`vllm.stat_logger_plugins` entry point). Our plugin
(`capdrift/vllm_steplog.py`) only writes them out. The interface is marked
unstable by vLLM, so the version is pinned.
**Not yet verified on a GPU:** that `elapsed_ms` is populated on the RTX 5090
under WSL2 (Phase 0 checks it).

### L004 · 2026-12-09 · tooling
**Question:** what does AIPerf 0.14.0 provide?
**Finding:** synthetic and trace workloads, Poisson and gamma arrivals, goodput
with SLOs, time-sliced metrics, per-request records, pynvml GPU telemetry,
scraping of vLLM's `/metrics`, and an InferenceX AgentX scenario. Per-request
record format checked against a real AIPerf run (fake engine).

### L005 · 2026-12-09 · finding (failed assumption)
**Hypothesis:** the cost model and the capacity trace can be fitted from the
same run.
**Test:** fake engine with a planted 1.5× slowdown (15 s every 40 s) and a clock
that drops 3 s before each slowdown; 120 s of Poisson load through AIPerf.
**Outcome:** refuted. The joint fit recovered 1.29× (correlation 0.82 with the
planted trace). Cause: batch size grows during slowdowns and is nearly constant
within each 1 s bin, so slowdown and batch size are confounded.
**Fix:** a separate calibration run fixes the cost model. Same data: 1.50×,
correlation 1.00, lead recovered as 3 s. Regression tests added.
**Decision:** calibration is mandatory for every E0 analysis
(EXPERIMENT_PROTOCOL.md, Section 3).
**Runs:** `runs/20261209T220728Z_fake_pipeline_test_r1` (drift run, with planted
ground truth in `steps.jsonl.gz` field `planted_slowdown`) and
`runs/20261209T221054Z_fake_calibration_r1` (calibration). The earlier
`runs/20261209T220250Z_fake_pipeline_test_r1` is the same test before the
ground-truth field was added.

### L005b · 2026-12-09 · run (failed)
`runs/20261209T220227Z_fake_pipeline_test_r1`: AIPerf failed at start because
its built-in tokenizer is downloaded from a host this cloud container cannot
reach. Fixed for offline tests with a local tokenizer
(`tests/fixtures/make_tokenizer.py`). Not an issue on the GPU machine, which
uses the model's own tokenizer.

### L006 · 2026-12-09 · tooling
**Pipeline test (fake engine, no GPU):** runner → fake engine → AIPerf → step
log → analysis runs end to end. 14 unit tests pass. Lead/lag and added
predictive value recover planted answers on synthetic data.
**Limits:** the fake engine is a test fixture, not a model of vLLM. Nothing
about real GPU behaviour is known yet.

### L007 · 2026-12-09 · run (failed: environment)
Phase 0, first attempt on the RTX 5090 Laptop GPU (WSL2, kernel 6.18.33.2,
driver 610.88, Intel Core Ultra 9 275HX, 47 GiB RAM, Python 3.12.3, CUDA
toolkit 12.9). Plugged in, Windows "best performance", desk ~22 °C.
**Outcome:** `uv` not installed, so no virtual environment was created and every
Python check failed. The script did not stop at the first failure.
**Useful readings:** `nvidia-smi` reports power.limit `[N/A]`, power.max_limit
175 W, max SM clock 3090 MHz. The 55 W seen in an earlier idle `nvidia-smi` was
therefore not a fixed cap. Nsight Systems 2025.1.3 and Nsight Compute are
installed.
**Fix:** script falls back to `python3 -m venv` + pip when uv is missing and stops
with a clear message if the environment cannot be created or installed.

### L008 · 2026-12-09 · run (failed: dependency conflict) → deviation
Phase 0, second attempt, with uv 0.13.13. Install failed: vLLM 0.35.0 requires
huggingface-hub>=2.0, AIPerf 0.14.0 requires <2.0. They cannot share an
environment.
**Fix (deviation from protocol v1, which assumed one environment):** vLLM and
capdrift in `.venv`, AIPerf alone in `.venv-aiperf`. The runner finds both
(override with `CAPDRIFT_VLLM_BIN` / `CAPDRIFT_AIPERF_BIN`) and records both
versions in each manifest. This has no effect on measurements: AIPerf only
sends HTTP requests.
**Checked before retry:** both environments resolve for Linux x86_64 / Python
3.12 (vLLM env: torch 2.14.0, pandas 3.1.2, numpy 2.3.5, huggingface-hub 2.6.0;
AIPerf env: huggingface-hub 1.33.0). All 14 tests pass on pandas 3.1.2 / numpy
2.3.5 (previously only tested on pandas 2.3). Fake pipeline (calibration + drift
run) passes with AIPerf in its own environment; planted 1.5× and 3 s lead
recovered.

### L009 · 2026-12-09 · run (Phase 0 attempt 3; smoke run result pending)
`phase0/20261209T222418Z/` on the laptop (AC, Windows best performance, desk ~22 °C).
**Passed:** both environments installed; torch 2.14.0+cu130, CUDA 13.0, device
sm_120, 23.9 GiB; vLLM 0.35.0; step-log plugin registered; AIPerf 0.14.0 in
`.venv-aiperf`; Nsight Systems and Nsight Compute present; 14 unit tests pass.
**NVML under WSL2:** all fields supported; achieved interval median 50.0 ms,
max 63.4 ms (meets the ≤ 60 ms median criterion).
**Unexpected and relevant to H1 (one 15 s sample, not yet a result):**
- default power limit 95 W, allowed range 5–175 W, but the **enforced limit was
  70 W** at idle and under load;
- under a matmul load the GPU sat at the power cap (69.8 W median, 74.4 W max),
  throttle reason `sw_power_cap`, SM clock median 1425 MHz (max 1687 MHz)
  against a 3090 MHz maximum; temperature only 34 → 41 °C.
So on this machine, in this mode, the limiting factor appeared to be the power
cap, not temperature. Open questions: does the enforced limit change with
Windows power mode, AC/battery or over time (Dynamic Boost)? Does vLLM decode,
which is memory-bound, hit the same cap?
**Smoke run:** `phase0/20261209T222418Z/runs/20261209T222734Z_p0_smoke_r1`
(Qwen2.5-0.5B, concurrency 16, 90 s): 3622 step rows, **all 3622 with
`elapsed_ms`**; p50 25.43 ms, p99 27.30 ms.
**Phase 0 verdict: passed** on the criteria in protocol §4.1 (timed steps,
NVML clocks/power/temperature, ≤ 60 ms median sampling).
**Caveat to check, not a result:** 25 ms per step seems long for a 0.5B model at
batch 16. vLLM's CUDA-event `elapsed_ms` may span host-side gaps between kernel
launches, not only kernel time, and the GPU was under a 70 W cap. To verify with
one Nsight Systems trace before relying on `elapsed_ms` as "GPU time".
Raw Phase 0 files are on the laptop, not yet in the repository.

### L010 · 2026-12-09 · analysis fix (before any real data is analysed)
Two issues from the progress report fixed in `capdrift/analysis/e0.py`:
1. `predictive_value` reported telemetry gain against a ridge-on-EMA model that
   could be worse than persistence. Now the reactive features include the
   current value, and the gain is reported against the **better** of
   persistence and reactive (`telemetry_gain_vs_best_pct`). Re-analysis of
   `runs/20261209T220728Z_fake_pipeline_test_r1` (fake engine, planted 3 s lead):
   h=1 s **−44.1%** (was reported +52.3%), h=5 s **+26.4%** (was +41.6%),
   h=10 s −5.8%. The earlier figures overstated telemetry's value.
2. Request arrival time now uses AIPerf's `credit_issued_ns` (scheduled time)
   when present, instead of `request_start_ns` (send time), to avoid hiding
   queueing delay when the client is overloaded.
New test `test_gain_is_measured_against_the_best_baseline`; 15 tests pass.

### L011 · plan
`scripts/power_probe.sh`: 20 s idle + 120 s fixed matmul load per Windows power
mode / power source, read-only. Motivation: L009 showed an enforced 70 W cap
(default 95 W, range 5–175 W). If the cap depends on mode or source, capacity
has a discrete, external, scheduler-invisible component, and every E0 run must
fix the mode.
