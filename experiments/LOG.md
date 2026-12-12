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

### L012 · 2026-12-09 · observation (hardware characterisation, not an inference result)
Three runs of `scripts/power_probe.sh` on the laptop, back to back (summaries
pasted by the user; **raw traces are on the laptop**, `power_probe/`, not yet in
the repository, so this entry rests on the printed summaries only). Each probe:
20 s idle, 120 s fp16 matmul load; summary windows are the first and last ~20 s
of the load window (t > 25 s), which may include torch start-up.

| start (UTC) | label typed by user | enforced limit, first→last (W) | power median, last 20 s | SM clock, first→last (MHz) | mem clock, last (MHz) | temp (°C) |
| --- | --- | --- | --- | --- | --- | --- |
| 22:24 (Phase 0 NVML check) | ac, best performance | 70 | 69.8 | median 1425 | n/a | 34→41 |
| 22:41:28 | ac_best-performance | 35 → 35 | 35.0 | 555 → 532 | 810 | 38→40 |
| 22:44:03 | ac_balanced | **35 → 120** | 119.7 (max 140.4) | 532 → 1882 | 9001 (max 11001) | 39→53 |
| 22:46:44 | battery_balanced | 120 → 120 | 119.8 | 1875 → 1860 | 9001 | 55→61 |

Throttle reason in all three: `sw_power_cap` only (no thermal reasons).

**What these data show:**
- The enforced power limit of this GPU, under the same load, was 70, 35 and
  120 W within ~25 minutes, without any change made through NVML. In the 35 W
  state the SM clock was ~17 % of its maximum (532 of 3090 MHz) and memory ran
  at 810 MHz; at 120 W, 1882 and 9001 MHz. This is a ~3.5× change in available
  clock from a setting outside the GPU.
- The 35 → 120 W change happened **during** the "ac_balanced" load, at some time
  between the first and last 20-s summary windows (≈ 45 to 125 s into the
  trace). The exact time, its duration and the preceding signals need the raw
  trace (`capdrift-power`, below).
- The 120 W state then persisted into the next probe.

**What they do not show (labels are unverified):**
- The labels are what was typed, not measured. The probes started 5 to 15 s
  after the previous one ended (from directory timestamps and the ~150 s probe
  length), which is short for changing the power mode, and shorter still for
  unplugging the charger and changing the mode. The terminal paste also shows
  the next command typed while the "battery" probe ran.
- A sustained 120 W GPU draw on battery is unusual for laptops, whose firmware
  usually caps the dGPU on DC power. Together with the timing, the
  "battery_balanced" label is doubtful; the laptop may still have been on AC.
- "Best performance → 35 W, balanced → 120 W" is **not** supported as a causal
  statement: the sequence is monotone in time (70 → 35 → 120, then persisting),
  so mode, time, order, temperature and any delayed policy change are confounded.

**Candidate explanations (hypotheses, none tested):** (a) an OEM/vendor
controller (vendor-app performance profile, NVIDIA Dynamic Boost/Platform
Controllers) sets the dGPU limit, independently of or with a delay after the
Windows power mode; (b) a Windows mode change applied with a lag of tens of
seconds; (c) a policy reacting to load or temperature (35 W at 38–40 °C does not
look thermal). Next step: verify the host state and repeat in counterbalanced
order (L014).

**Consequence for E0:** the enforced limit is a discrete, external
capacity setting that can change mid-run. Until it is characterised, it is a
**confound** for calibration, not a finding about scheduling. It is recorded here
as a hardware observation only; no claim about inference performance or SLOs
follows from it.

### L013 · 2026-12-09 · failed assumption (measurement): AIPerf drops in-flight requests at the end
Open item from the progress report ("does AIPerf record requests unfinished at
the end?"), tested on the fake engine (overloaded: Poisson 150 req/s for 20 s,
`--benchmark-grace-period 3`, `--request-timeout-seconds 8`):
AIPerf **sent 3004** requests; `profile_export.jsonl` held **2143** (320 ok, 1823
timeout errors). The **861 requests still in flight when the grace period ended
were cancelled and have no record at all**. They were all issued in the last
~6 s of the window, i.e. they are the most-delayed requests. AIPerf's own
summary reports `request_count` 320 and `error_request_count` 1823; the 861 are
only visible in its log (`sent=3,004 … cancelled=861`).
Impact: with the previous configs (grace 30–60 s), a run that falls behind near
saturation would have under-counted failures exactly where capacity is short,
biasing E0c–E0e towards better attainment.
**Fix:** (1) all E0 configs now use `--benchmark-grace-period inf` with
`--request-timeout-seconds 300` (fake configs: 60). Re-test with `inf`: 3004 sent,
**3004 records**. (2) `capdrift/analysis/e0.py:aiperf_accounting` reads AIPerf's
sent count from its log, and `slo_impact` reports `attainment_over_sent`, which
counts any unrecorded request as a failure, plus a warning. Test
`test_unrecorded_requests_count_as_failures`.
Side observation: the fake engine does not abort a sequence when the client
disconnects, so a second run against the same engine inherits the backlog (the
`inf` re-test had 3004 errors for that reason). Real vLLM aborts on disconnect;
the runner starts a fresh engine per run, so runs are not affected.

### L014 · 2026-12-09 · method change: measured run conditions, power-stability gate, repro protocol
In response to L012:
- `capdrift/hoststate.py` (`capdrift-hoststate`): reads from WSL, through
  `powershell.exe`, the Windows power source (`PowerLineStatus`), battery state,
  the Windows 11 power-mode overlay (registry AC/DC values and the effective
  overlay from `PowerGetEffectiveOverlayScheme`), the active plan, and, once, the
  maker/model, video controllers and NVIDIA/OEM services and devices. Read-only.
  The overlay-GUID-to-name table should be checked once against the Settings app.
- The runner records host state before, during (5 s) and after each run and
  **refuses to start if the declared conditions do not match**
  (`--allow-condition-mismatch` to override; recorded in the manifest).
- `capdrift-e0`: new `power_stability` section in every analysis; `--calibrate`
  **refuses** a run whose enforced limit or host state changed.
- `capdrift/analysis/power.py` (`capdrift-power`): per trace, every enforced-limit
  change with UTC time bracketed by adjacent samples, time since load start,
  hardware response time (90 % of the new power/clock level), throttle and
  P-state events and signal medians in the 10 s before and after, host state
  around it, and a chronology across traces.
- `capdrift/power_protocol.py` (`capdrift-power-repro`): one continuous
  recording; an "as found" step, then A B B A (AC best performance / AC
  balanced), each step started only after the host *reports* the requested
  state; 60 s settle; load; optional battery step; a 10-minute soak with nothing
  touched. Reports the limit per verified state, whether repeats agree, and the
  lag from the host's mode change to the NVML limit change.
- `scripts/power_probe.sh` now saves host state before/after and every 2 s.
- Analysis outputs now carry library versions and the git SHA; `capdrift-e0
  <cal1> --compare <cal2> <cal3>` gives the run-to-run spread of the cost model
  (calibration noise floor).
Tests: 24 pass (8 new for power/host state, 1 for request accounting). None of
these tools has yet run on the laptop.

### L015 · 2026-12-09 · observation (hardware characterisation): the 35 → 120 W transition, from raw traces
Raw traces now in the repository (`power_probe/20261209T22*`, `phase0/`, commit
c66621d); analysis `capdrift-power` → `power_probe/report/` (run on the laptop).
**Host, measured** (`capdrift-hoststate`, taken *after* the probes, at the start
of the repro protocol): Alienware 18 Area-51 (AA18250); RTX 5090 Laptop + Intel
iGPU (hybrid graphics); AC, charging, 55 %; effective Windows power-mode overlay
`00000000-…` (balanced; the registry AC/DC overlay values are empty on this
machine, so only the effective-overlay API reports the mode); services include
Alienware Client Management Service, Dell TechHub, SupportAssist; device
"NVIDIA Platform Controllers and Framework" present and OK (Dynamic Boost
platform). The three probes themselves have **no** host-state record; their
labels remain unverified.

**The transition** (trace `20261209T224403Z_ac_balanced`, 50 ms sampling):
- 35 → 55 W at **22:46:01.397Z**, 55 → 95 W at 22:46:01.548Z, 95 → 120 W at
  22:46:01.648Z: a three-step staircase completed in **≈ 0.25 s** (each step
  bracketed to ±0.05 s), 116.4 s after the trace started and **96.5 s after the
  load started**. The trace started 10.4 s after the previous probe ended; the
  user reports switching the mode in between, so if the mode switch caused it,
  the lag was ≳ 2 minutes. That is not established.
- **No precursor** at 50 ms resolution in the 10 s before: power pinned at the
  35 W cap (85 % of samples ≥ 95 % of the limit), SM 517 MHz, memory 810 MHz,
  temperature steady at 41 °C, utilisation 95 %, P5, no throttle-reason change.
  The first change of any other signal (P5 → P4, memory 810 → 9001 MHz) is in
  the **same sample** as the first limit step. Nothing measured on the GPU side
  anticipates it; it looks commanded from outside the GPU.
- Response: SM clock reached 90 % of its new level 0.35 s after the last step
  (1890 MHz median in the next 10 s), power 0.05 s; temperature rose 41 → 50 °C
  in 10 s and 53–55 °C by the end.

**The 35 W state is not just a lower power cap.** In it the GPU stayed in
**P5 with memory at 810 MHz** (of 14001) under load, versus P4/P2 and 9001 MHz at
120 W. Memory bandwidth, which bounds LLM decode, is therefore also capped in
that state — likely far more than the SM clock ratio suggests. To be measured
directly; not assumed.

**Other facts from the raw files:** the Phase 0 trace (22:26:44Z) held 70 W
throughout; nvidia-smi reports the limit under "GPU Ceiling Power Limit ·
Current Power Limit" with "Requested Power Limit: N/A" in every snapshot, i.e.
nothing requested a limit through the NVIDIA tools; the "SW Power Capping" and
"SW Thermal Slowdown" event counters are identical in every snapshot, which looks
like a driver reporting artefact and is not read as thermal throttling.
So on one evening: 70 W (22:26) → 35 W (22:41–22:46:01) → 120 W (22:46:01 onward).

**Analysis change:** `power_stability` now also compares a run's enforced limit
with its calibration reference's and warns if they differ; `battery_percent` is
reported in percent (.NET returns a fraction).

### L016 · 2026-12-10 · result (hardware characterisation): power source sets the regime; Windows power mode does not; the limit is modulated under sustained load
Data: `power_probe/20261209T232747Z_repro/` (complete protocol: as found, A B B A,
10-min soak; host state measured every 2 s) and `power_probe/20261209T230932Z_repro/`
(first attempt, interrupted by the stdin bug fixed in a01201a; its as-found step
and the unplug event are usable). Times UTC. Hardware characterisation only.

**1. Windows power mode had no effect on the enforced limit (on AC).**
Every step verified by the host (overlay GUIDs: best performance
`ded574b5-…`, balanced `00000000-…`; confirmed against the Settings app):

| step | verified host state | limit during idle | limit under load (p5 / p50 / p95) | SM p50 | mem p50 | temp p50 |
| --- | --- | --- | --- | --- | --- | --- |
| as found (run 1, 23:09) | AC, balanced | 120 | 120 / 120 / 120 | 1860 | 9001 | 60 |
| as found (run 2, 23:28) | **battery**, balanced | 70 | 70 / 70 / 70 | 1425 | 9001 | 49 |
| 01 A | AC, best performance | 120 | 120 / 120 / 120 | 1852 | 9001 | 60 |
| 02 B | AC, balanced | 120 | 120 / 120 / 120 | 1852 | 9001 | 62 |
| 03 B | AC, balanced | 120 | 120 / 120 / 120 | 1852 | 9001 | 62 |
| 04 A | AC, best performance | 120 | 116 / 120 / 120 | 1845 | 9001 | 65 |
| soak (nothing touched) | AC, best performance | 120 | 100 / 120 / 120 | 1822 | 9001 | 74 |

Balanced and best performance give the same 120 W ceiling, in both orders and
in both repeats. Switching mode on AC (23:36:13, 23:45:28) changed nothing at the
time of the switch.

**2. Power source switches the regime within the host-sampling interval.**
- Unplug (run 1): NVML limit 120 → 70 W (with a 50 ms dip to 55 W) at
  23:26:19.7; the host first reported battery at 23:26:21.4 (2 s polling).
- Plug in (run 2): 70 → 120 W in two steps between 23:31:52.48 and 23:31:52.73;
  host first reported AC at 23:31:52.62. Two brief 120 → 95 W blips followed
  (23:32:03, 23:32:14), then 120 W held.
So the ceiling follows the power source within ≲ 2 s (bounded by host polling),
in ≤ 0.25 s steps, like the 35 → 55 → 95 → 120 W staircase of L015.

**3. Revised reading of L012/L015 (still a hypothesis, to confirm with the user):**
the Phase 0 check (70 W, typed "ac") matches the battery regime measured here, and
the 22:46:01 staircase to 120 W matches a plug-in event. The earlier labels were
typed, not measured (L012), and Settings showed that "best performance" had in
fact never been selected for AC before today's protocol. **The 35 W state was
not reproduced** today: battery gave 70 W at 79–85 % charge. Its cause is open
(candidates: battery at lower charge — it was ≈ 55 % at 23:09 and lower before;
an adapter/charging state; an Alienware Command Center mode). Not claimed.

**4. On AC the limit is modulated below the 120 W ceiling under sustained load.**
Steps 01–03 (cool start, ≤ 65 °C): limit at 120 W 100 % of the time. Step 04
(started warmer, 65–69 °C): below the ceiling 9.8 % of the time (dips to 110.6
W). Soak (10 min, 67–77 °C, nothing touched): episodes from 23:48 onwards, growing
with temperature; deepest at 23:57:30–23:58:11, 120 → 85 W held ~6 s, then a
~30 s ramp back to 120 W; below ceiling 9.8 % of the soak. Throughout, the only
throttle reason was `sw_power_cap` — **no thermal reason is reported**, so this
capacity loss is visible to NVML only through the enforced limit itself. In the
first run the limit also dipped to ~101 W while the GPU was *idle* (23:16–23:18),
while the user was operating Windows Settings; consistent with a CPU/GPU shared
power budget (Dynamic Boost, device present per L015), not tested.

**Relevance (a hypothesis-generating observation, not a result):** on this machine
there are two distinct mechanisms. (a) Discrete regimes set by power source
(70 vs 120 W, earlier 35 W) — an experimental confound to control. (b) Continuous
platform modulation of the enforced limit under sustained heat and possibly CPU
load, with no thermal throttle flag — a candidate source of the natural capacity
drift H1 is about, and the enforced limit is an observable that may *lead* clock
changes. Whether it changes vLLM step time or SLOs is untested.

**Method changes:**
- `power_stability` rewritten: separates **regime changes** (ceiling moves by
  > 5 W across 10-s windows, or host state changes) from **modulation** below
  the ceiling (fraction of time > 2 W below). Calibration requires one regime
  and ≤ 1 % modulation; analyses report both. Applied to this protocol: 01–03
  calibration-grade; 04 and soak not (modulation 9.8 %; the soak's 6-s 85 W
  plateau also registers as a separate regime). Reference comparison now uses
  the ceiling.
- **E0 power configuration chosen:** AC, Windows power mode **balanced** (same
  ceiling as best performance, and the Windows default the machine returns to),
  battery ≥ 95 %, cool start (≤ 45 °C). Calibration is short enough (≈ 6 min)
  to stay in the unmodulated range seen in steps 01–03; the gate checks this.

### L017 · 2026-12-11 · observation (first real-model data; n = 1 run): during serving, the GPU switches between two memory-clock states, and decode steps are ~18 % slower in the slower one
Run: `runs/20261211T011829Z_e0_calibration_r1` (Llama-3.1-8B-Instruct, vLLM 0.35.0,
6 calibration phases, 451 s). Host measured throughout: AC, balanced, charging
84 → 92 % (the plan said ≥ 95 %; started at 83–84 %). GPU idle 38–40 °C at start.

**The calibration gate refused the run**, correctly: one power regime (ceiling 120 W,
host state constant), but the enforced limit was below the ceiling **45.6 % of the
time** (min 85.4 W). The matmul probes on the same machine and configuration a day
earlier (L016, steps 01–03) had 0 %. Dips appeared already at 49–51 °C, and the
limit also moved during vLLM start-up while the GPU was idle, so this is not only
heat. Untested candidate: CPU load from vLLM and AIPerf, which run on the same
laptop, taking part of a shared CPU/GPU budget (the matmul probe used almost no
CPU). Battery charging is a second candidate.

**What changes step time is the memory clock, not the SM clock.** Each vLLM step
joined to the nearest NVML sample. Pure-decode steps ran in two states: P2 with
memory at **11001 MHz** (66.8 % of decode steps) and P4 with memory at **9001 MHz**
(33.0 %). Same work, matched on decode batch size and decode KV tokens
(`memory_state_effect`; 9 cells with ≥ 20 steps in both states):

| decode reqs | decode KV tokens | n slow / n fast | step time, 9001 / 11001 MHz |
| --- | --- | --- | --- |
| 1 | ≤ 2k | 59 / 2026 | 1.204 |
| 2–4 | 5–10k | 52 / 160 | 1.189 |
| 5–8 | ≤ 2k | 296 / 173 | 1.195 |
| 5–8 | 2–5k | 773 / 462 | 1.190 |
| 9–16 | 20–50k | 609 / 243 | 1.187 |
| 17–32 | 5–10k | 527 / 740 | 1.178 |
| 17–32 | 10–20k | 32 / 152 | 1.235 |
| 17–32 | 20–50k | 132 / 682 | 1.166 |
| 33–64 | 20–50k | 68 / 406 | 1.166 |

Weighted mean **1.185**; the memory-clock ratio is 11001 / 9001 = 1.222. In the slow
state the SM clock was *higher* (median 1965 vs 1755 MHz), and within the fast
state SM clock and step time are uncorrelated (r = −0.05, n = 1756 steps at batch
~32). Consistency check: batch-1 decode reads ~16 GB of weights per step: 16 GB /
23.27 ms ≈ 690 GB/s in the fast state, ≈ 570 GB/s in the slow state; that is
memory-bound decode, and it also shows `elapsed_ms` is plausible GPU time for this
model (cf. the open caveat in L009, which concerned a 0.5B model).
The slow state coincides with a lowered limit (median limit 110 W in P4 vs 119 W
in P2) but not perfectly (decode_c1 ran in P2 at 110–115 W).

**Status:** one run, one machine, one evening. It is the first measurement in
this project of **capacity changing by ~18 % during LLM serving, in discrete
state switches, with no thermal throttle flag**, and with the state directly
visible in NVML (memory clock / P-state). It bears on H1 (capacity drift exists
and is observable) and on H1b (it hits memory-bound decode through the memory
clock, not the SM clock, the opposite of the SM-clock focus in the original plan).
Not yet shown: that it recurs (repeats 2 and 3), what triggers it, how long states
last, whether a scheduler could anticipate it, or any SLO effect.

**Method change: reference-state calibration.** A cool start does not prevent the
switching, so "s = 1 over the whole calibration run" is false here. `capdrift-e0
--calibrate` now (a) refuses only if the *regime* changed (power source/mode, or
the ceiling over 60-s windows; the earlier 10-s window counted modulation as regime
changes), and (b) when the limit was modulated, fits the cost model **only on
steps in the reference state**: the fastest memory-clock state holding ≥ 20 % of
steps, at the limit ceiling. s(t) is then measured relative to that state. This
run: 3254 of 8693 steps kept (37.4 %), residual CV **0.036**; intercept 23.19 ms,
0.064 ms per decode request, 0.20 ms per prefill token. Coverage gap: kept steps
reach only 38 concurrent decode requests, so the model is extrapolated beyond
that. `memory_state_effect` is now reported with every calibration.
New test `test_memory_state_effect_recovers_a_planted_ratio`; 28 tests pass.

**Next:** calibration repeats 2 and 3 (same configuration, battery ≥ 95 %) to see
whether the two states, their shares and the 1.18 ratio recur; then compare the
three reference-state fits (`--compare`).

### L018 · 2026-12-11 · result (n = 2 runs): the memory-state effect reproduces; state labelling fixed for single-sample flickers
Run 2: `runs/20261211T013031Z_e0_calibration_r2`, same configuration as r1 (AC,
balanced, measured; battery 95 %). It started **~4 min** after r1 ended (protocol:
10 min idle), at 42 °C (r1: 38 °C); max 67 °C (r1: 68 °C).

**Method fix found while comparing r1 and r2.** The first r2 fit showed matched
ratios near 1.0 at batch 1 (1.027, 1.012), against 1.20 in r1. Inspection: in that
phase the "9001 MHz" steps were isolated single NVML samples among 11001 MHz
samples, and their step times were fast-state times (≈ 23.4 ms). A lone reading is
not a state. `join_state` now labels a step only if the memory clock was constant
over a 0.5-s window centred on it (7–9 % of steps left unlabelled). New test
`test_single_sample_flickers_do_not_label_steps`. Both runs re-analysed with it:

| | r1 | r2 |
| --- | --- | --- |
| power limit below ceiling (share of run) | 45.6 % | **73.2 %** |
| decode steps in slow state (9001 MHz) | 32.1 % | **56.9 %** |
| matched cells (≥ 20 steps per state) | 7 | 6 |
| step-time ratio, slow / fast, range over cells | 1.169–1.204 | 1.107–1.226 |
| **weighted ratio** | **1.185** | **1.187** |
| reference-state steps kept for the fit | 3022 (34.8 %) | 1058 (13.4 %) |
| residual CV of the fit | 0.030 | 0.017 |

**Reproduced:** the slow state costs **~19 %** of decode step time in both runs
(1.185 vs 1.187), close to the memory-clock ratio 1.222. **Not stable:** how
*often* the machine is in the slow state (32 % → 57 % of decode steps), with r2
started warmer and sooner. So the size of the step is a property of the hardware
states; the time spent in each is an uncontrolled variable — the drift itself.

**Cost model across the two reference-state fits** (`--compare`): intercept
23.15 / 23.36 ms (CV 0.6 %), prefill 0.200 / 0.203 ms per token (CV 0.8 %);
per-decode-request 0.064 / 0.077 ms (CV 13 %) and per-KV-token terms (CV 10–35 %)
vary more, but contribute ≤ 3 ms at the calibrated batch sizes. Coverage: both
fits reach only 38–40 concurrent decode requests in the fast state.

**Protocol deviation:** r2 did not get the 10-minute idle. Recorded; r3 will.

### L019 · 2026-12-11 · result (n = 3 calibration runs) and next test: CPU-load coupling
Run 3: `runs/20261211T014055Z_e0_calibration_r3`. Idle gaps actually taken
(from manifests): r1 → r2 **4.5 min**, r2 → r3 **3.75 min** (protocol: 10 min;
both deviations recorded). Start temperatures 38 / 42 / 43 °C; maxima 68 / 67 / 68 °C.
Battery at start/end: r1 84 → 92 % (charging), r2 95 → 98 %, r3 99 → 99 %.

| | r1 | r2 | r3 |
| --- | --- | --- | --- |
| limit below 120 W ceiling | 45.6 % | 73.2 % | 79.7 % |
| decode steps in slow memory state (9001 MHz) | 32.1 % | 56.9 % | 62.2 % |
| **slow / fast step time, weighted** | **1.185** | **1.187** | **1.168** |
| matched cells, range | 1.169–1.204 | 1.107–1.226 | 1.090–1.199 |
| reference-state steps kept | 3022 | 1058 | 710 |
| fit residual CV | 0.030 | 0.017 | 0.016 |

Cost model, three reference-state fits (`--compare`): intercept 23.15 / 23.36 /
23.45 ms (CV 0.7 %), prefill 0.200 / 0.203 / 0.200 ms per token (CV 0.8 %); the
small terms vary more (per decode request CV 11 %, per prefill-KV token CV 70 %,
the latter from little data). **Calibration noise floor for the dominant terms:
≈ 1 %.** Analysed against r1's reference, r3's capacity trace has median s = 1.149
and is ≥ 10 % slower 59 % of the time.

**Conclusions so far (one machine, one evening, 3 runs):**
1. The slow memory state costs **17–19 %** of decode step time, reproducibly.
2. The share of time in it is **not** reproducible: 32 → 57 → 62 %, rising with
   each run. Confounded: shorter idle gaps, warmer starts, run order.
3. **Battery charging is unlikely to be the trigger:** r3 had the most slow state
   at 99 % battery (not charging much), r1 the least while charging from 84 %.
4. Still untested: CPU load. vLLM and AIPerf run on the same laptop's CPU.

**Next test (planned before running):** `configs/e0/08_cpu_coupling.yaml`. Constant
serving work (decode, concurrency 8, 10 min) and a **CPU-only** disturbance, busy
loops on all cores with no GPU work, ON 60 s every 120 s. New: `capdrift.disturb
--kind cpu`; analysis `disturbance_effect` compares ON and OFF intervals (5 s after
each switch excluded): enforced limit, memory-clock shares, and pure-decode step
time matched on batch size. **Prediction if the shared-budget hypothesis holds:**
during CPU-ON the limit drops, the 9001 MHz share rises and step time rises toward
~1.18×. **If not:** no ON/OFF difference beyond the run's own drift. Either outcome
is logged. Test: `test_disturbance_effect_on_vs_off`; 30 tests pass.

## L020 — 2026-12-11 — CPU-coupling test: analysis plan and corrections to L019 (before running)

**Corrections to L019 (agreed with the PI):**
- The ≈ 1 % agreement of the dominant cost-model terms across r1–r3 is **not yet an
  established noise floor**. It comes from three runs on one evening, in one memory
  state, with confounded order and temperature. It is an observation, not a gate threshold.
- A **negative** result from the CPU-coupling test does **not** rule out CPU–GPU power
  coupling. It would only show that *this* CPU load pattern (all-core busy loops,
  60 s on / 60 s off, at this ambient and battery state) did not move the GPU
  measurably within ±(the run's own drift). Platform budget policies may react to
  other things: sustained vs bursty load, package temperature, longer time scales,
  or battery state.

**What the analysis separates** (`capdrift.analysis.e0.disturbance_effect`, all
intervals labelled ON/OFF from the disturbance's own `disturbance.jsonl` clock,
5 s after each switch excluded):
1. *GPU execution time*: vLLM's per-step `elapsed_ms` (CUDA events), pure-decode steps
   matched on batch size × KV-token bins, ON/OFF weighted ratio. Also computed
   **within each memory-clock state**, so a slowdown *at the same memory clock* is
   distinguished from a shift *between* states.
   Caveat: `elapsed_ms` brackets the model forward on the GPU stream; with CUDA
   graphs (decode) launch gaps are small, but CPU-side launch delay inside the
   bracket is not strictly excluded. The within-state comparison is the check: if
   CPU contention leaked into `elapsed_ms`, it would show at an unchanged memory clock.
2. *CPU-side (host) delay*: host gap = wall time between consecutive iterations −
   `elapsed_ms`; ON − OFF difference, matched on the same bins.
3. *Power and clocks*: enforced limit, fraction of time below the ceiling, memory-clock
   state shares, SM clock, board power, GPU temperature, ON vs OFF.
4. *CPU utilisation*: new telemetry column `cpu_util_pct` (/proc/stat). **Under WSL
   this is the VM's vCPUs only, not the whole Windows host.**
5. *Requests*: requests ≥ 80 % inside ON or OFF intervals; TTFT/ITL medians, ITL p90.
6. *Per cycle*: each ON interval against its adjacent OFF intervals (normalised step
   time, temperature, slow-state share), so a monotonic drift is not mistaken for an
   ON effect; plus a regression `norm step time ~ 1 + ON + GPU temperature + minutes`.

**Interpretation rules (fixed now):** GPU-time ratio ≈ 1 within each memory state,
with a host gap that rises during ON → CPU-side contention, not GPU slowdown. A shift to
the 9001 MHz state or a lower limit during ON, with the ON coefficient surviving the
temperature/time regression and holding in most cycles → evidence for coupling.

**Safeguards:** the disturbance stops itself if the GPU reaches **87 °C** (NVML check
each second, logged as `thermal_abort`). The laptop's own thermal protections are untouched.

**Targeted follow-up if needed:** `configs/e0/09_cpu_coupling_pinned.yaml`, the same run
with disjoint CPU sets via `taskset` (`cpu_affinity`: vLLM 0-7, AIPerf 8-11,
disturbance 12-23), recorded in the manifest's commands. To be used if run 08 shows a
host-gap or request-level effect, to test whether it is only contention. Caveat: WSL
vCPUs are not pinned to fixed physical P/E cores, so this isolates scheduling, not silicon.

**Scope:** after this diagnostic the project returns to capacity prediction and
scheduler failure analysis. Laptop power management is not a research topic here.
It is characterised only as far as it affects whether runs can be compared.

## L021 — 2026-12-11 — CPU-coupling test, result: the CPU load lowers GPU capacity through the shared power budget, not through contention

**Run:** `runs/20261211T020644Z_e0_cpu_coupling_r1` (config 08, plan in L019/L020).
AC power and Balanced mode, verified by the host poller throughout with no mismatches.
Battery at 100 % (user report); 10 min idle before the run; ambient ~22 °C.
Serving: decode, concurrency 8, input 128 / output 512 tokens; 577 requests sent and
577 completed. Disturbance: CPU busy loops on all 24 vCPUs visible to WSL, ON for
60 s every 120 s from t = 60 s, 5 cycles; stopped at 613 s with the load. GPU
temperature 55–65 °C; the 87 °C guard did not trigger.

ON vs OFF (serving window only, 5 s after each switch excluded):

| | OFF | ON |
| --- | --- | --- |
| CPU utilisation (WSL VM) | 11 % | 100 % |
| enforced GPU limit, median | 109.5 W | 90.0 W (85.0 W in the first ~10 s) |
| board power, median | 109.3 W | 89.8 W |
| SM clock, median | 2017 MHz | 1672 MHz |
| share of time in the 9001 MHz memory state | 0.79 (all of it after the first ON) | 1.00 |
| GPU temperature, median | 63 °C | 62 °C |
| NVML GPU utilisation, mean | 99.96 % | 99.97 % |

**1. The coupling is real, fast and repeatable (5 of 5 cycles).** The limit crossed
the 99.8 W midpoint 0.20–0.38 s after each ON switch (median 0.29 s; CPU
utilisation crossed 50 % 0.09–0.28 s after the switch). It recovered 0.37–0.87 s
after OFF in 4 cycles and after 8.0 s in one. Contention cannot change the GPU's
enforced power limit, so this is the platform's shared CPU/GPU power budget.

**2. The largest effect came through the memory clock, once.** At the first ON the
CPU switched at 60.0 s and the limit reached 85 W at 60.39 s. The memory clock then
went from 11001 to 9001 MHz (P2 to P4) at 61.44 s. It **stayed slow for 544 s**,
through four OFF intervals at 105–112 W, and returned to 11001 MHz at 605.0 s, when
the limit reached 120 W as the load drained. In this run the slow state costs 1.20× in
decode step time, consistent with 1.17–1.19 in L017–L019. This is consistent with the
CPU load triggering the switch but does not prove it: n = 1, and the slow state also
occurs without CPU load (L017–L019). In r1–r3, switches back to the fast state
happened at limits from 104 to 120 W, so no simple limit threshold explains them.
Recorded, not pursued (scope).

**3. GPU execution within the slow state.**
- **Decode:** +1.77 % in CUDA-event time (matched on batch × KV). Per cycle it was
  1.0166–1.0191, with no trend as the GPU warmed. The lower SM clock explains it.
  Regressing log step time on ON, log SM clock, temperature and time, with both
  sides averaged per window, the residual ON term shrinks as the window grows:
  - 0.05 s: 1.47 ± 0.27 %
  - 1 s: 0.92 ± 0.27 %
  - 5 s: 0.21 ± 0.14 %

  Meanwhile the clock elasticity grows: −0.017, −0.049, −0.073 ± 0.006. That is
  the signature of a noisy clock regressor (one 50 ms NVML sample per ~30 ms step),
  not of a separate ON effect. With the load held fixed (5 s windows), the
  elasticity is −0.09 ± 0.01 ON only and −0.06 ± 0.01 OFF only. NVML shows no GPU
  idle bubbles (99.97 vs 99.96 %).
- **Prefill-containing steps** (129–256 prompt tokens + 7 decodes; 244 ON, 204 OFF): +19.8 %,
  45.1 → 54.0 ms, with the SM clock 2010 → 1672 MHz. Elasticity ≈ −1.0: compute-bound.
- **Temperature:** within the slow state the temperature coefficient is
  0.0001 ± 0.0005 per °C and the time trend 0.0001 ± 0.0003 per minute (5 s
  windows). The GPU warmed from 59 to 65 °C there with no measurable effect.
  Adjacent ON and OFF windows differed by ≤ 1 °C.

**4. CPU-side contention is small and sits in the tail.** Host gap (wall time between
consecutive iterations minus CUDA-event time), pure decode: the median was unchanged
(−0.023 vs −0.026 ms). The mean rose by 0.185 ms (0.49 → 0.68), p90 from 0.40 to
2.86 ms and p99 from 18.5 to 26.1 ms.

**5. The request level adds up.** Within the slow state:
- **TTFT** median +8.96 ms (102.1 → 111.0), against a prefill step +8.92 ms: 0.04 ms
  unexplained.
- **ITL** median +0.683 ms (29.53 → 30.22), against a decode step +0.515 ms and a
  host gap +0.185 ms: −0.017 ms unexplained.

So the TTFT increase is GPU-side (prefill slowed by the lower SM clock). The ITL
increase is about 75 % GPU-side and 25 % CPU-side. SLO attainment was 100 %, because
the load was far below capacity by design.

**Corrections to earlier entries.**
- **L017** said the SM clock and decode step time are uncorrelated (step-level
  r = −0.05). Step-level correlations against a single 50 ms sample are attenuated.
  Averaged over 5 s windows, batch-8 decode has a small SM-clock elasticity
  (−0.06 to −0.09). The memory clock still dominates decode: elasticity ≈ 0.9 with
  respect to the memory clock (1.20 for 11001 → 9001). H1b holds qualitatively:
  decode follows the memory clock, prefill the SM clock.
- **`regression_norm_step_time`** (ON +0.037, +0.0158 per °C) pooled both memory
  states, so its temperature term absorbed the switch during warm-up. It is
  superseded by `regression_within_dominant_state`.
- **Analysis bugs, now fixed:** excluded intervals were labelled "exc" (numpy string
  truncation), and telemetry outside the serving window was compared. This run's
  analysis files were regenerated.

**First capacity-prediction failure case (for the next phase).** On this run,
`predictive_value` found reactive+telemetry 51–277 % worse than the best
telemetry-free baseline. This is not noise. At the 10 s horizon it is a constant
over-prediction of the slowdown (+0.040 ON, +0.038 OFF) over the test period (the
last 40 %). Mechanism: the training window holds the single memory-state switch,
which happened during warm-up. Temperature rose with it, the model gave temperature
its largest telemetry weight, and it extrapolated as the GPU kept warming. Lessons:
- A single-run chronological split containing one state switch cannot evaluate a
  forecaster; train and test across runs.
- Raw temperature trends are confounded with warm-up switches; prefer physically
  meaningful features (memory-state indicator, SM clock).
- Persistence error was 2.4× larger during ON (0.017) than during OFF (0.007). A
  schedule-aware predictor would remove that for predictable disturbances (the
  predictable/unpredictable split in protocol §5).

**Decision: the pinned follow-up (config 09) is not run now.** It was meant to
separate contention from coupling. This run already does: the attribution closes
within 0.04 ms for TTFT and 0.02 ms for ITL, and the CPU-side share is small
(+0.19 ms per decode step, ~0.6 %). Pinning the load to 12 vCPUs would also change
the coupling, so it would not be a clean comparison. The config stays available in
case host-side delay matters at the higher loads of the scheduler experiments.

**Not shown** (cf. L020): one run, one CPU pattern (all-core busy loops,
60/60 s), one ambient, battery at 100 %. A negative or weaker result with other
patterns would not contradict this, and this result does not establish how often
CPU load triggers the memory switch.

**Protocol change:** CPU load is now a recorded GPU-capacity covariate (§4.2). The
calibration noise-floor wording is corrected per L020.

**Next:** back to the main line. The capacity-prediction failure analysis starts from
the case above, then the oracle experiment (§6) with a strong reactive baseline.

## L022 — 2026-12-11 — Start of E0 proper: the saturation sweep is redesigned before running

The remaining E0 runs (protocol §4.2: sweep, then 70/85/95 % of the knee, then the
disturbances) are needed both for the E0 gate and to validate the E1 simulator.
Before the first one, two problems were found in the configs. Neither has been run yet.

1. **The sweep's rates would mostly measure overload.** The calibration runs saturated
   at 0.98 req/s (mixed phase: prompts 1500 ± 1000, outputs 200; TTFT 11.9 s) and at
   2.42 req/s (prompts 512, outputs 256; TTFT 19.4 s). For the E0c workload (prompts
   1024 ± 512, outputs 256 ± 128), about 19 requests fit in the KV cache at once
   (24,576 / 1280 tokens), so the knee should be near 1.2–1.6 req/s. The planned rates
   of 1–12 req/s would have put 6 of 8 phases in deep overload, with long drains. New
   rates: 0.5, 0.75, 1.0, 1.15, 1.3, 1.45, 1.6, 1.8 and 2.0 req/s, with 120 s phases.
   This is an estimate written down before the measurement; the sweep decides.
2. **The KV cache size varied between runs.** With `--gpu-memory-utilization 0.80`,
   vLLM sized the KV cache from the memory it measured after warm-up: 22,016 tokens in
   calibration r1 and 26,624 in the CPU-coupling run. Near saturation this changes how
   many requests run at once, so it would confound comparisons. All E0 configs from 02
   on now use `--kv-cache-memory 3221225472` (3 GiB = 24,576 tokens at 128 KiB per
   token). The cost model is unaffected: it depends on batch composition, not on cache
   size.

## L023 — 2026-12-11 — Capacity-prediction failure analysis on the existing runs

**Tool:** `capdrift-predict` (`capdrift/analysis/predict.py`). Results:
`experiments/analysis/capacity_prediction_L023/`.

**Data:** calibration r1–r3 and CPU-coupling r1, about 28 min of serving. Capacity is
binned at 1 s against r1's reference cost model. Only bins with ≥ 10 steps count:
continuous serving, not the bursty long-prompt phase.

**Method:**
- Every predictor is causal and forecasts the **mean capacity over the next h s**
  (1, 5, 10 and 30 s), the horizon over which an admitted request runs.
- Learned predictors are trained leave-one-run-out.
- All predictors are scored on the same bins.
- Errors are split by regime: a memory-state switch in the last second, a switch within
  the horizon, a scheduled disturbance edge, a workload phase change, or steady.

**1. Memory-state switches cause most of the error.** At h = 10 s, persistence has an
MAE of 2.9 %:
- 66 % of the error comes from switches within the horizon (22 % of the time);
- 18 % from switches in the last second (9 % of the time);
- 13 % from steady periods (61 % of the time; MAE 0.6 %).

At h = 30 s, future switches account for 77 % of the error.

**2. Upper bound for forecasting switches.** A non-causal *state oracle* knows the
future memory state but not the future level. It cuts the error by 24, 56, 61 and 73 %
at 1, 5, 10 and 30 s. At 5–30 s it flags every slowdown of ≥ 10 % ahead, with precision
0.79–0.89.

**3. Causal predictors gain little.** Skill relative to persistence (MAE, pooled):

| predictor | 1 s | 5 s | 10 s | 30 s |
| --- | --- | --- | --- | --- |
| EMA (smoothing chosen on training runs) | 0 % | +2 % | +3 % | +5 % |
| state nowcast (NVML state + remembered level per state) | −25 % | −7 % | −3 % | 0 % |
| state share (recent slow-state share × per-state levels) | −31 % | −1 % | +6 % | 0 % |
| raw telemetry (the L021 model, trained across runs) | −57 % | −28 % | −18 % | +5 % |
| structured telemetry (limit, SM clock, state, prefill) | −129 % | −70 % | −37 % | −9 % |

The raw telemetry model is a better *detector* of coming slowdowns of ≥ 10 % (recall
0.58 at 10 s and 0.86 at 30 s, precision 0.60–0.63, versus recall ≤ 0.21 for EMA).
It pays for this with 2–4× the error in steady periods.

**4. Why the state nowcast does not help.**
- With a step every ~30 ms, a 1 s median of step times flips to the new state within
  the same bin, as fast as an NVML reading confirmed over 0.5 s.
- States often flip back within seconds. During serving, uninterrupted stretches had a
  median of 1.5–5.5 s for the fast state and 2–19 s for the slow state in r1–r3; 36–71 %
  lasted ≤ 3 s. In the coupling run, one slow stretch lasted 543 s.

Betting on the current state therefore overshoots when it reverts.

**5. The power limit gives no lead (F3 for this signal).** Of 43 switches to the slow
state in r1–r3, 7 had a limit drop of ≥ 5 W in the 2 s before. Limit drops were followed
by a switch within 2 s in 4–10 % of cases, about the base rate of switches (4–10 % per
2 s).

**6. Candidate lead: prefill bursts (association only).**
- 73 % of switches to the slow state during serving (32 of 44) had ≥ 500 prefill tokens
  in the preceding second, against 24 % of random serving moments in the fast state. At
  ≥ 57 °C, where 39 of the switches happened: 82 % against 37 %.
- Consistent per run: 14/18, 6/7 and 12/18. The coupling-run switch (at the CPU edge)
  had none.
- Switches back to the fast state are also enriched, but less: 48 % against 27 %.
- The power headroom (limit − power) carries no information: the GPU is at its limit in
  ~90 % of serving seconds.
- Confound: in the calibration runs, the prefill-heavy phases come late and together.

If causal, the scheduler's own prefill admission triggers the ~19 % decode slowdown.
That is a lever for the scheduler (H1b) and a partly predictable capacity change. Next
test: the saturation sweep and E0c data, where prefills arrive at random. A controlled
prefill-burst test only if the association holds there.

**7. Predictable disturbance.** On the coupling run, knowing the CPU schedule lowers the
error from 0.73 % to 0.65 % at 10 s and from 1.31 % to 0.96 % at 30 s. Absolute errors
are small.

**8. The L021 failure recurs across runs.** Trained on the calibration runs, the raw
telemetry model scores 1.5–3.5 % on the coupling run, against 0.3–1.3 % for persistence.
The learned mapping does not transfer between workloads.

**Implications for E1:**
- The forecasting opportunity is concentrated in memory-state switches. A perfect switch
  forecast would remove most of the prediction error; current telemetry does not provide
  one; recent prefill is the one candidate signal.
- Whether this costs SLOs is the E1 question: the oracle-versus-reactive gap in the
  simulator, at 70–100 % of saturation.

**Caveats:** 4 runs and 28 min, mostly calibration sweeps with phase changes. The same
tool will be rerun on the sweep and E0c data. A tool limitation was found and fixed
during the analysis: the end-of-bin state now needs 0.5 s of identical NVML readings,
because single-sample flickers had flipped it (as in L018).

## L024 — 2026-12-11 — E1 simulator built and validated on the calibration and CPU-coupling runs

**Tool:** `capdrift-sim validate` (`capdrift/sim/engine.py`, `capdrift/sim/replay.py`,
tests in `tests/test_sim.py`). Results: `experiments/analysis/sim_validation_L024/`.

**Purpose (protocol §6):** the oracle experiment runs in a simulator that replays a real
run's arrivals and measured capacity. Before any use, the simulator must reproduce stock
vLLM (FCFS) on the same runs: attainment within the run-to-run spread.

**What is modelled, and the measurement behind each choice:**

1. **vLLM V1 scheduler, FCFS.**
   - Token budget 2048 per step: the largest step in every run is exactly 2048 tokens.
   - Running requests are served first, then waiting ones.
   - A missing KV block preempts the last running request; no request is admitted in a
     step that preempted.
   - Check: for two 4130-token prompts the simulator reproduces vLLM's logged chunks
     exactly: 2048, 2048, 34 + 2014, 2047 + 1 decode, 69 + 1 decode.
2. **KV cache with prefix caching.**
   - 64-token blocks; the run's own block count from vllm.log: 344 in r1, 416 in r2, r3
     and the coupling run.
   - Freed blocks are reused oldest-freed first, and a request's blocks are freed tail
     first.
   - This matters because AIPerf draws prompts from 100 sessions, so prompts repeat
     within and across phases. For example, the first 32 prompts of the c32 phase are
     the first 32 of the c8 phase.
   - Check: prefill tokens computed per phase are within 0.3–9 % of vLLM's.
   - Check: preemptions over each run are 89, 74 and 79 simulated against 78, 70 and 67
     in vLLM's own log.
   - The opposite order (most recently freed reused first) computes 10–37 % too much
     prefill in mixed_c24.
3. **Async scheduling, one-step lookahead.** The batch for step k+1 is formed when step k
   starts.
   - Evidence at concurrency 1: after a max_tokens stop, TTFT minus the ack delay minus
     the prefill step leaves 2.2–3.2 ms.
   - After an EOS stop it leaves 18–26 ms: the scheduler had already queued one more
     step for the finished request.
4. **Two capacity traces from the run's step log.**
   - s_dec(t) scales the memory-bound part: intercept and decode terms.
   - s_pf(t) scales the compute-bound part: the prefill terms.
   - A scalar s(t) cannot represent both: under CPU load prefill slowed by 19.8 % and
     decode by 1.8 % (L021).
5. **Context term per chunk.** It is charged as chunk × context, scaled so that a
   2048-token chunk costs what the reference model's linear term gives (see failure 3).
6. **One-off stalls are replayed.**
   - There are 2–4 per calibration run, adding 136–271 ms each, on the first prefill
     step of a new batch shape at a phase start.
   - Each is added once, to the first simulated prefill step near its time.
7. **Client (AIPerf).**
   - Engine arrival is the request's HTTP ack.
   - A token reaches the client 2.5 ms after its step ends.
   - Closed loop: the next credit is issued about 1 ms after a request ends, and the
     request is sent 0.5–2 ms later.
   - TTFT and TPOT are computed as AIPerf computes them.

**Results, full model:**
- **Attainment** (MLPerf server and interactive SLOs) is within the run-to-run spread in
  all 12 phase × SLO comparisons. The largest error is 0.167, in prefill_c2 (server SLO).
  There the TTFT p90 sits at the 2 s SLO, and measured attainment itself ranges
  0.64–0.98 across runs.
- **Completed requests** are within the spread in all 6 phases.
- **TTFT/TPOT p50 and p90:** 20 of 24 are within the spread. The four outside:
  - decode_c32 TTFT p50 and p90 (r1 p90: 713 ms simulated against 487 measured);
  - decode_c8 TTFT p90 (error 64 ms against a 59 ms spread);
  - prefill_c2 TPOT p50 in r1 (60 against 64 ms).

  The first three come from the synchronized burst at a closed-loop phase start, where
  all users send at once and the first requests set the p90. In r1's smaller cache, the
  simulator also kept fewer of the repeated prompts (24 of 32 against 29 of 32).
- **CPU-coupling run** (one run, so no spread):

  | | simulated | measured |
  |---|---|---|
  | TTFT, ON − OFF | +11.8 ms | +10.7 ms |
  | TPOT, ON − OFF | +1.61 ms | +1.58 ms |
  | requests completed | 579 | 577 |
  | interactive attainment | 0.523 | 0.560 |

**Ablations (what each mechanism is worth):**

| variant | attainment within spread | max attainment error | TTFT/TPOT within | requests within | coupling run ON − OFF TTFT / TPOT |
| --- | --- | --- | --- | --- | --- |
| full | 12/12 | 0.167 | 20/24 | 6/6 | +11.8 / +1.61 ms |
| one scalar s(t) | 10/12 | 0.667 | 14/24 | 6/6 | +6.7 / +1.47 ms |
| constant capacity | 10/12 | 0.357 | 11/24 | 2/6 | +0.1 / −0.01 ms |
| synchronous scheduling | 12/12 | 0.262 | 18/24 | 6/6 | +10.8 / +1.60 ms |
| no stall replay | 12/12 | 0.167 | 19/24 | 6/6 | +11.8 / +1.61 ms |

Notes on the ablations:
- Constant capacity loses the throughput (2/6) and all of the ON/OFF effect. Its TPOT is
  25.1 ms against 29.4 measured.
- Synchronous scheduling makes TTFT 30–40 ms too low in decode phases and 250–490 ms too
  low in prefill_c2.

**Failures and corrections during the build (kept on record):**

1. **No prefix caching at first.**
   - A long prompt preempted on a full cache was re-admitted with a 2036-token chunk and
     preempted again, 63 times in a row (r3, mixed_c24).
   - Result: simulated TPOT p90 196 ms against 64 measured.
   - vLLM instead finds the preempted request's blocks in its prefix cache. It re-admits
     the request only when the whole remainder fits.
2. **s_pf estimated from single-request prefill steps only.**
   - In decode_c96, nearly every prefill step batches 4–5 requests. One slow first step
     (300 ms for 546 tokens) therefore set s_pf ≈ 2.3 for several seconds.
   - Simulated 2047-token steps took 1057 ms against 433–553 measured.
   - Fixed: multi-request steps are used, with the context charged to a mean-size chunk.
     Stalls are flagged against both the reference model and the local median.
3. **The reference model's linear context term overcharges small chunks.**
   - It charges a small last chunk as if it were large: a 69-token chunk after 4061
     tokens of context took 47.8 ms but was simulated at 84.5 ms.
   - Charged per chunk, chunks with context have the same ratio to the model as fresh
     chunks: 0.94–1.01 against 0.84–1.05, where before it was 0.48.
4. **Step records lag the GPU by about two decode steps.**
   - At concurrency 1, the prefill step's record reaches the frontend 55–60 ms after the
     client already has the first token, and records often arrive in pairs.
   - So `t_wall` cannot time single steps. The host-gap percentiles in L021 include this
     delivery jitter; their mean, used in the ITL attribution, is unaffected.
   - Step–telemetry alignment at 50 ms is off by about two steps. This adds to the
     attenuation of the 0.05 s window in L021.
   - The simulator moves records back by 60 ms before binning.
5. **Unexplained: elapsed time exceeds wall time.**
   - Over long busy stretches, the sum of elapsed_ms exceeds the wall-clock span by
     0.1–0.9 ms per step in decode phases, and by up to 11 ms per step in prefill_c2.
   - The cause is unknown; possibly where the CUDA events sit under async scheduling.
   - Not modelled: TTFT and TPOT agree within the spread without it.

**Limits to keep in view in E1:**
- **Capacity is replayed as exogenous.** If the link from prefill bursts to the slow
  memory state (L023 §6) is causal, a policy that moves prefills also moves capacity,
  and a replay cannot show that. The association is tested on the sweep data before E1
  results are interpreted.
- **s_pf comes from real prefill steps.** Where a counterfactual policy prefills when the
  real run did not, s_pf is the median of nearby bins (±2 s).
- **Validated on closed loops only.** The sweep's open-loop phases have Poisson arrivals
  and attainment between 0 and 1, so they are the decisive validation set. The same
  command runs on them.

**Next:**
1. Sweep analysis: the knee, and attainment per rate.
2. Simulator validation on the sweep's open-loop phases.
3. E1 policies: FCFS (vLLM), an EMA-corrected predictive admission (PackServe-style), and
   the information-oracle version of each.
4. Later: TIE and priority scheduling.

## L025 — 2026-12-11 — E1 pilot in the simulator: how much is knowing capacity in advance worth?

**Tool:** `capdrift-e1` (`capdrift/sim/policy.py`, `capdrift/sim/e1.py`; engine hooks in
`capdrift/sim/engine.py`; tests in `tests/test_policy.py`). Results:
`experiments/analysis/e1_pilot_L025/` (report.md, summary.csv, simulations.csv) and its
`slo_sensitivity/` subfolder. Commands (deterministic; about 5 and 1 minutes on 4 cores):

```
capdrift-e1 --reference runs/20261211T011829Z_e0_calibration_r1 \
  --runs runs/20261211T011829Z_e0_calibration_r1 runs/20261211T013031Z_e0_calibration_r2 \
         runs/20261211T014055Z_e0_calibration_r3 runs/20261211T020644Z_e0_cpu_coupling_r1 \
  --out experiments/analysis/e1_pilot_L025
capdrift-e1 --reference runs/20261211T011829Z_e0_calibration_r1 \
  --runs runs/20261211T013031Z_e0_calibration_r2 --telegraph 20 --no-flat --loads 0.5 0.85 \
  --slo tpot30:500:30 --slo tpot35:500:35 --slo tpot40:500:40 --slo tpot50:500:50 \
  --slo tpot70:500:70 --slo tpot100:500:100 --slos tpot30 tpot35 tpot40 tpot50 tpot70 tpot100 \
  --out experiments/analysis/e1_pilot_L025/slo_sensitivity
```

**Purpose.** This is a pilot, not the E1 gate. The gate (protocol §7) replays E0c runs, with
their own arrivals and capacity, and those runs do not exist yet. The pilot answers an
earlier question: with an SLO-aware scheduler, how much attainment does knowledge of
future capacity add, for capacity changes of the size the E0 runs showed?

**The policy (one policy, five kinds of capacity information).** It is consulted when
vLLM would schedule the request at the head of the queue (FCFS order kept):
1. **TTFT.** Predict when the request's first token would reach the client if admitted
   now: the rest of the current step, the queued prefill of running requests, then its
   own chunks, each step timed with the cost model and the capacity information. If that
   misses the TTFT target, reject it now: it fails either way, and serving it delays
   everyone behind it.
2. **TPOT.** Predict when each running request's last token would come with and without
   the new request. Hold the request back if admitting it would make a running request
   miss a TPOT deadline that it would otherwise meet, or if its own decode steps would be
   too slow. A held request is checked again at every step until it is admitted or can
   no longer make its TTFT target. On an idle engine it is rejected instead.
3. **KV reservation (option).** Admit only what the cache can hold at full length.

Targets are SLO × (1 − margin). Output lengths are taken as max_tokens, which is all the
scheduler knows. Capacity information:

| variant | what it knows | role |
|---|---|---|
| fcfs | nothing; vLLM's own scheduler, no admission control | the measured system |
| model | the calibrated cost model at reference capacity (s = 1) | static model |
| reactive | the cost model corrected by time-based EMAs of observed step times, one factor for the memory-bound part (s_dec) and one for the compute-bound part (s_pf); outliers ignored unless three in a row | the PackServe-style baseline to beat |
| nowcast | the true factors at each decision, held constant over the horizon | a reactive estimator without lag; not realisable |
| oracle | the true future factors s_dec(t), s_pf(t) | the information oracle (protocol §6) |

So reactive → nowcast is what better reactive estimation could gain, and nowcast →
oracle is what only a forecast can gain.

**Setup.**
- Engine as in E0c: 384 KV blocks (3 GiB), 2048-token budget, 128 sequences, async
  scheduling.
- Workload as in E0c: Poisson arrivals; prompts N(1024, 512) + 35 template tokens,
  max_tokens N(256, 128), from 100 dataset entries (so prompts repeat, as in AIPerf);
  outputs run to max_tokens.
- Capacity traces (1 s bins), treated as external:
  - flat: s = 1, a control;
  - telegraph_T: s_dec switching between 1.0 and 1.2 at random, mean dwell 5, 20 or
    60 s (the size of the memory-clock switches, L023);
  - the s_dec traces measured in calibration r1–r3 and the CPU-coupling run. s_pf is set
    to 1, because the measured s_pf below 1 in decode phases is the cost model's misfit
    for small chunks, not capacity. In the coupling run s_pf is 1.198 while the CPU load
    is on (L021).
- Loads: 0.3–1.05 × the trace's saturation throughput: the FCFS completion rate under
  overload, 1.52–1.79 req/s. That is a little above the 1.2–1.6 req/s knee expected in
  L022, as expected for maximum throughput rather than the knee.
- Tuning: margin (−0.1, 0, 0.1, 0.2), KV reservation (off/on) and, for reactive, the EMA
  time constant (0.25, 1, 4 s) are chosen per scenario and variant on arrival seed 0;
  results are on seeds 1–3. Every variant gets its own best setting, which favours the
  baselines.
- Attainment = requests meeting both SLOs / requests sent (rejections are failures),
  over requests sent between 20 s and the end minus 20 s.

**Results** (`report.md`; attainment = requests meeting both SLOs / requests sent):

1. **Control.** On the flat trace, model, reactive, nowcast and oracle tie exactly, in
   every scenario. (A test checks this as well.)
2. **Server SLO (TTFT ≤ 2 s, TPOT ≤ 100 ms): capacity information is worth nothing.**
   - Oracle minus the best baseline lies between −0.005 and +0.001 in all 48 scenarios.
     The static model does as well as the oracle.
   - Admission control itself matters a great deal near saturation:

     | load | vLLM FCFS | SLO-aware policy (any information) |
     |---|---|---|
     | 0.85 | 0.90–0.93 | 0.98 |
     | 0.95 | 0.60–0.79 | 0.95–0.97 |
     | 1.05 | 0.24–0.44 | 0.91–0.93 |

   - Why: with the E0c engine (3 GiB KV, about 19 requests at once) a decode step takes
     about 30 ms, far below 100 ms. What binds is queueing for KV, and the queue is
     observable, so knowing capacity adds nothing.
3. **Interactive SLO (TTFT ≤ 500 ms, TPOT ≤ 30 ms): capacity information matters.**
   - The EMA correction is worth 0.03–0.17 over the static model on the calibration
     traces.
   - The oracle gains over the best baseline (always the reactive policy) at 70–105 %
     of saturation:

     | trace | reactive | oracle | gain (mean over loads) | largest gain | worst seed | of which forecast (oracle − nowcast) |
     |---|---|---|---|---|---|---|
     | telegraph 5 s | 0.422 | 0.508 | +0.085 | +0.091 | +0.059 | +0.068 |
     | telegraph 20 s | 0.438 | 0.475 | +0.037 | +0.050 | +0.020 | +0.030 |
     | telegraph 60 s | 0.362 | 0.379 | +0.017 | +0.023 | −0.003 | +0.010 |
     | calibration r1 | 0.484 | 0.520 | +0.036 | +0.042 | +0.019 | +0.039 |
     | calibration r2 | 0.401 | 0.452 | +0.051 | +0.069 | +0.008 | +0.031 |
     | calibration r3 | 0.407 | 0.449 | +0.042 | +0.070 | +0.008 | +0.028 |
     | CPU coupling | 0.313 | 0.326 | +0.014 | +0.029 | −0.016 | +0.005 |

   - On the three calibration traces, the gain is positive on every seed. It is 5–18 %
     relative. The seed-to-seed standard deviation of the best baseline is about 0.02
     on these traces.
   - Most of the gain needs a forecast: a lag-free nowcast closes little of it.
   - At 30–50 % load, where an interactive service would run (attainment 0.65–0.76), the
     gain is +0.012–0.034 on the calibration traces.
   - The CPU-coupling trace gains little. Its s_dec stays in the slow state for most of
     the run, and the CPU load moves only prefill, by 20 %.
4. **Mechanism.** The oracle and the reactive policy reject about the same share of
   requests (within 0.02); they differ in which requests they admit. At 85 % load,
   admitted requests have a TPOT p90 of 30.0–30.4 ms under the reactive policy against
   29.85–29.94 ms under the oracle: the reactive policy admits requests whose lifetime
   runs into a slow period. A
   single-request decode step takes 23.5 ms at s_dec = 1.0 and 28.2 ms at 1.2. So a
   20 % memory-state switch decides whether the 30 ms target can be met at all.
5. **Sensitivity to the TPOT SLO** (`slo_sensitivity/`; TTFT 500 ms; telegraph 20 s and
   calibration r2; loads 0.5 and 0.85):

   | TPOT SLO | 30 ms | 35 ms | 40 ms | 50 ms | 70 ms | 100 ms |
   |---|---|---|---|---|---|---|
   | oracle gain, range over the 4 scenarios | +0.018 to +0.069 | +0.001 to +0.016 | 0.000 to +0.008 | 0.000 to +0.001 | −0.003 to +0.001 | −0.003 to +0.001 |

   The value of knowing capacity is confined to TPOT targets close to the slow-state
   decode floor of 28.2 ms. It is large at 30 ms (6 % above the floor), small at 35 ms
   (24 % above) and gone from 40 ms.

**Interpretation.**
- In this simulator, with this policy, capacity foresight has value only where the
  binding SLO constraint is decode speed and the target sits just above what the slow
  memory state allows. MLPerf's interactive SLO is such a case on this GPU: the
  opportunity there is +0.02–0.07 attainment. Most of it needs a forecast of
  memory-state switches seconds ahead, which L023 found hard to beat persistence on.
- For MLPerf's server SLO with the E0c engine, the expectation for the E1 gate is no
  gap. That would be the finding the protocol allows for ("If the oracle gap is small,
  no predictor can help, and that is the finding"), but only for that SLO and engine
  configuration.
- The reactive EMA correction captures the rest. An operator who runs a reactive
  SLO-aware scheduler loses nothing measurable to capacity drift under the server SLO
  here.

**Limits.**
- Pilot only:
  - arrivals are synthetic Poisson;
  - the traces were measured under other workloads and are replayed as external
    capacity;
  - the spread is across arrival seeds, not across real repeats.
- One policy family: admission in FCFS order, with rejection. Other uses of capacity
  information were not tried: chunk size, ordering by deadline, preemption.
- Output lengths are known exactly (max_tokens = output). Length uncertainty (EOS stops,
  as TIE models) adds noise to the TPOT predictions, which may shrink the information
  advantage.
- The interactive result rests on the gap between the 30 ms target and the slow-state
  decode floor, which depends on the cost model's intercept (23.15 ms). An intercept
  1 ms off would move the edge.
- The r1 trace contains one bin at 2.7× decode cost (a phase-start spike), which the
  oracle sees coming.

**Failures and corrections (kept on record):**
1. In the first smoke test, every variant used a margin of 0.1. The informed variants
   then rejected requests that would have met the SLO: alone at s_dec = 1.2, a request
   decodes in 28.2 ms, under 30 but over the 27 ms target. The static model, which
   underestimates the step time, scored higher.
   Fixed: the margin is tuned per variant, including −0.1.
2. Two errors in the reactive estimator's test, not in the estimator:
   - a prefill step was fed while s_dec had jumped, so the time was rightly charged to
     the memory-bound part;
   - a stall followed by two slow samples made three outliers in a row.
   While fixing them, outlier runs were made direction-aware, as the docstring said.
3. The first full pilot run started before that change and was discarded. All results
   are from the committed code.

**Next:**
1. Sweep (when pushed):
   - validate the simulator on its open-loop phases;
   - find the knee;
   - set the E0c rates.
2. E1 gate on E0c:
   - replay each run's own arrivals and capacity trace;
   - report the server and interactive SLOs separately, with the spread across E0c
     repeats.
3. Test the prefill-burst → slow-memory-state association (L023 §6) on the sweep. If it
   is causal, the scheduler partly controls capacity, which a replay cannot show.
4. Achievement: put a causal predictor (L023's best) into the policy as a fifth kind of
   information. Measure how much of the interactive gain it closes.
5. Later: TIE and vLLM priority as baselines.

## L026 — 2026-12-11 — Separate prefill and decode capacity factors against single-factor correction (item 4)

**Tool:** `capdrift-estimators` (`capdrift/analysis/estimators.py`). Rival estimators in
`capdrift/sim/policy.py`:
- `ScalarReactiveCapacity`: one EMA factor for the whole step;
- `PackServeCapacity`: one decode factor per CUDA-graph batch-size segment, updated on
  pure-decode steps only, with prefill at the model's cost, after PackServe (arXiv 2609.33224).

The same estimators are E1 variants in `capdrift/sim/e1.py` (`reactive_scalar`, `packserve`),
which also adds synthetic traces where s_dec and s_pf switch independently (`--independent`).

Results:
- `experiments/analysis/estimators_real_L026/` (real step logs, 5 runs, regenerated after the
  sweep);
- `experiments/analysis/e1_estimators_L026/` (simulator).

Commands:

```
capdrift-estimators --reference runs/20261211T011829Z_e0_calibration_r1 \
  --runs runs/20261211T011829Z_e0_calibration_r1 runs/20261211T013031Z_e0_calibration_r2 \
         runs/20261211T014055Z_e0_calibration_r3 runs/20261211T020644Z_e0_cpu_coupling_r1 \
         runs/20261211T203338Z_e0_saturation_sweep_r1 \
  --out experiments/analysis/estimators_real_L026
capdrift-e1 --reference runs/20261211T011829Z_e0_calibration_r1 \
  --runs runs/20261211T011829Z_e0_calibration_r1 runs/20261211T013031Z_e0_calibration_r2 \
         runs/20261211T014055Z_e0_calibration_r3 runs/20261211T020644Z_e0_cpu_coupling_r1 \
  --telegraph 20 --independent 20 60 --loads 0.5 0.7 0.85 0.95 \
  --variants fcfs model reactive reactive_scalar packserve nowcast oracle \
  --out experiments/analysis/e1_estimators_L026
```

**Purpose.** Item 4 of the review: do our separate prefill and decode capacity models (H1b)
help compared with existing approaches? The strongest existing approach is PackServe's
per-batch-size EMA correction of decode time.

**Method.**
1. Each run's step log is replayed in order through every estimator. An estimator sees a
   step only two steps after it ends, as under vLLM's async scheduling.
2. Two predictions are scored:
   - the next step's time, by step class, memory state and CPU-load window;
   - the total time of the next 8, 64 or 256 steps with their real batch compositions, which
     is what an admission decision needs.
3. Error is predicted/actual − 1. MdAPE is the median absolute error.
4. Two references:
   - `binned` uses the run's own per-second factors (not causal): the noise floor;
   - `packserve_cal` is PackServe with its prefill cost scaled by the run's own median prefill
     factor. That calibration is in-sample, so it is generous to the rival.

**Results.**
1. **Implied factors by memory state** (median over steps):

   | run | s_dec fast / slow | s_pf fast / slow |
   |---|---|---|
   | calibration r1 | 1.000 / 1.189 | 1.050 / 0.999 |
   | calibration r2 | 1.007 / 1.177 | 1.059 / 1.078 |
   | calibration r3 | 1.012 / 1.195 | 1.046 / 1.093 |
   | CPU coupling | 1.011 / 1.216 | 0.728 / 0.683 |
   | saturation sweep | 1.008 / 1.190 | 1.026 / 0.997 |

   - The slow memory state slows decode by ×1.17–1.20 in every run.
   - It moves prefill by ×0.94–1.05, with no consistent sign.
   - The CPU load moves prefill: s_pf is 0.531 with the load off and 0.760 with it on
     (162-token steps).
2. **MdAPE averaged over all groups** (%):

   | estimator | cal r1 | cal r2 | cal r3 | coupling | sweep |
   |---|---|---|---|---|---|
   | model (static) | 5.68 | 9.10 | 8.97 | 13.53 | 6.83 |
   | reactive, two-factor, τ = 1 s | 1.80 | 1.77 | 2.05 | **1.23** | 2.17 |
   | reactive_scalar, τ = 1 s | 2.91 | 2.74 | 2.99 | 7.01 | 4.39 |
   | packserve, w = 0.1 | 2.35 | 3.66 | 3.63 | 4.78 | 2.06 |
   | packserve_cal, w = 0.1 | 2.01 | 1.85 | 2.08 | 1.86 | **2.00** |
   | binned (floor) | 0.70 | 0.59 | 0.65 | 0.68 | 0.63 |

3. **Where the estimators differ.**
   - Decode steps: PackServe is best everywhere. On the sweep it scores 0.8 % against 2.3 % for
     the two-factor EMA, whose decode factor is also moved by the prefill steps it shares.
   - Prefill steps: the scalar correction fails (9.3 % on the sweep, 13.2 % in the slow state,
     31 % in the coupling run): it charges the decode slowdown to prefill.
   - Next-step prefill: the two-factor model beats `packserve_cal` by 0.9–1.9 points on the
     calibration runs. It is 0.4 points worse on the sweep, and 3.5 points better in the
     coupling run (4.1 % against 7.6 %), the only run where prefill capacity drifts on its own.
   - Prefill-heavy 64-step horizons, which are what admission needs: the two-factor model beats
     `packserve_cal` by 1.0 point or more in none of the 5 runs. It is worse by 0.1–0.7 on the
     calibration runs and better by 0.6 on the sweep.
4. **Scheduling value in the simulator** (attainment, mean of 3 seeds, seed SD about 0.02):
   - **Server SLO:** no variant differs from another by more than 0.005.
   - **Interactive SLO, two-factor minus scalar:** mean +0.002 on the measured traces; +0.013
     on the independent-switching traces.
   - **Interactive SLO, two-factor minus PackServe:** +0.016 on the measured traces; +0.024 on
     the independent ones. This favours the two-factor model, because the simulator's true
     decode cost has one factor per second and no batch-size-dependent misfit, which is what
     PackServe's segments learn.
   - **On the real sweep replay (L028):** two-factor minus PackServe is −0.01 to −0.02 at the
     interactive SLO.

**Interpretation.**
- Two factors beat one scalar factor. A scalar correction is the wrong baseline, however: an
  existing per-batch-size decode correction with a once-calibrated prefill scale does as well
  or better.
- Tracking prefill capacity over time pays only when prefill capacity drifts on its own: here,
  under CPU load.
- The two-factor model is therefore not a contribution (DECISION_CRITERIA.md criterion B fails).
  It stays as a component.
- The measurement behind H1b, that the two phases respond differently to the memory state, is
  real and is kept as characterisation.

**Limits.**
- `packserve_cal` is calibrated in-sample.
- The prefill and decode split relies on the r1 cost model: its intercept (23.1 ms) and its
  small-chunk misfit (s_pf < 1 in decode-heavy runs) move both factors.
- The lag of two steps approximates async scheduling.
- Scheduling value comes from the simulator and one real replay.

**Failures and corrections:** `PREFILL_MIN` was 256 tokens in the first version. The coupling
run's prefills are 162 tokens, so that run had no prefill group. It was lowered to 128 and
everything was re-run; the 256-token results were not kept.

**Next:** close track B, unless new runs show prefill drifting on its own (DECISION_CRITERIA.md
§3).

## L027 — 2026-12-11 — Does prefill scheduling trigger the slow memory state? A natural experiment on the sweep, and a randomised test (item 2)

**Tools.**
- `capdrift-bursts` (`capdrift/bursts.py`): randomised injector of prefill-only requests. It is
  launched by the runner from a config's `bursts:` section.
- `capdrift-causal` (`capdrift/analysis/causal.py`): the burst analysis with the
  pre-registered criteria of DECISION_CRITERIA.md §4. It also has an `--arrivals` mode, the
  natural experiment on open-loop runs.
- Tests: `tests/test_bursts.py` and `tests/test_causal.py`:
  - a planted effect is found and a null is not;
  - Fisher's test and the logistic fit are checked against known values.
- The fake engine gained `/v1/completions`, so the runner can be tested end to end.

**Configs and results.**
- Configs: `configs/e0/10_prefill_bursts.yaml` and `11_prefill_bursts_chunk512.yaml`.
- Result: `experiments/analysis/causal_sweep_L027/` (`report.md`, `arrivals.csv`, `contrast.csv`),
  from:

```
capdrift-causal runs/20261211T203338Z_e0_saturation_sweep_r1 --arrivals \
  --out experiments/analysis/causal_sweep_L027
```

**Purpose.**
- L023 found that prefill bursts and the slow memory state (9001 MHz, decode about 18 %
  slower) occur together. That association is confounded by load, temperature and time.
- Item 2 asks whether the scheduler's own decisions cause the switch. If they do, capacity is
  partly endogenous, which a replay of measured capacity cannot capture.

**Natural experiment (data available now).**
- **Design.**
  - The sweep's arrivals are Poisson, so their times do not depend on the GPU's state.
  - Each arrival with no other arrival in the previous 2 s is compared with random moments
    meeting the same condition.
  - Outcome: the GPU leaves the state it held for the 1 s before t0 (stable for at least 1 s)
    within W seconds.
- **Results** (fast at t0; 46 arrivals against 1068 random moments):

  | window | arrival | random moment | risk ratio | Fisher p |
  |---|---|---|---|---|
  | 1 s | 15/46 = 0.33 | 65/1068 = 0.06 | 5.4 | 1.6e-7 |
  | 2 s | 0.43 | 0.14 | 3.0 | 3.7e-6 |
  | 5 s | 0.65 | 0.31 | 2.1 | 6.3e-6 |

  - The same holds for loads ≤ 1.3 req/s: 0.25 against 0.03 at 1 s, p = 9.6e-7.
  - **Slow at t0:** an arrival does not bring the fast state back: 0.10 against 0.15 at 1 s,
    and 0.43 against 0.54 at 5 s (p = 0.19).
- **Dose.**
  - Among all arrivals, prompt length has no effect: 536–1649 tokens across quartiles; odds
    ratio per 1000 tokens 0.9–1.5, not significant, with rate fixed effects and temperature.
  - One test out of six reaches p = 0.04: OR 4.2 at ≤ 1.3 req/s, 5 s window. That does not
    survive the multiplicity.
  - The placebo (the same outcome in the W seconds before the arrival) is null throughout.

**Interpretation.**
- An arrival into a quiet GPU in the fast state raises the hazard of switching to the slow
  state three- to five-fold within 1–2 s. How big its prompt is does not matter.
- This is evidence of a cause that comes with arrivals, but the treatment is a bundle:
  - HTTP and tokenization work on the CPU;
  - the scheduler step;
  - the prefill;
  - one more request in every decode step that follows.
- The absent dose effect fits a threshold or event trigger better than an energy one.

**The randomised test (config 10), revised after the natural experiment.**
1. **Background:** light steady decode, concurrency 4, 128-token prompts, 3000-token outputs,
   60 minutes. It gives few prefills of its own, and at this load the GPU is mostly in the fast
   state (sweep at 0.5 req/s: 83 % fast).
2. **Events:** random times, at least 8 s apart (mean 15 s), about 240 in all. Each event's arm
   is drawn in balanced shuffled blocks:
   - sham (nothing sent);
   - tiny16 (16 tokens, almost no prefill: separates request handling from GPU work);
   - b512, b2k and b8k (512, 2000 and 8000 tokens);
   - paced8k (8 × 1000 tokens, 0.5 s apart: the same work, spread out).
3. **Requests:** random token ids, `max_tokens = 1`, so no decode load is added.
4. **Config 11** is the same with a 512-token prefill budget and the same seeds, hence the same
   event schedule.
5. **Optional arm:** the memory clock locked with `nvidia-smi -lmc` (DECISION_CRITERIA.md D1).
6. A dry run produced 240 events, 40 per arm.

**Limits.**
- One run, and 46 quiet arrivals in the fast state.
- The windows and the "quiet" definition were chosen by us. They are fixed now, before the
  randomised data.
- Arrivals cluster at high load, which is why only quiet arrivals are compared with random
  moments.

**Failures and corrections.**
- `arm_table` raised a KeyError when a state had no events. It now returns an empty table.
- Lint fixes: `zip(strict=True)` and unused loop variables.
- The first burst design had no tiny arm, ran 30 minutes, and used a background that kept the
  GPU mostly in the slow state. It was revised after the natural experiment, before any burst
  run.

**Next:** run config 10 twice and config 11 once; judge them by DECISION_CRITERIA.md §4–5.

## L028 — 2026-12-11 — Saturation sweep: knee, simulator validation on unseen data, and E1 on real arrivals and capacity (item 1)

**Data.**
- Run `runs/20261211T203338Z_e0_saturation_sweep_r1` (commit f081001).
- Conditions: on AC, Windows "balanced", desk about 22 °C. Llama-3.1-8B-Instruct; KV cache
  3 GiB (384 blocks of 64 tokens); 2048-token budget.
- Load: nine open-loop Poisson phases of 120 s, 0.5 to 2.0 req/s, with the E0c workload.
- Records: 1310 requests, 30,886 timed steps, 27,427 telemetry samples.
- The power limit was below its 120 W ceiling 27 % of the time (minimum 85 W), so this run is
  not calibration grade (`capdrift-e0` power check).

**Tools and outputs.**

| Tool | What it produced | Output folder |
|---|---|---|
| `capdrift-e0` | The run's own analysis | `runs/…/analysis/` |
| `capdrift-sim validate` | Simulator validation | `experiments/analysis/sim_validation_sweep_L028/` |
| `capdrift-e1-replay` (`capdrift/sim/e1_replay.py`) | E1 on the run's own arrivals and capacity, scored per phase | `experiments/analysis/e1_replay_sweep_L028/{in_sample,leave_one_phase_out}/` |

`engine_limits` now derives the block count from the KV size when vLLM, started with
`--kv-cache-memory`, logs no block count.

```
capdrift-e0 runs/20261211T203338Z_e0_saturation_sweep_r1 --reference runs/20261211T011829Z_e0_calibration_r1
capdrift-sim validate runs/20261211T203338Z_e0_saturation_sweep_r1 \
  --reference runs/20261211T011829Z_e0_calibration_r1 --out experiments/analysis/sim_validation_sweep_L028
capdrift-e1-replay runs/20261211T203338Z_e0_saturation_sweep_r1 --reference runs/20261211T011829Z_e0_calibration_r1 \
  --per-phase --tune in-sample --fast-memory --out experiments/analysis/e1_replay_sweep_L028/in_sample
capdrift-e1-replay runs/20261211T203338Z_e0_saturation_sweep_r1 --reference runs/20261211T011829Z_e0_calibration_r1 \
  --per-phase --tune loro --fast-memory --out experiments/analysis/e1_replay_sweep_L028/leave_one_phase_out
```

**1. Knee.** Per phase, measured under vLLM FCFS, over all of each phase's requests (the E1
replay below scores a trimmed window, so its "measured" column differs slightly):

| rate (req/s) | server attainment | interactive attainment | TTFT p90 (ms) | TPOT p50 (ms) | slow-memory share of time | KV used, max | mean running | temperature, mean (°C) |
|---|---|---|---|---|---|---|---|---|
| 0.5 | 1.000 | 0.827 | 426 | 28.0 | 0.17 | 0.40 | 3.4 | 57.8 |
| 0.75 | 1.000 | 0.116 | 458 | 33.6 | 0.59 | 0.65 | 5.7 | 62.8 |
| 1.0 | 1.000 | 0.009 | 446 | 37.3 | 0.70 | 0.76 | 8.4 | 65.1 |
| 1.15 | 1.000 | 0.102 | 500 | 39.8 | 0.72 | 0.87 | 10.2 | 65.9 |
| 1.3 | 1.000 | 0.014 | 539 | 41.6 | 0.74 | 0.92 | 12.6 | 66.5 |
| 1.45 | 0.926 | 0.006 | 1414 | 45.9 | 0.68 | 1.00 | 15.2 | 67.0 |
| 1.6 | 0.317 | 0.000 | 7477 | 47.7 | 0.48 | 1.00 | 17.1 | 67.5 |
| 1.8 | 0.180 | 0.000 | 14929 | 48.8 | 0.52 | 1.00 | 17.6 | 68.1 |
| 2.0 | 0.113 | 0.009 | 30775 | 49.0 | 0.52 | 1.00 | 17.6 | 68.0 |

- **How the extra columns were measured.** Slow share: the fraction of 50 ms telemetry samples
  at 9001 MHz between a phase's first and last send. KV used and running requests: from the
  step log.
- **Knee.**
  - Server attainment crosses 0.9 at about 1.46 req/s and 0.5 at about 1.56 req/s. The knee is
    about 1.5 req/s.
  - E0c rates: 70 %, 85 % and 95 % of the knee are 1.05, 1.28 and 1.43 req/s.
  - Above the knee, KV is full and queueing takes over.
- **The interactive class collapses already at 0.75 req/s.** TPOT p50 passes 30 ms as the
  batch grows and the slow-memory share jumps from 0.17 to 0.59.
- **Phase order.** The phases run in increasing order, so load, temperature and time are
  confounded in this table.

**2. Simulator validation on data it was not fitted to** (cost model from calibration r1;
capacity traces from this run):
- **Server attainment:** matches in every phase; the largest error is 0.011, at 1.6 req/s.
- **TTFT p90:** within 5 %, for example 1414 measured against 1347 simulated at 1.45 req/s,
  and 30,775 against 30,793 at 2.0 req/s.
- **TPOT:** within about 1–2 ms.
- **Interactive attainment:** within 0.035.
- **Preemptions:** 213 simulated against 130 in vLLM's log, so the simulator overcounts them.
  Recomputed prefill is up to 3 % high at 1.8–2.0 req/s. Neither moves attainment here.
- **Ablations** (scalar capacity, constant capacity, synchronous scheduling, no stalls): none
  is outside the spread.
- **What is circular.** With one run there is no spread, so the summary table's "within" counts
  are 0/0. TPOT agreement is partly by construction, because the capacity comes from the same
  run's step times. What is tested is the queueing, KV and preemption dynamics behind TTFT and
  attainment.

**3. E1 on real arrivals and capacity** (per phase; attainment, rejections count as failures):
- **Server SLO.**
  - Information-oracle gain over the best realisable variant: mean −0.000 in-sample (min
    −0.002) and −0.002 with leave-one-phase-out tuning (min −0.016). Never positive.
  - The SLO-aware policy is far better than FCFS above the knee:

    | rate (req/s) | FCFS | SLO-aware policy |
    |---|---|---|
    | 1.6 | 0.28 | 0.90–0.91 |
    | 1.8 | 0.13 | 0.86–0.88 |
    | 2.0 | 0.05 | 0.80–0.81 |

  - Simulated FCFS over the whole run matches the measurement: 0.626 against 0.626.
- **Interactive SLO.**
  - Oracle gain: mean +0.032 in-sample (max +0.086, at 1.45 req/s) and +0.046 with
    leave-one-phase-out tuning (max +0.107, at 1.6 req/s). It is 0.000 in 2–3 of 9 phases.
  - The best realisable variant is the PackServe-style estimator in 6 of 9 phases.
  - The two-factor model minus PackServe is negative in 7 of 9 phases.
- **The nowcast trails the reactive estimators.** The nowcast (the true current factors) is
  sometimes worse than they are, for example 0.297 against 0.341 at 1.0 req/s. The memory state
  flips every 1–3 s, while a request decodes for about 9 s. An EMA estimates the mean capacity
  over that lifetime better than the instantaneous value does. So the oracle minus the best
  realisable variant is the relevant gap, not oracle minus nowcast.
- **Forecastability.** Telemetry again adds nothing (`capdrift-e0`): mean absolute error
  changes by −3.0 %, −0.3 %, −3.1 % and −3.2 % at 1, 5, 10 and 30 s against the best of
  persistence and the EMA. The capacity's autocorrelation e-folds in 2 s.

**Interpretation.**
- For the E1 gate (DECISION_CRITERIA.md §2), the server class has nothing to gain from
  foresight.
- The interactive class has +0.03 to +0.05. That is about the size of the seed noise in the
  pilot (0.02), and of the per-phase sampling noise with 40–200 requests per phase. Nothing
  known at decision time forecasts it.
- Our expectation is that A1 fails or passes narrowly and A2 fails. E0c repeats decide.

**Limits.**
- One realisation: no run-to-run spread.
- Short phases (120 s, scored over 100 s).
- In-sample or leave-one-phase-out tuning across phases at different loads.
- The sweep is not E0c: the gate needs E0c's 30-minute runs, with heat-up and repeats.

**Failures and corrections.**
1. `engine_limits` failed on this run ("KV cache size not found"), as described under Tools,
   and was fixed.
2. The per-phase units first carried the label "repeats". Phases at different loads are not
   repeats, so they are now tuned on "other units", and the test was updated.
3. On the closed-loop calibration runs (not this run), the policy's attainment looked far
   below FCFS. That is real but not comparable: a rejection frees a closed-loop user, who sends
   another request. The report now adds goodput (requests meeting the SLO per second) for
   closed-loop units; there, the policy is ahead.

**Next:** E0c at 1.05, 1.28 and 1.43 req/s, three repeats each.

## L029 — 2026-12-11 — Prevention oracle: controlling the memory state is worth far more than forecasting it; assessment and decision criteria (items 3, 5, 6)

**Tool:**
- `capdrift-e1-replay --fast-memory` (`fast_memory`, `fast_memory_factors` and
  `prevention_table` in `capdrift/sim/e1_replay.py`);
- `--slo NAME:TTFT:TPOT` for extra SLOs;
- test `test_fast_memory_counterfactual_removes_only_the_slow_share`.

Results: the `prevention` section of each report in `experiments/analysis/e1_replay_sweep_L028/`
(commands in L028), plus `prevention_tpot_sensitivity/`:

```
capdrift-e1-replay runs/20261211T203338Z_e0_saturation_sweep_r1 --reference runs/20261211T011829Z_e0_calibration_r1 \
  --per-phase --tune in-sample --fast-memory --slo tpot35:500:35 --slo tpot40:500:40 --slo tpot50:500:50 \
  --slos tpot35 tpot40 tpot50 --out experiments/analysis/e1_replay_sweep_L028/prevention_tpot_sensitivity
```

**Purpose.** Item 3 asks whether we can prevent the slowdown instead of predicting it. Before
designing any prevention, bound what it could be worth: the control counterpart of the
information oracle.

**Method (prevention oracle).**
1. Each 1 s bin of the sweep's capacity trace spent a share q of its steps in the slow memory
   state. Its factors are divided by 1 + q(r − 1), with the run's own slow/fast ratios:
   r_dec = 1.181 and r_pf = 0.972. Prefill is slightly faster in the slow state.
2. The same arrivals are then replayed on this "memory always fast" capacity. Every variant is
   tuned again on it.
3. Nothing is charged for keeping the memory fast: no delay to prefills, no power taken from
   the cores beyond the measured prefill ratio. The gains are upper bounds.

**Results** (attainment; gain = fast-memory replay minus measured-capacity replay, mean over
the 9 phases, maximum in brackets):

| SLO | FCFS gain | best-policy gain | information-oracle gain, for comparison |
|---|---|---|---|
| server (2 s / 100 ms) | +0.042 (+0.313 at 1.6 req/s) | +0.007 in-sample, +0.011 leave-one-phase-out (+0.033) | −0.000 / −0.002 |
| interactive (500 ms / 30 ms) | +0.072 (+0.388 at 0.75 req/s) | **+0.173** in-sample, **+0.186** leave-one-phase-out (+0.308) | +0.032 / +0.046 |
| 500 ms / 35 ms | +0.154 (+0.560 at 1.0 req/s) | **+0.115** (+0.209) | +0.001 |
| 500 ms / 40 ms | +0.169 (+0.631 at 1.3 req/s) | **+0.063** (+0.114) | −0.001 |
| 500 ms / 50 ms | +0.041 (+0.193 at 1.45 req/s) | +0.005 (+0.020) | −0.003 |

- Under FCFS, a fast memory clock moves each SLO's attainment cliff up by about one load step.
  For example, at 40 ms and 1.3 req/s attainment rises from 0.15 to 0.78.
- With an SLO-aware policy, the gain is largest at TPOT targets of 30–40 ms, up to about 40 %
  above the slow-state decode floor of 28.2 ms. At 50 ms it is gone.

**Observation on the mechanism** (telemetry, sweep, between the first and last send):

| memory clock | SM clock (median) | power | power limit | samples |
|---|---|---|---|---|
| 9001 MHz | 2032 MHz | 119.4 W | 120 W | 12,950 |
| 11001 MHz | 1822 MHz | 119.7 W | 120 W | 10,828 |

- Mean power is within about 1 W of the limit in every phase, even at 0.5 req/s.
- The GPU is power-bound throughout. The slow memory state moves about 11 % more clock to the
  cores at the same power: a trade of memory bandwidth for compute that favours prefill and
  costs decode.
- It fits the natural experiment (L027): new work arrives, and the firmware shifts the budget
  toward the cores and is slow to shift it back.
- It also predicts that a memory-clock lock costs little: prefill was only 3 % slower in the
  fast state. If the lock is accepted, criterion D1 may land on "lock free".

**Back-of-envelope for prevention (a hypothesis to test, not a result).**
- **Model.** Two states, with transitions fitted by eye to the sweep at about 1 req/s:
  - spontaneous switching to slow: about 0.03 per second;
  - a switch triggered by an arrival into the fast state: about 0.22 per arrival;
  - return to fast: about 0.15 per second.
- **Prediction.** It gives a slow share of 62 % at 1 req/s; 67–72 % was observed.
- **Coalescing.** Admitting prefills together every T seconds gives:

  | T | slow share | decode faster by | TTFT cost |
  |---|---|---|---|
  | 2 s | about 48 % | about 2.5 % | about T/2 |
  | 4 s | about 36 % | about 4.5 % | about T/2 |

- **The conflict.** Such delays are incompatible with a 500 ms TTFT target. Prevention by
  coalescing can only pay where TTFT has slack and TPOT binds.
- **Pacing.** Pacing within a burst should not help if dose does not matter. The paced8k arm
  tests this.

**Assessment of the six directions** (independent view, recorded so it can be checked later):
1. **E1 on real near-saturation traces.**
   - The replay tooling is done and validated on the sweep.
   - The server class shows no information gap; the interactive class shows +0.03 to +0.05.
   - The formal gate needs E0c repeats. The expected verdict is that H1 fails at the server SLO
     and is marginal and not forecastable at the interactive one.
2. **Causality.** The natural experiment points to a cause that arrives with requests.
   Randomisation (config 10) is needed. The power-budget observation gives a concrete mechanism
   to test.
3. **Prevention.** It has the largest ceiling found so far: about 5× the information oracle at
   the interactive SLO, and still large where foresight is worth nothing (35–40 ms). Three
   things are unknown:
   - whether a schedule can capture it, especially near saturation, where the GPU never idles;
   - its TTFT cost;
   - whether a clock lock gives it away for free.
4. **Separate prefill and decode models.** No advantage over a PackServe-style estimator
   (L026). Not a contribution.
5. **Literature.** PACER (MI300X) sets memory-clock states with privileged control. ThermE and
   real-time thermal-aware scheduling shape work to preserve a hardware state. The general idea
   is not new. What may be new:
   - randomised identification of a scheduling-triggered memory-clock switch in LLM serving;
   - prevention with no clock privilege;
   - evaluation against both oracles and a lock baseline.

   See RESEARCH_DIRECTION.md §9.3.
6. **Criteria.** Written before the data: DECISION_CRITERIA.md, tracks A–E and a decision map.

**Which direction has the most potential.** Endogenous capacity (H4, RESEARCH_DIRECTION.md §9.2):
- **Why.**
  - It is the only direction whose measured ceiling is well above the noise. It holds across
    TPOT targets from 30 to 40 ms.
  - It changes what the scheduler is for: steering the hardware's state, not just admitting
    requests.
  - We found no prior work that does it without clock privileges for LLM serving.
- **The two most likely ways it dies.**
  - The cause is not the GPU work (C1b fails), or the slow state cannot be avoided under load
    (D2 fails).
  - A clock lock gives the same gain for free (D1).

  Both are cheap to test, about 2 h of laptop time, and come first in DECISION_CRITERIA.md §8.

**Limits.**
- One run.
- The counterfactual assumes the fast state's factors would hold under any load. It ignores
  temperature and any power headroom effect of keeping memory fast.
- The two-state prevention model is fitted by eye.
- Nothing here has been tested on a second GPU.

**Next** (in this order; DECISION_CRITERIA.md §8):
1. Clock-lock check.
2. Config 10, repeat 1.
3. E0c, one repeat per load.
4. Config 10, repeat 2, and config 11.
5. E0c, repeats 2 and 3.
6. Then: fit the state-transition hazards from configs 10 and 11, add a memory state that
   responds to the schedule to the simulator, and only then design a prevention policy (D3).

## L030 — 2026-12-11 — Clock-lock check (DECISION_CRITERIA.md D1), first attempt: refused inside WSL2

**What was run.** On the laptop, in the WSL2 shell as the normal user (venv active):
`nvidia-smi -lmc 11001,11001`.

**Output (verbatim):** "The current user does not have permission to change clocks for GPU
00000000:01:00.0. Terminating early due to previous errors."

**Meaning.**
- A serving stack inside WSL2, run as an ordinary user, cannot hold the memory clock. All our
  runs use that setting, and it is the unprivileged setting H4 targets (RESEARCH_DIRECTION.md
  §9.2).
- This does not settle D1. D1's attempt is from an administrator PowerShell on Windows, and that
  is still to do. If that is accepted, the lock's cost over 1 h is the next measurement.

**Also recorded.**
- **`pip install -e .` failed in the venv** with PEP 668's "externally-managed-environment".
  - Cause: `scripts/phase0_check.sh` creates the venv with uv when uv is available, and such a
    venv has no pip, so `pip` resolved to the system pip.
  - Nothing is broken. capdrift is installed in editable mode, so pulled code is used
    directly.
  - The new commands (`capdrift-causal`, `capdrift-e1-replay`, `capdrift-estimators`,
    `capdrift-bursts`) appear after `uv pip install -e .`. The runner itself starts the
    injector with `python -m capdrift.bursts` and does not need them.
- **Runner fix.** The disturbance and burst commands were built only after the dry run had
  exited, so a dry run did not show them. They are now built before it. A config with a
  `bursts:` section can be checked with `--dry-run` before a 1 h run.

## L031 — 2026-12-12 — Randomised prefill bursts, repeat 1: prefill causes the switch to the slow memory clock, but the episode ends within about a second; pacing makes it worse; most slow time follows the platform power limit

**Run:** `runs/20261211T222252Z_e2_prefill_bursts_r1` (config 10; code 95a0ea9, tree marked
dirty in the manifest).
- 1 h of background decode: concurrency 4, 128-token prompts, 3000-token outputs.
- 240 events in randomised balanced blocks, 40 per arm. Arms: sham, tiny16, b512, b2k, b8k,
  paced8k (8 × 1000 tokens, 0.5 s apart).
- The run started without the 10 min idle period. The GPU was cool anyway: first sample 36 °C,
  median 60 °C, max 67 °C.
- Memory clock over the run: 11001 MHz 59.3 %, 9001 MHz 39.2 %, idle clocks 1.4 %, 14001 MHz
  0.1 %.
- Power limit while serving (1st/50th/99th percentiles): 89 / 114 / 120 W.

**Analyses:**
- Pre-registered: `capdrift-causal` → `experiments/analysis/causal_bursts_r1_L031/`.
- Exploratory: `capdrift-mechanism` (new: `capdrift/analysis/mechanism.py`, 4 tests) on this
  run and the sweep → `experiments/analysis/mechanism_L031/`.
- Forecasting re-check: `capdrift-predict` on all six real runs →
  `experiments/analysis/capacity_prediction_L031/`.

**Integrity (all pass).**
- 240 events, 480 burst requests, all HTTP 200.
- `prompt_tokens` equal the tokens sent in every arm.
- Median latency: 16 tokens 71 ms, 512 tokens 174 ms, 1000 tokens 265 ms, 2000 tokens 488 ms,
  8000 tokens 2.0 s.
- The first request follows its event record by 0.2–2.9 ms. Event spacing matches the schedule
  within 46 ms.
- Wall time drifts about 4 s per hour against monotonic time. All streams use wall time, so
  this is harmless.
- Events by memory state at t0: fast 20–25 per arm, slow 12–18, unstable 0–3.

### Pre-registered criteria (DECISION_CRITERIA.md §4)

Outcome: the GPU leaves the fast state, for ≥ 1 s, within 5 s. Events that started fast.

| ID | Result | Value |
|---|---|---|
| C1 effect | **pass** | b8k 13/20 vs sham 0/25: RD +0.65, p 1.1e-6 |
| C1b prefill, not request handling | **pass** | b8k 13/20 vs tiny16 2/23, p 0.00025 |
| C2 dose–response | **pass** | risk 0, 0.12, 0.39, 0.65 (sham, 512, 2000, 8000 tokens). Logistic slope +0.95 ± 0.20 per log(1 + tokens), p 1.1e-6, odds ratio 1.93 per doubling. Temperature −0.60 per SD, p 0.012 |
| C3 precedence | **pass** | median (switch delay − burst duration) −0.36 s |
| C4 consequence | **fail** | decode-only step time in the 10 s after the burst vs before: −0.000 against sham |
| P1 prevention by pacing | **fail, reversed** | paced8k 22/23 (0.96) vs b8k 13/20 (0.65): risk ratio 1.47, p 0.017 |
| C5 reproducibility | pending | needs repeat 2 |

Cumulative incidence of the switch:
- b8k: 0.30 by 1 s, 0.55 by 2 s, 0.65 by 3 s.
- b2k: 0.35 by 1 s, 0.39 by 2 s.
- paced8k: 0.48 by 1 s, 0.74 by 2 s, 0.96 by 5 s.
- sham: 0 until 5 s, 0.08 by 8 s.

By the §4 outcome rule this is the "C1 and C3 pass, with C1b" branch, conditional on C5: the GPU
work itself causes the switch, so the prefill schedule is a lever. C2's dose effect points to
power, not to a per-request trigger.

### Exploratory (not pre-registered)

All of the following was chosen after seeing the criteria above.

**1. Why C4 failed: the triggered slow episode is short.** C4's computation was checked: the
windows and step filter are as pre-registered. C4 takes the median decode step time over the
10 s after the burst. The slow decode fills only the first 0.5–1 s of that window, too little to
move its median.
- Step times show it directly. The slow state adds ~19 % to a decode step: 24.1 → 28.7 ms at
  4 decode requests in this run. In the sweep: +18 to +19 % at 2–16 requests, +13 to +15 % at
  17–21. A step registers
  a switch at once.
- Events (started fast) whose decode-only steps were ≥ 10 % slower than before t0, by time after
  the burst's last completion:

  | arm | 0–0.25 s | 0.25–0.5 s | 0.5–1 s | 1–1.5 s | 2–3 s | 5–10 s |
  |---|---|---|---|---|---|---|
  | sham | 1/25 | 0/25 | 0/25 | 0/25 | 0/25 | 2/25 |
  | tiny16 | 0/23 | 0/23 | 0/23 | 0/23 | 1/23 | 2/23 |
  | b512 | 0/25 | 3/25 | 3/25 | 2/25 | 1/25 | 1/25 |
  | b2k | 18/23 | **22/23** | 8/23 | 5/23 | 3/23 | 4/23 |
  | b8k | 13/20 | 11/20 | 4/20 | 3/20 | 2/20 | 2/20 |
  | paced8k | 17/23 | 17/23 | 12/23 | 10/23 | 8/23 | 8/23 |

- Almost every 2000-token prefill was followed by slow decode. Usually it was back to normal
  0.5–1 s after the prefill ended.
- The pre-registered outcome counts only switches that NVML shows for ≥ 1 s (9 of 23 for b2k), so
  it undercounts the effect.
- NVML lags the step times. In an inspected b8k event, decode slowed at +2.12 s and NVML first
  read 9001 MHz at +2.30 s. NVML also showed a slow blip of about 0.5 s during that prefill.
- Episodes NVML does count (started fast, switched within 5 s) ended a median 1.1 s after the
  burst (b8k: IQR 0.64–1.39 s, n 13; paced8k: 1.1 s, n 22). Slow stretches lasted a median
  1.0 s (b2k), 1.5 s (b8k) and 3.0 s (paced8k).
- The episode's decode cost is small. 0.5–1 s of decode at +19 % is about 0.1–0.15 s of extra
  decode time per large prefill, measured on a light background. A median over C4's 10 s window cannot
  see it.

**2. Why pacing failed: the clock does not come back between the paced requests.**
- Each 1000-token request takes ~0.26 s, leaving ~0.24 s gaps. Those gaps are shorter than the
  ~0.5–1 s recovery.
- The slow state therefore covers the whole 3.8 s train. Slow share 0.71–0.75 in 1–4 s after t0
  (b8k 0.15–0.55). Mean decode ratio 1.14–1.16 (b8k 1.00–1.07).
- After the train, slow decode lingers: 8/23 events at 2–10 s against sham's 0–2/25.
- So spreading prefill work in time is the wrong direction. If timing helps at all, it is by
  concentrating prefill and leaving decode-only gaps longer than the recovery.

**3. Most slow time in this run was not caused by the bursts: it followed the platform power
limit.**
- 87 % of slow time was in stretches longer than 10 s.
- The slow share per 5 min block ranged from 0.06 to 0.80. Over 10 s means it correlated −0.72
  with the GPU power limit.
- Slow share while serving, by power limit:

  | limit (W) | ≤ 100 | 100–105 | 105–110 | 110–113 | 113–116 | 116–118 | 118–120 |
  |---|---|---|---|---|---|---|---|
  | slow share | 0.94 | 0.83 | 0.73 | 0.61 | 0.35 | 0.10 | 0.06 |

- The limit is the laptop's shared CPU/GPU power budget, as L021 showed with a CPU load: 109.5 →
  90 W within 0.3 s. Here it correlated −0.37 with the WSL VM's CPU utilisation (8–16 %);
  Windows-side load is not visible to us.
- The board drew its limit in every bin. In the low-limit bins the SM clock was higher (2.0–2.1
  GHz at 100–113 W) than at the full limit (1.98 GHz).

**4. At the full limit, the slow share rises with recent prefill, in both runs.** Samples at
≥ 119 W while serving, by prefill tokens per second over the previous 2 s:

| prefill tok/s | 0 | 0–250 | 250–500 | 500–1000 | 1000–2000 | 2000–4000 |
|---|---|---|---|---|---|---|
| burst run | 0.01 | 0.01 | 0.03 | 0.19 | 0.53 | 0.51 |
| sweep | 0.22 | 0.14 | 0.39 | 0.50 | 0.65 | 0.61 |

- In the sweep the limit sat at 120 W most of the time, and the slow share there is mostly this
  prefill-driven part.
- At E0c's loads (1.05–1.43 req/s × ~1060 prompt tokens ≈ 1100–1500 tok/s), large prefills
  arrive every ~0.7–1 s. That is about the recovery time, so the post-prefill episodes chain into
  long slow stretches.

**5. One hypothesis covers 3 and 4; it is not tested.** The GPU sits at its power limit, and its
firmware takes power from the memory when the limit binds harder:
- because the platform lowers the limit (3); or
- because compute-bound prefill wants more SM power (4).

Consistent with this:
- prefill time changes by −6 to +5 % in the slow state, with no consistent sign (compute-bound);
- decode is 19 % slower (memory-bound);
- the SM clock is higher in the slow state at equal power (L029: 2032 vs 1822 MHz).

NVIDIA does not document this policy.

**6. Unexplained.**
- Events that started slow: b8k brought the fast state back within 5 s in 11/18 events vs sham
  2/15 (p 0.011), with no change in the mean power limit (107 W). After 2 s, 0.52–0.54 of b8k's
  samples are fast, against 0.13 for sham.
- paced8k and b2k did not do this.
- One run, a secondary outcome: no interpretation until repeat 2.

**7. Forecasting, re-checked with this run held out (`capdrift-predict`, six runs,
leave-one-run-out).**
- On the burst run, telemetry predictors (which include the power limit and its recent drops)
  are worse than persistence at 1–10 s: by 59–166 % (raw) and 79–260 % (structured). Pooled over the six runs they are worse at 1–10
  s and do not beat the EMA at 30 s.
- The power limit explains the state at the same moment, not ahead of it.
- The state oracle would still cut the error by 38–89 %.
- Track A's status does not change.

### What this changes

- **Track C.** Causality for the switch holds in repeat 1, with C5 pending. C4 failed because
  its statistic, a median over 10 s, assumed the triggered state lasts. A step-time version is added for repeat 2 only
  (C4b, DECISION_CRITERIA.md §4).
- **Track D.**
  - P1, the pacing route to D2, failed in the opposite direction.
  - Arithmetic for the remaining timing route. Assumptions:
    - prefill throughput ≈ 4500 tok/s (from the burst latencies);
    - prefill share of GPU time u ≈ 0.24–0.33 at E0c's loads;
    - status-quo fast share ≈ 0.35 at the full limit (item 4);
    - recovery L ≈ 0.6 s after a prefill block (step times; 1.1 s by NVML).

    A policy that gathers all prefill into one block every c seconds keeps the memory fast for
    about (1 − u) − L/c of the time. Beating 0.35 needs c > L/(0.65 − u): 1.5–1.9 s, or
    2.7–3.4 s with L = 1.1 s. A request can wait up to c, so the interactive SLO (TTFT ≤ 0.5 s) is
    out of reach. At TTFT ≤ 2 s, c = 2 s gives a fast share of 0.37–0.46 against 0.35, for +1 s
    mean TTFT. The power-limit-driven slow time (item 3) is untouched by any schedule.
  - Expectation: a small net gain at best. This is to be measured in simulation (D3) before any
    vLLM work.
  - Config 11 (512-token budget) is the remaining hardware route to D2.
  - The clock lock (D1, administrator PowerShell) would remove the slowdown outright where it
    is allowed.
- **Track E.** On this laptop the slow state has two drivers: the shared CPU/GPU budget and
  prefill. A desktop or datacenter GPU has no shared budget. E1 should report whether the
  prefill-driven part exists there.
