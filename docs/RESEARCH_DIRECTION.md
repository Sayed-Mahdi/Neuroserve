# Research direction: critical review and hypothesis

*Status: approved direction, December 2026, amended by the requirements in Section 7. Sections 0–6
were written before any measurement; Section 9 (11 December 2026) records what the first
measurements changed, proposes H4, and positions it against prior work. The go/pivot criteria
are in [DECISION_CRITERIA.md](DECISION_CRITERIA.md). Every claim about other work comes from the papers' own abstracts and
summaries; read the papers before relying on any number. The measurement procedure is in
[EXPERIMENT_PROTOCOL.md](EXPERIMENT_PROTOCOL.md).*

## 0. Summary

A second literature pass changes the picture. **Four of the six directions we listed are already
being worked on, some by several groups in 2026:** self-calibrating latency predictors, KV-pressure-
and preemption-aware scheduling, uncertainty-aware output-length prediction, and frequency/thermal-
aware serving. On their own, none of them is an original contribution any more.

What looks open is narrower and more specific:

> **SLO schedulers assume the GPU's service rate is stationary, or correct for drift only after it
> has been observed. On GPUs whose sustainable throughput changes at runtime (power- and
> thermal-limited devices: laptops, edge boxes, power-capped servers), that assumption may cause
> admission control to over-commit exactly when capacity is falling.**

Existing thermal and frequency work treats the clock as a **knob the system controls** to save
energy. We would treat it as a **disturbance the scheduler cannot control but may be able to
anticipate.** Whether it matters at all is an empirical question, so the first phase is a
measurement study with explicit kill criteria, before any scheduler is built.

## 1. What existing work already covers

| Direction | Already covered by | What that means for us |
| --- | --- | --- |
| Deadline-aware ordering, admission, chunking | JITServe (NSDI 2026), SlidingServe, FlowPrefill, SLOs-Serve, Tempo, FairBatching, Cascade | Not a contribution. These are **baselines** |
| Self-calibrating latency predictor | PackServe: per-batch-size EMA correction of a profiled decode-time model (reported error 17.5% → 2.5%); SlidingServe: background recalibration with hot-swap; SOLA: online rescaling; NexusSched: fully online model | **Not novel by itself.** An EMA-corrected predictor is the *baseline* our predictor has to beat |
| KV-cache pressure and preemption cost | PKAS (simulates future KV use for admission), Cascade (latency budget drives preemption), UniBoost (cache-aware preemption), queueing analysis of memory-coupled preemption, an open vLLM V1 cost-aware preemption scheduler | Covered. We use KV pressure as an input, not as the contribution |
| Output-length uncertainty | TIE (ICML 2026: log-t length distribution, CVaR, in vLLM), SageSched (Gittins index over predicted distributions), URSA (risk-sensitive, offline-learned) | Covered, and strong. TIE is a **must-have baseline** |
| Frequency and thermal awareness | throttLL'eM, GreenLLM (SLO-aware frequency scaling for **energy**); HeatCache, ETCInfer, TAWS (**datacenter cooling**, thermal budgets); frequency-aware request dispatch across serverless GPUs | Covered **as a control problem** (choose clocks or cooling). Not, as far as we found, as an **uncontrolled disturbance** to a single engine's admission decisions |
| Single-GPU, multi-SLO serving | HorizonServe, HALO, MACE, LLMStation | Exists for co-location and multi-tenancy, mostly on workstation or datacenter GPUs |

The search was not exhaustive. Before committing, the review has to be extended to a full
related-work log (Section 8), including citation chains from these papers.

## 2. Critique of our six directions

### 2.1 Research gap

*Agreed, with a condition:* a gap has to be **shown by a measurement, not argued.** "No paper does
X" is weak; "the strongest existing scheduler loses Y% of SLOs in situation Z, and here is why" is
strong. The field moves monthly (SlidingServe June 2026, Cascade August 2026, PackServe September
2026), so being scooped is a real risk. Keep a dated related-work log and re-check it before each
phase.

### 2.2 Hardware awareness

The weakest assumption in our plan, and the most interesting one if it holds. Problems:

- **Most of the listed signals are already used or not observable.** Workload composition and KV
  pressure are standard inputs (Section 1). Memory bandwidth is not directly readable at runtime on a
  GeForce GPU: NVML reports utilization and clocks, not bytes per second. DCGM profiling counters are
  a data-center feature and may not work on a laptop GPU or under WSL2.
- **That leaves clocks, power and temperature.** The key question is not "do they vary?" but **"do
  they tell us anything that the measured step time does not already tell us?"** If the clock drops
  at the same moment the step time rises, an EMA on step times captures it, and telemetry is
  redundant. Telemetry only helps if it is a **leading** indicator (for example, temperature or
  power climbing before the clock is cut), or if it distinguishes *which* resource is throttled.
- **A sharper sub-idea:** decode is mostly memory-bound and prefill mostly compute-bound, so an
  SM-clock reduction should slow prefill much more than decode. A scheduler that knows which clock
  is being cut could shift the prefill/decode mix or chunk size accordingly. GreenLLM's
  phase-specific frequency control suggests the phases do respond differently, but we have not
  measured it on this GPU.
- **Generality.** A laptop-only result invites "this is a laptop artefact." The argument for
  relevance has to include power-capped data-center GPUs (power oversubscription is used in
  production clusters) and edge devices, and ideally one experiment on a non-laptop GPU.

### 2.3 Self-calibrating predictor

Already done (Section 1). Reframe: the contribution, if any, is a predictor that is **conditioned on
hardware state and forecasts over the admission horizon**, with **calibrated uncertainty**, compared
directly against a PackServe-style EMA correction. If it does not beat the EMA, that is the answer.

### 2.4 Engine-level implementation in vLLM

Agreed: lightweight gateway, real work inside vLLM. Practical notes:

- vLLM V1 accepts a custom scheduler class (`--scheduler-cls` / `scheduler_cls`). Its documentation
  warns that this interface is **not public and may change between versions**, so we pin one vLLM
  version for the whole study.
- Several baselines (TIE, JITServe, FairBatching, Tempo) are reported as built on vLLM. Using their
  code, where it is released, is better than re-implementing them.
- **Scope cut:** the paper should be vLLM-only. TensorRT-LLM and Dynamo become follow-up work and
  upstream contributions, not part of the first result. Doing three engines at once would sink the
  project.

### 2.5 CUDA optimization

Agreed fully, and we should be ready for the outcome to be **no custom kernel.** The decision rule:
write a kernel only if Nsight shows a bottleneck that (a) is on the critical path of the SLO failures
we measure, and (b) is not already addressed by the engine's kernels. A plausible candidate is the
fixed cost per prefill chunk, but that is a guess until profiled.

### 2.6 Benchmarking

Agreed. Additions:

- **Rejected and timed-out requests count as SLO failures** in the headline metric. We should also
  check which published papers report attainment only over admitted requests, because that changes
  how their numbers compare with ours.
- **Use the strongest baselines with their own code where possible:** TIE, an EMA-corrected
  predictive scheduler (PackServe-style), SlidingServe or JITServe if code is available, vLLM's
  priority mode, and FCFS for reference. A re-implemented baseline must be validated against its
  paper's reported behaviour, or reviewers will call it a straw man.
- **Real traces,** not only synthetic Poisson load: BurstGPT and the Azure LLM inference traces
  (bursty arrivals matter for admission control).
- **Throttling must be a controlled variable,** not noise. On a laptop it depends on power mode,
  AC/battery, ambient temperature and run history. Every run records clocks, power and temperature,
  and we need a way to induce throttling reproducibly (power limit or power mode if the driver
  allows it, a pre-heat phase, or a co-located load).
- **Report everything:** curves of attainment against load, repeated rounds with error bars, and
  results that go against the hypothesis.

## 3. Other weaknesses and assumptions to challenge

1. **The laptop is both the platform and the source of noise.** The phenomenon we study (throttling)
   contaminates every other experiment. Every comparison has to be paired and order-balanced, with
   thermal state recorded.
2. **WSL2 may limit the tools.** NVML clock and power readings, Nsight Systems GPU tracing and Nsight
   Compute all have WSL2 caveats. Verify in the first week; fall back to native Linux if needed.
3. **The 5090 laptop's power limit may vary by mode.** Our first `nvidia-smi` showed a 55 W cap
   (measured at idle, so it may mean nothing), on a GPU sold with a much higher maximum. If the cap
   really changes with power mode, that is direct evidence of a non-stationary service rate, and also
   a nuisance for reproducibility. To check in E0.
4. **Effect size may be small.** If sustained-load variation is a few percent, a scheduler cannot
   win much from it. That is what the kill criteria are for.
5. **Reactive correction may already be enough.** This is the most likely way the main hypothesis
   fails (Section 4, F2).
6. **Novelty window.** Even if the gap is real today, someone may publish it within months. A
   measurement study (E0, E1) is publishable on its own and protects the work.

## 4. Proposed hypothesis

**H1 (main).** On a GPU whose sustainable throughput changes at runtime because of power or thermal
limits, SLO-aware schedulers that use a stationary or reactively corrected latency model over-admit
requests after capacity drops, producing **clustered** SLO violations. A predictor that conditions on
hardware telemetry (clocks, power, temperature) and forecasts capacity over the admission horizon
reduces SLO failures (rejections counted) compared with the best reactive baseline, at equal or
higher goodput.

**H1b (mechanism).** Throttling affects prefill and decode differently (compute-bound against
memory-bound). Scheduling that knows which clock is limited, and adjusts the prefill/decode mix or
chunk size, beats scheduling that sees only a single slowdown factor.

**How H1 can fail, and what we do then:**

| Outcome | Meaning | Next step |
| --- | --- | --- |
| **F1:** capacity changes are not associated with an SLO-attainment drop larger than the run-to-run spread, in any realistic condition (especially near saturation). *Amended: no fixed variation threshold; see Section 7.* | Non-stationarity does not matter for SLOs on this hardware | Drop H1. Move to H2 or H3 |
| **F2:** variation is large, but EMA correction tracks it (no violation clustering beyond steady state) | Reactive correction is enough | Publish as a measurement finding; move to H2 or H3 |
| **F3:** telemetry does not lead step time (no useful lag in cross-correlation) | Nothing to forecast | Same as F2 |
| **F4:** H1 holds only on the laptop and not on a power-capped non-laptop GPU | Narrow result | Scope the claim to power-limited edge devices |

**Fallback hypotheses:**

- **H2.** Chance-constrained admission: admit a request only if the probability of meeting its SLO,
  combining output-length uncertainty (as in TIE) **and** step-time uncertainty, is above a target.
  Crowded area; the novelty would be the joint uncertainty and a fair evaluation.
- **H3.** Empirical transfer study: do the gains reported for the strongest SLO schedulers (measured
  on A100/H100 class GPUs) hold on a single consumer GPU, under a metric that counts rejections?
  Least original, but publishable at a workshop and useful to the community.

## 5. Revised plan

| Phase | Work | Exit criterion |
| --- | --- | --- |
| **0. Tooling check** (about 1 week) | vLLM at a pinned version on the RTX 5090 in WSL2; confirm NVML clocks, power and temperature; confirm Nsight Systems and Compute work; find out whether power limit or power mode can be set | A one-page note of what works. If key tools fail under WSL2, switch to native Linux |
| **E0. Characterization** (1–2 weeks) | Calibration, saturation sweep, sustained decode and prefill runs, near-saturation runs at 70/85/95% of the knee, predictable and unpredictable disturbances; step time per iteration with 50 ms telemetry | **Impact-based gate (F1);** F3 decides the kind of predictor |
| **E1. Opportunity analysis** (1–2 weeks) | Validated simulator replaying measured capacity traces; information oracle against the strongest baselines (EMA-corrected predictive admission, TIE, vLLM priority, FCFS); rejections count as failures; InferenceX AgentX and ShareGPT workloads | **Gate on the oracle gap (F2).** Pick H1, H2 or H3 |
| **1. Design** | Hardware-conditioned, horizon-forecasting predictor with calibrated uncertainty; admission and ordering policy; vLLM custom scheduler at the pinned version; thin gateway | Unit tests with a fake engine; predictor error and calibration measured offline on E0 data |
| **2. Evaluation** | Full comparison on real traces, paired and repeated; one non-laptop or power-capped GPU for generality | Results that confirm or refute H1/H1b, all reported |
| **3. Profiling-driven optimization** | Nsight on the failure cases; a kernel only if the decision rule in 2.5 is met | Either a kernel with an end-to-end SLO gain, or a documented "no kernel needed" |
| **4. Publication and upstream** | Reproducible artefact, preprint, workshop submission; vLLM upstream proposal; then TensorRT-LLM / Dynamo | — |

## 6. What we need from outside

- **A non-laptop NVIDIA GPU** for validation (required, Section 7).

- **An advisor** (for example, from your university), mainly for framing and for arXiv endorsement.

## 7. Requirements added after review (December 2026)

| Requirement | Where it is handled |
| --- | --- |
| Information oracle with perfect future capacity as the upper bound | Protocol §6; built and validated in E1 |
| No absolute 5% kill threshold; judge by SLO impact near saturation | Protocol §7; F1 amended above |
| NVIDIA AIPerf in the workflow from day one | All E0 configs drive load through AIPerf 0.14.0 (protocol §8) |
| Compatibility with InferenceX and MLPerf | MLPerf Llama-3.1-8B latency constraints as SLO classes; InferenceX AgentX scenario via AIPerf in E1; no official submissions (protocol §8) |
| Predictable and unpredictable capacity changes evaluated separately | E0d (fixed schedule) and E0e (random schedule); reported separately (protocol §5) |
| At least one non-laptop GPU | Protocol §9 |
| Rigorous experiment log with failed hypotheses, raw data, configs and all baselines | `experiments/LOG.md`, run directories, storage policy (protocol §10) |

The first entry of that log already records a failed assumption: the cost model cannot be fitted
from the same run it is used to analyse (LOG L005).

## 8. Related-work log (started December 2026)

SLO-aware scheduling:
- JITServe (NSDI 2026) — https://www.usenix.org/node/316749
- SlidingServe / Beyond Greedy Chunking — https://arxiv.org/abs/2606.05933
- FlowPrefill — https://arxiv.org/abs/2602.16603
- SLOs-Serve — https://arxiv.org/abs/2504.08784
- Tempo — https://arxiv.org/abs/2504.20068
- FairBatching — https://arxiv.org/abs/2510.14392
- SLO-Aware Scheduling for LLM Inferences — https://arxiv.org/abs/2504.14966
- Cascade — https://arxiv.org/abs/2608.06557
- PackServe — https://arxiv.org/abs/2609.33224

Latency predictors and online calibration:
- NexusSched — https://arxiv.org/abs/2509.23384
- HEADWAY / Mind the Gap — https://arxiv.org/abs/2611.36722
- ServeCast (cites SOLA) — https://arxiv.org/abs/2611.37708
- DriftSched — https://arxiv.org/abs/2606.02982
- MAPS — https://arxiv.org/abs/2609.15359

Output-length uncertainty:
- TIE (ICML 2026) — https://arxiv.org/abs/2604.00499
- SageSched — https://arxiv.org/abs/2603.07917
- LEAP — https://arxiv.org/abs/2610.41359
- Scheduling the Unschedulable — https://arxiv.org/abs/2604.06970

KV pressure and preemption:
- PKAS — http://cs.iit.edu/~scs/assets/files/ye2026pkas.pdf
- UniBoost / Beyond Prediction — https://arxiv.org/abs/2606.18431
- Queuing for Inference — https://arxiv.org/abs/2610.33923
- Multi-model offloading and preemption study — https://arxiv.org/abs/2605.19593
- vLLM cost-aware preemption — https://github.com/devaru-ai/vllm-cost-aware-preemption

Frequency, power and thermal:
- throttLL'eM — https://arxiv.org/abs/2408.05235
- GreenLLM — https://arxiv.org/abs/2508.16449
- VoltanaLLM — https://arxiv.org/abs/2509.04827 (added 2026-12-11)
- Phase-Decoupled, Model-Calibrated Power Control for Disaggregated LLM Serving — https://arxiv.org/abs/2609.11133 (added 2026-12-11)
- PACER: GPU Excursion Management for ML Workloads — https://arxiv.org/abs/2611.17206 (added 2026-12-11)
- ThermE — https://arxiv.org/abs/2610.00267 (added 2026-12-11)
- Smoothing the Ramp, Not the Peak — https://arxiv.org/abs/2608.01250 (added 2026-12-11)
- POLCA (power oversubscription in LLM cloud providers) — https://arxiv.org/abs/2308.12908 (added 2026-12-11)
- TAPAS (thermal- and power-aware scheduling for LLM inference in the cloud) — https://arxiv.org/abs/2501.02600 (added 2026-12-11)
- Survey of thermal-aware scheduling (incl. proactive avoidance of dynamic thermal management) — https://arxiv.org/abs/2310.00854 (added 2026-12-11)
- Found but not yet read: DynamoLLM, EcoInfer, DualScale (phase-aware DVFS for energy); RT-TAS (EMSOFT 2019, thermal-aware real-time scheduling on CPU-GPU platforms); NVIDIA workload power profiles and Max-Q settings for inference
- HeatCache — https://arxiv.org/abs/2609.12449
- ETCInfer — https://arxiv.org/abs/2609.15230
- TAWS — https://dl.acm.org/doi/10.1145/3757892.3757906
- Energy-aware serverless scheduling on shared GPUs — https://arxiv.org/abs/2606.30391

Single-GPU and edge serving:
- HorizonServe — https://arxiv.org/abs/2608.01785
- HALO — https://arxiv.org/abs/2610.04956
- MACE — https://arxiv.org/abs/2510.03283
- LLMStation (ATC 2025) — https://www.usenix.org/system/files/atc25-he-yongjun.pdf
- Layer-wise CPU-GPU scheduling on consumer GPUs — https://arxiv.org/abs/2611.01393

Engine interface:
- vLLM scheduler configuration (`scheduler_cls`) — https://docs.vllm.ai/api/vllm/config/scheduler.html

## 9. What the first measurements changed (11 December 2026)

Evidence: LOG L017–L029 and the analyses under `experiments/analysis/`. One GPU (RTX 5090
Laptop, WSL2), one model (Llama-3.1-8B-Instruct), mostly single runs. Read every number as
provisional until the repeats in [DECISION_CRITERIA.md](DECISION_CRITERIA.md) are in.

### 9.1 Findings that bear on the hypothesis

1. **The drift is mostly one discrete thing.** During serving, the memory clock switches between
   11001 MHz and 9001 MHz.
   - Decode steps are 17–20 % slower in the slow state, in all five runs.
   - Prefill moves by a few percent, with no consistent sign.
   - The power limit also moves: 85–120 W, below its ceiling for 27 % of the sweep. A CPU load on the
     host slows the compute-bound part (L021).
2. **Forecasting the drift is worth little.**
   - Replaying the sweep's own arrivals and capacity, the information oracle beats the best
     realisable scheduler by about 0 at the server SLO.
   - At the interactive SLO the margin is +0.03 to +0.05 attainment (at most +0.11). It falls to
     about 0 once the TPOT target is 35 ms or looser.
   - Telemetry does not improve on persistence or an EMA of step times at any horizon from 1 to
     30 s (L023 and the sweep).
3. **Separate prefill and decode factors are not an advantage** over a PackServe-style correction
   (L026).
4. **The slow state is partly caused by the work the engine is given.** In the sweep's open-loop
   traffic:
   - an arrival into a quiet GPU in the fast state was followed by a switch to the slow state
     within 1 s in 33 % of cases, against 6 % at random moments (L027);
   - the prompt length did not matter.

   This is an association with an exogenous cause (Poisson arrivals), not yet a randomised
   result.
5. **Holding the memory clock fast would be worth far more than knowing when it changes.**
   - Replaying the sweep with the slow state taken out (nothing charged for keeping it out), the
     best realisable policy gains +0.17 to +0.19 attainment at the interactive SLO, five times the
     information oracle.
   - At TPOT 35 ms: +0.12, where the information oracle gains 0.00.
   - At 40 ms: +0.06 (information: 0.00). At 50 ms: +0.005 (L029).
   - Under vLLM's own FCFS, the fast memory clock moves the attainment cliff by about one load
     step: at TPOT 40 ms and 1.3 req/s, attainment rises from 0.15 to 0.78.

Section 0 framed the clock as "a disturbance the scheduler cannot control but may be able to
anticipate". Findings 2, 4 and 5 challenge both halves of that sentence.

### 9.2 Candidate hypothesis H4: endogenous capacity

> **H4.** On power-limited GPUs, the vendor's power-management firmware changes the memory clock
> in response to the work the serving engine issues. Capacity is then partly a consequence of the
> schedule, not only an external disturbance. A scheduler that shapes when and how work is issued,
> without privileged clock control, can keep the GPU in its fast state. It can then raise SLO
> goodput by more than any predictor of the slowdown, and more than the run-to-run spread.

How H4 fails is set out in DECISION_CRITERIA.md (tracks C, D and E). The doubts we hold now:

- **TTFT headroom.** Holding prefills back costs TTFT. The interactive class (TTFT ≤ 500 ms) leaves
  little room. A prevention scheme that needs seconds of coalescing can only pay off where TTFT
  has slack and TPOT binds: server-like TTFT with a TPOT target of 35–40 ms, where the ceiling is
  still +0.06 to +0.12.
- **Saturated GPUs.** The natural experiment covers arrivals into quiet periods. Near saturation
  the GPU never idles, and we do not know whether any schedule keeps the fast state there.
- **Other drivers of the governor.** The governor may also respond to things a scheduler cannot
  touch: temperature, or the laptop's own power-sharing between CPU and GPU (L016, L021). Then the
  part of the slow share that arrivals explain may be small.
- **A one-line fix.** If locking the memory clock (`nvidia-smi -lmc`) works and costs nothing, it
  removes the problem where it can be applied. That limits H4 to settings without that privilege.
- **Platform.** The switching may be specific to laptop GDDR7, this driver, or WSL2. Many
  datacenter GPUs keep their memory clock fixed. PACER reports discrete memory-clock states on
  MI300X, so the behaviour is at least not unique to this laptop.

### 9.3 Closest prior work, and where H4 would differ

Every description below comes from the papers' own text (abstract and method sections); none of
the results has been reproduced.

| Work | What it does | Actuator | Objective | Difference from H4 |
|---|---|---|---|---|
| **PACER** (arXiv 2611.17206), AMD MI300X | Firmware power management under electrical design limits causes kernel-level variation. PACER fixes a graphics-frequency cap and one of three memory-clock states per batched-token bucket, applied once per scheduler epoch: +3–12 % performance, within 3 % of an oracle | Privileged clock limits | Performance | **Closest.** Same observation (memory-clock states vary with load and matter for inference) at scheduler-epoch granularity. H4 uses no clock control: the schedule is the only lever, on a GPU where the operator may not hold clock privileges. H4 must beat or match a clock lock where one exists (criterion D1) |
| **ThermE** (2610.00267), edge SoC | Predicts the shared thermal headroom that prefill and decode consume, and picks actions that trade serving quality now against headroom later. Vendor governors, it notes, "react only near hardware throttling thresholds without knowledge of request state or upcoming work" | DVFS and serving actions | Sustained serving quality | **Closest in spirit:** the work issued consumes a hardware resource that later limits capacity. Thermal headroom moves over tens of seconds; H4 concerns a discrete, sub-second memory-clock state on a discrete GPU, with no DVFS actuator |
| **Smoothing the Ramp, Not the Peak** (2608.01250) | Chunked prefill lowers the power ramp rate but not peak power; consequences at grid scale | Scheduling budget | Characterisation | Shows that the schedule shapes the power trace. It does not study clocks or latency SLOs. Config 11 (512-token budget) tests the same lever against the memory clock |
| **Phase-decoupled power control** (2609.11133), GreenLLM (2508.16449), VoltanaLLM (2509.04827), throttLL'eM (2408.05235) | Clock windows or power caps per phase (prefill, decode) under latency guards | Privileged clocks and power caps | Energy | They set the clocks. H4 takes the clock policy as given and shapes the load it sees |
| **POLCA** (2308.12908), **TAPAS** (2501.02600) | Power oversubscription; thermal- and power-aware placement in LLM clusters | Placement, caps | Cluster capacity | Different scale (cluster, not one engine's step stream) |
| **Thermal-aware real-time scheduling** (survey 2310.00854; RT-TAS, EMSOFT 2019) | Schedule tasks so the hardware does not trigger dynamic thermal management | Task order and timing | Deadlines | **The general idea is classical:** shape the workload so the hardware does not throttle. H4 cannot claim it. What could be new is the trigger (memory-clock switching by a power governor during LLM serving), its randomised identification, and an evaluation of SLO goodput bounded by information and prevention oracles, against a privileged-lock baseline |
| **PackServe** (2609.33224), SlidingServe (2606.05933) | SLO-aware scheduling with online correction of a latency model | Admission, chunking | SLO goodput | Reactive correction is a solved component (our L026 agrees). Prior work treats GPU speed as something to estimate, not something the schedule changes |

### 9.4 What would and would not count

These would make H4 a contribution:
1. Randomised evidence that the engine's own work triggers the slowdown (track C).
2. A scheduling policy that recovers a material part of the prevention ceiling net of its TTFT
   cost, on hardware, beyond the spread (D3, D4).
3. A comparison with the privileged clock lock (D1).
4. A second GPU (track E).

These would not:
- an association;
- a gain in simulation only;
- a gain that a clock lock gives for free wherever it can be applied;
- a laptop-only effect presented as general.

The fallbacks H2 and H3 (Section 4) remain. A measurement paper is a further fallback: it would
report the causal identification, the information and prevention oracles, and the estimator
comparison.
