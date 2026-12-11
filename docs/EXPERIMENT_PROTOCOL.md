# Experiment protocol: Phase 0 and E0

*Version 1, December 2026. Changes to this protocol are recorded in
[experiments/LOG.md](../experiments/LOG.md) before the runs they affect.*

This protocol fixes, before any data exists, what we measure, how, and how the
results will be judged. Its purpose is to keep the evidence in charge: no
scheduling algorithm is chosen until E0 and E1 show a measurable opportunity.

## 1. Questions E0 answers

| ID | Question | Main output |
| --- | --- | --- |
| Q1 | How much does the GPU's effective capacity change during sustained serving, and on what time scale? | Capacity trace `s(t)`; its spread at 1 s, 10 s and 60 s; autocorrelation time |
| Q2 | Do clocks, power, temperature or throttle flags move **before** step time does? | Lead/lag per signal; added predictive value over a reactive (EMA) predictor at 1, 5, 10 and 30 s horizons |
| Q3 | Do prefill and decode respond differently to clock changes (H1b)? | Elasticity of step time to SM clock, decode-only against prefill-heavy steps |
| Q4 | What does the drift do to SLO attainment, especially near saturation? | Attainment against capacity at arrival time; early against late attainment at equal load |
| Q5 | Are predictable and unpredictable capacity changes different? | Q1 to Q4 reported separately for each kind (Section 5) |

## 2. Definitions

- **Step:** one vLLM engine iteration (one forward pass over the scheduled batch).
  Its GPU time `elapsed_ms` is measured by vLLM with CUDA events
  (`--enable-logging-iteration-details`) and recorded by our stat-logger plugin.
- **Cost model:** `elapsed = s(t) * (b0 + b1*prefill_tokens + b2*decode_reqs + b3*decode_kv_tokens + b4*prefill_kv_tokens)`.
  The coefficients come from a **calibration run** on a cool GPU (Section 4.2),
  where `s = 1` by definition.
- **Capacity trace `s(t)`:** observed step time divided by the calibrated
  prediction, median per 1 s bin. `s = 1.3` means the same work took 30% longer
  than at the calibration reference.
- **SLO classes**, taken from MLPerf Inference for Llama-3.1-8B, so that targets
  are not ours to tune:
  - *server*: TTFT ≤ 2 s and TPOT ≤ 100 ms;
  - *interactive*: TTFT ≤ 0.5 s and TPOT ≤ 30 ms.
  We use AIPerf's inter-token latency as TPOT.
- **SLO attainment:** met requests divided by **all requests sent**. Errors,
  timeouts, cancellations and rejections are failures. This applies to every
  policy and baseline, including our own.
- **Goodput:** met requests per second, with the same denominator rule.

## 3. Why a calibration run is required (a failed assumption, kept on record)

The first analysis design fitted the cost model and `s(t)` from the same run.
On the fake engine with a planted 1.5× slowdown, it recovered only about 1.29×
(correlation 0.82 with the truth). The reason is structural, not a bug: during a
slowdown the queue grows, so batches get larger, and batch size changes slowly
within each time bin. From one run, "the GPU got slower" and "the batches got
bigger" cannot be told apart. Real vLLM runs have the same structure.

With the cost model fixed from a separate calibration run, the same data gives
exactly 1.5× and correlation 1.0. The joint fit stays in the code only as a
labelled fallback. Regression tests: `tests/test_analysis.py`
(`test_joint_fit_is_confounded_and_flagged`,
`test_calibration_reference_removes_the_confound`).

Consequences:
- Every E0 analysis names its calibration run.
- A calibration is valid only if its SM clock is stable (`sm_clock_cv` reported)
  and only for the same model, vLLM version, flags and power mode.
- Steps whose work mix falls outside the calibrated range are counted and reported.

## 4. Procedure

### 4.1 Phase 0: tooling check (once per machine)

`bash scripts/phase0_check.sh --smoke` records the system, installs pinned
versions (vLLM 0.35.0, AIPerf 0.14.0), checks that PyTorch sees the GPU and its
architecture, that the step-log plugin is registered, which NVML fields work
(idle against load), the achieved sampling interval, whether `nsys` and `ncu`
exist, the unit tests, and a 2-minute vLLM smoke run with step timing.

**Phase 0 passes when:** step rows carry `elapsed_ms`; NVML reports SM clock,
power and temperature; sampling runs at ≤ 100 ms. If WSL2 blocks any of these,
the fix (native Linux, newer driver) is decided and logged before E0.

### 4.2 Run order for E0 (per machine and power mode)

| Order | Config | Purpose | Approx. time |
| --- | --- | --- | --- |
| 1 | `01_calibration.yaml` | Cost model at the cool reference | 6 min |
| 2 | `02_saturation_sweep.yaml` | Find the knee where attainment collapses | 15 min |
| 3 | `03_sustained_decode.yaml` (E0a) | Natural drift, decode-dominated | 47 min |
| 4 | `04_sustained_prefill.yaml` (E0b) | Natural drift, prefill-dominated (H1b) | 21 min |
| 5 | `05_near_saturation.yaml` (E0c) at 70%, 85%, 95% of the knee | SLO impact of natural drift | 3 × 31 min |
| 6 | `06_predictable_disturbance.yaml` (E0d) at 85% | Predictable capacity changes | 21 min |
| 7 | `07_unpredictable_disturbance.yaml` (E0e) at 85% | Unpredictable capacity changes | 21 min |

Rules:
- **Cool start:** at least 10 minutes idle before runs 1, 2 and each repeat of 3
  to 7, unless the run is explicitly a heat-soaked condition. The GPU
  temperature at start is in the telemetry, so this is checked, not assumed.
- **Conditions are mandatory:** every run records power source, Windows power
  mode and an ambient note (`--var POWER_SOURCE=… --var POWER_MODE=… --var AMBIENT=…`).
  The runner refuses to start without them.
- **Conditions are measured, not typed (added after LOG L012):** under WSL2 the
  runner reads the Windows power source and power mode (`capdrift-hoststate`)
  before, during (every 5 s, `host.jsonl`) and after each run, and refuses to
  start if they differ from the declared values. Use
  `POWER_MODE=best_performance|balanced|best_power_efficiency`.
- **Power-state stability gate (added after LOG L012):** the enforced GPU power
  limit was seen at 35, 70 and 120 W on the same laptop on one evening, and
  changed once in the middle of a probe. A run whose enforced limit or measured
  host state changes is not a calibration reference (`capdrift-e0 --calibrate`
  refuses it) and is reported as such in every analysis (`power_stability`).
  Before E0 on a machine, the power-limit behaviour is characterised with
  `capdrift-power-repro` (counterbalanced A B B A, host state verified) and the
  E0 power configuration is chosen as one whose limit is reproducible.
- **Calibration noise floor:** calibration is repeated 3 times
  (`--repeat 1..3`) and compared with `capdrift-e0 <cal1> --compare <cal2> <cal3>`;
  the spread of the cost model across repeats is the floor below which a
  capacity change is not interpreted. Three repeats on one evening agreed within
  ~1 % for the dominant terms (L019); that is **not yet an established floor**
  (L020): a floor needs repeats on different days and in both memory states.
- **Every sent request is accounted for (added after LOG L013):** AIPerf runs
  use `--benchmark-grace-period inf` with `--request-timeout-seconds 300`, so
  every sent request ends as a completed or an error record. The analysis also
  reads AIPerf's own sent count and counts any request without a record as a
  failure (`attainment_over_sent`).
- **Repeats:** at least 3 per configuration for E0c to E0e, in rotated order
  across days, so that order and room temperature do not line up with conditions.
- **Model:** `meta-llama/Llama-3.1-8B-Instruct` (the MLPerf model). If access is
  not granted, `Qwen/Qwen2.5-7B-Instruct`, logged as a deviation.
- **Nothing else on the GPU** during runs except the planned disturbance. Close
  games, browsers with GPU acceleration and video calls; note exceptions.
- **CPU load is a GPU capacity input on this laptop (added after LOG L021):** a
  CPU-only load lowered the enforced GPU limit by ~20 W within 0.3 s, slowed
  prefill by ~20 % through the SM clock, and coincided with a switch to the slow
  memory state that lasted 9 minutes. So: nothing CPU-heavy on the host during
  runs (builds, indexing, browsers), `cpu_util_pct` is recorded with the GPU
  telemetry (it covers the WSL VM only, not Windows), and when conditions differ
  in client or frontend CPU use (e.g. different offered loads), the limit and
  memory-state shares are reported per condition and treated as covariates.

### 4.3 Analysis

`capdrift-e0 <run> --reference <calibration run>` writes `analysis/summary.json`,
`report.md`, `capacity_trace.csv` and figures into the run directory. Run it
with both SLO classes:
`--slo-ttft-ms 2000 --slo-itl-ms 100` and `--slo-ttft-ms 500 --slo-itl-ms 30`.

## 5. Predictable and unpredictable capacity changes

| Kind | Sources | Could a scheduler know it in advance? |
| --- | --- | --- |
| **Predictable** | Slow heat soak under sustained load (E0a to E0c); disturbance on a fixed schedule (E0d); a power-mode change at a planned time | Yes, from the trend or the schedule |
| **Unpredictable** | Disturbance at random times (E0e); unplugging from AC at a random time (optional E0f, done by hand and logged); background applications | No; at best seen early through telemetry |

They are always analysed and reported separately. A method that helps only with
predictable changes is a weaker (but still reportable) result.

The disturbance in E0d and E0e is **contention** from another process on the
GPU, which is a different mechanism from thermal or power throttling caused by
the serving load itself. Both are capacity changes for the scheduler, but the
paper must not present contention results as throttling results.

## 6. The oracle (defined now, built in E1)

An **information oracle** is the same scheduling policy as the one under test,
but given the true future capacity trace `s(t)` instead of a prediction.

- It is evaluated in a discrete-event simulator that replays the recorded
  arrivals and the measured `s(t)` of a real run, using the calibrated cost model
  for step times.
- **Its result is the upper bound for any capacity predictor used with that
  policy.** The gap between the oracle and the best reactive baseline is the
  *opportunity*; the share of that gap a real predictor closes is the
  *achievement*.
- The simulator is validated before use: for the reactive baseline, simulated
  and measured attainment on the same run must agree within the run-to-run
  spread. If they do not, the simulator is fixed first.
- A clairvoyant offline optimum (full knowledge of arrivals and capacity,
  solved exactly on small instances) may be added later as a looser bound on
  what *any* policy could do. It is not required for the E1 gate.

## 7. Decision gates (impact-based)

There is **no fixed variation threshold.** A small drift that costs many SLOs
near saturation matters; a large drift that costs none does not.

**Gate after E0 (go to E1 or not):** proceed if, in at least one realistic
condition, capacity changes are associated with a drop in SLO attainment larger
than the run-to-run spread. Typical evidence: in E0c at 85% to 95% load,
attainment in the slowest capacity quartile is below the fastest quartile by
more than the spread across repeats; or late attainment is below early
attainment at equal load. If no condition shows this, the main hypothesis is
reported as not supported on this hardware, and we move to the fallback
hypotheses in RESEARCH_DIRECTION.md.

**Gate after E1 (commit to an algorithm or not):** proceed only if the
information oracle beats the best reactive baseline by more than the spread
across repeats, at loads between 70% and 100% of saturation, counting rejections
as failures. If the oracle gap is small, no predictor can help, and that is the
finding.

Telemetry lead time (Q2) decides **what kind** of predictor is worth building,
not whether to continue: with no lead, the remaining options are reactive
correction and policies that are robust to drift.

## 8. Benchmarking tools and public benchmarks

- **NVIDIA AIPerf (0.14.0) is the load generator for every run from the start.**
  We use its synthetic and trace workloads, Poisson arrivals, goodput with
  explicit SLOs, time slices, per-request records and pynvml GPU telemetry. Our
  own tools add only what AIPerf cannot see: per-step GPU time from inside vLLM
  and 50 ms telemetry for lead/lag analysis.
- **MLPerf Inference:** we adopt its Llama-3.1-8B latency constraints as our SLO
  classes. An official MLPerf submission (LoadGen harness, compliance tests,
  audit) is out of scope for a laptop study. Whether the current rules include
  an edge category for this model, and whether the constraints changed after
  v5.1, must be checked against the official rules before we cite them.
- **InferenceX (SemiAnalysis):** results are official only from their own
  repository and hardware, so we cannot submit. We can reuse its workloads:
  AIPerf 0.14 includes an InferenceX AgentX scenario (`--scenario
  inferencex-agentx-mvp`). A run with it is planned for E1, to show our results
  hold on a public, agentic workload and not only on our synthetic ones.
- **Real traces for E1:** ShareGPT (AIPerf `--public-dataset sharegpt`), and the
  Mooncake trace format, which AIPerf supports, for bursty arrivals.

## 9. Validation beyond the laptop

The final research must include at least one non-laptop NVIDIA GPU (a desktop
card or a rented data-center GPU). There, capacity changes are induced by
setting a lower power limit if the provider allows it, or by the same
contention disturbance. Claims are scoped to the platforms where they hold; a
laptop-only effect is reported as laptop-only.

## 10. Experiment log and data

- **Log:** [experiments/LOG.md](../experiments/LOG.md), append-only. Every run,
  including failed runs and refuted hypotheses, gets an entry: ID, date,
  question, config and variables, run directory, outcome, decision.
- **Run directories** (`runs/<UTC time>_<name>_r<repeat>/`) hold the config as
  run, the manifest (commands, timestamps, exit codes, versions, git commit and
  whether the tree was dirty), `nvidia-smi -q`, `pip freeze`, the vLLM and AIPerf
  logs, and all raw data, gzip-compressed. Nothing is deleted.
- **Storage:** run directories under about 50 MB are committed. Larger ones are
  uploaded as GitHub release assets, with a SHA-256 hash in the log entry.
- **Baselines:** every baseline result is kept and reported, including ones
  that beat our method.
- **Reproducibility:** pinned package versions, seeds derived from the config and
  repeat number, and the exact commit. A run with a dirty tree is marked and is
  not used for headline results.
