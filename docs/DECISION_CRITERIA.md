# Decision criteria: continue, pivot or stop

*Written 2026-12-11, before the data that will judge them (configs 10 and 11, E0c). Evidence
behind the current status: LOG L023–L031 (status updated 2026-12-12 after config 10, repeat 1). Once a run has been analysed, its criteria do not
change. A later change is logged with its reason and applies to new data only. Both
outcomes of every criterion are reported.*

## 0. Where we stand

| Track | Question | Evidence so far | Status |
|---|---|---|---|
| **A** | Original H1: does *forecasting* capacity beat the best reactive scheduler? | Sweep replay (one run): information-oracle gain **≈ 0** at the server SLO; **+0.03 to +0.05** mean (at most +0.11) at the interactive SLO; **≈ 0** once the TPOT target is 35 ms or looser. Telemetry adds nothing over an EMA at 1–30 s horizons (L023, sweep). The same holds with six runs, including the burst run, where the power limit moved between 89 and 120 W (L031). | **Likely to fail.** The formal gate needs E0c repeats |
| **B** | H1b: do separate prefill and decode factors beat single-factor correction? | Better than one scalar factor. No better than a PackServe-style per-batch-size decode EMA with a calibrated prefill scale, in prediction error (5 runs) or in simulated scheduling. | **Fails as a contribution** (L026) |
| **C** | Do scheduling decisions *cause* the GPU's switch to the slow memory clock? | Randomised bursts, repeat 1 (L031): C1, C1b, C2, C3 pass. Risk of a switch within 5 s: sham 0, 512 tokens 0.12, 2000 tokens 0.39, 8000 tokens 0.65 (p 1e-6). From step times, 22 of 23 2000-token prefills were followed by slow decode. C4 fails because the episode lasts 0.5–1 s after the prefill: too short to move C4's median over 10 s. | **Established in one run.** C5 (repeat 2) pending |
| **D** | Can scheduling *prevent* the slowdown, and is that worth more than predicting it? | Prevention oracle (memory clock held fast, nothing charged for it): at the interactive SLO, best-policy attainment **+0.17 to +0.19** mean (max +0.31), five times the information oracle. At TPOT 35 ms: +0.12 against 0.00; at 40 ms: +0.06 against 0.00; at 50 ms: +0.005. Repeat 1 of config 10 (L031): pacing prefill *raises* the risk (0.96 vs 0.65), because the clock does not recover in short gaps. Most slow time in that run followed the platform power limit, which no schedule controls. Arithmetic: gathering prefill into blocks beats today's fast share only with blocks ≥ 1.5–1.9 s apart, beyond a 0.5 s TTFT. | **Large ceiling; the scheduling route is narrow** (L029, L031). Config 11, D1 and D3 decide it |
| **E** | Does any of this happen off the laptop? | Not tested. On the laptop the slow state has two drivers: the shared CPU/GPU power budget (L021, L031) and prefill. | Open |

## 1. Rules that apply to every track

- **Attainment** = requests meeting both SLO targets / requests sent in the scored window.
  Rejections and errors count as failures. SLO classes: server (TTFT ≤ 2 s, TPOT ≤ 100 ms) and
  interactive (TTFT ≤ 500 ms, TPOT ≤ 30 ms). The TPOT sensitivity (35, 40, 50 ms) is reported
  alongside.
- **Spread** = the standard deviation, across repeats of one configuration, of the quantity
  being compared, measured on hardware. With fewer than 3 repeats there is no spread, and no
  criterion that needs one can pass.
- **Best realisable baseline** = the best of FCFS, the static model, the two-factor reactive
  estimator, the scalar reactive estimator and the PackServe-style estimator. Each is tuned
  by leave-one-run-out across repeats (in-sample only if no repeat exists, and then flagged).
- **Simulator first, hardware last.** A simulated gain is a ceiling or a prediction. A claim
  about the system needs a hardware result beyond the spread.

## 2. Track A — the original hypothesis (H1: forecast capacity)

This is the E1 gate of protocol §7, made concrete.

**Data.** E0c (`configs/e0/05_near_saturation.yaml`) at 70 %, 85 % and 95 % of the knee
(1.05, 1.28 and 1.43 req/s; knee about 1.5 req/s, L028), 3 repeats each, in rotated order.
Each run is replayed with `capdrift-e1-replay` (its own arrivals and capacity).

| ID | Criterion | Passes if |
|---|---|---|
| A1 | Opportunity | For at least one SLO class: the information-oracle gain over the best realisable baseline is ≥ max(0.03, 2 × spread) at ≥ 2 of the 3 loads, and positive in every repeat |
| A2 | Realisability | A forecaster that uses only information available at decision time closes ≥ 30 % of the A1 gap on held-out repeats. No SLO class may lose more than 0.01 |

**Outcomes.**
- **A1 fails:** H1 is rejected on this hardware (outcome F2 in RESEARCH_DIRECTION.md §4). This
  is reported as a finding: an SLO-aware reactive scheduler loses nothing measurable to
  capacity drift here.
- **A1 passes, A2 fails:** there is an opportunity, but it cannot be forecast (F3). Report it
  and do not build a forecaster.
- **Both pass:** continue H1 as planned.

## 3. Track B — separate prefill and decode capacity (H1b)

| ID | Criterion | Passes if | Now |
|---|---|---|---|
| B1 | Prediction | Two-factor MdAPE is ≥ 1.0 percentage point better than `packserve_cal` on prefill-heavy 64-step horizons, in ≥ 3 of 5 runs | 0 of 5 (best: sweep, 0.6 pp) |
| B2 | Scheduling | In E1 replays of real runs, two-factor minus the best single-factor rival is ≥ +0.02 attainment (mean over loads) for one SLO class | −0.01 to −0.02 (sweep, interactive) |

**Outcomes.**
- **B fails:** the two-factor model stays as an engineering component and is not claimed as a
  contribution. The measurement behind H1b stands and is reported as characterisation:
  - in the slow memory state, decode steps are ×1.17–1.20 slower in all 5 runs, while the
    prefill factor moves by ×0.94–1.05 with no consistent direction;
  - under CPU load the compute-bound factor rises by about 40 % on 162-token steps (L021,
    L026).
- **B passes on new data** (for example, runs where prefill capacity drifts on its own): the
  claim is scoped to those conditions.

## 4. Track C — does scheduling cause the slow memory state?

**Data.** `configs/e0/10_prefill_bursts.yaml`, two repeats (1 h each, about 240 randomised
events, 40 per arm). Analysis: `capdrift-causal <run> <run>`, which computes exactly these
criteria. Outcome: the GPU leaves the fast state (11001 MHz) within 5 s of the event, for
events with the fast state held for 1 s before it. The 2 s and 10 s windows are reported too.

| ID | Criterion | Passes if |
|---|---|---|
| C1 | Effect | Largest burst (b8k) vs sham: risk difference ≥ 0.15, Fisher p < 0.01 |
| C1b | Prefill, not request handling | b8k vs tiny16 (16 tokens): risk difference ≥ 0.15, p < 0.01 |
| C2 | Dose–response | Risk does not decrease from sham through 512, 2000 and 8000 tokens, and the logistic slope on log(1 + tokens) is > 0 with p < 0.05 |
| C3 | Temporal precedence | Median (switch delay − burst duration) ≤ 1 s |
| C4 | Consequence | Background decode step time after b8k is ≥ 5 % above sham's |
| C5 | Reproducibility | Risk difference (b8k vs sham) is positive in each repeat |
| C4b | Consequence, from step times (added 2026-12-12 after repeat 1, L031; **judged on repeat 2 only**) | Among events that started fast, the share whose median decode-only step time in the 0.5 s after the burst's last completion is ≥ 1.10 × its median in the 5 s before t0: b2k minus sham ≥ 0.30 with Fisher p < 0.01. Computed with `capdrift-mechanism` (post-burst table, windows 0–0.5 s) |

**Supporting evidence (done; it cannot pass C on its own).** The natural experiment on the
sweep (L027). There, arrivals are exogenous (Poisson), but request handling, prefill and the
larger decode batch that follows all come together.

**Outcomes.**
- **C1, C3 and C5 pass:** the claim "admitting work causes the switch to the slow memory
  state, on this GPU and driver" can be made.
  - With C1b: the cause is the GPU work, so the prefill schedule is the lever.
  - Without C1b: the cause is the request event, and the lever is request batching at the
    frontend, not prefill shaping.
- **C2** decides the mechanism, not causality:
  - a dose effect points to energy or power;
  - no dose effect points to a threshold or event trigger, as the sweep suggests.
- **C1 fails:** the association on the sweep came from something other than the arrivals
  themselves. Track D stops, and the project goes back to A, H2 or H3.

## 5. Track D — prevention (endogenous capacity)

Hypothesis H4 (RESEARCH_DIRECTION.md §9): the GPU's capacity depends partly on the schedule.
A scheduler that keeps the memory clock in its fast state, without privileged clock control,
raises SLO goodput more than one that predicts or reacts to the slowdown.

| ID | Criterion | Passes if | Now |
|---|---|---|---|
| D0 | Ceiling | Prevention-oracle gain (memory held fast, no cost charged) for the best realisable policy is ≥ 0.05 mean over loads, for an SLO class with TPOT ≤ 40 ms, and ≥ 2 × the information-oracle gain. Repeated on E0c | **Passes on the sweep** (interactive +0.17 vs +0.03; TPOT 35 ms +0.12 vs 0.00; 40 ms +0.06 vs 0.00); E0c pending |
| D1 | The clock-lock baseline | Measured first. Run config 10 with the memory clock locked (`nvidia-smi -lmc 11001,11001`, admin PowerShell; undo with `-rmc`). Record (a) whether the lock is accepted, (b) slow share under the lock, and (c) its cost: prefill factor, SM clock, power, temperature over 1 h | Refused inside WSL2 as a normal user (L030). Admin PowerShell attempt pending |
| D2 | Scheduling can prevent it | On hardware: paced8k risk ≤ 0.5 × b8k risk with p < 0.05 (criterion P1 in `capdrift-causal`), or the 512-token budget (config 11) cuts b8k's risk by half with p < 0.05, or a policy cuts the slow-state share by ≥ 20 % (relative) at equal throughput (±2 %) | P1 route failed in reverse on repeat 1 (0.96 vs 0.65, p 0.017; L031). Config 11 and the policy route remain |
| D3 | Net value in simulation | A simulator whose memory state responds to the schedule, with hazards fitted from configs 10 and 11, predicts a net gain for the prevention policy (TTFT cost included) of ≥ 0.03 over the best realisable baseline at some E0c load, and ≥ 30 % of the D0 ceiling | Not built. L031's arithmetic expects a small gain at best: a 0.5–1 s recovery after each prefill block, and power-limit-driven slow time that no schedule touches |
| D4 | Hardware confirmation | The prevention policy, in vLLM, beats the best realisable baseline on hardware by more than the spread (≥ 3 repeats) at ≥ 1 E0c load, rejections counted, and is compared with the clock lock where the lock is available | Not built |

**Outcomes.**
- **D0 fails on E0c:** stop D. Fast memory is not worth much in near-saturation serving here.
- **D1, lock accepted and free** (prefill within 3 %, no thermal or power penalty over 1 h): where an
  operator can lock clocks, the lock is the answer and no scheduler is needed. D continues only for
  the unprivileged setting: cloud tenants, consumer machines, local LLM apps. That setting is stated
  as the scope of any claim. Whether it alone justifies a paper is decided then, and logged.
- **D1, lock refused or costly:** scheduling is the lever, or the trade-off itself (fast memory
  against core power) becomes the object of study.
- **D2 fails:** the slowdown is caused by the schedule but cannot be avoided by changing it on this
  platform. Report the causal finding as characterisation and go to H2 or H3.
- **D3 and D4 pass:** this becomes the main contribution.

## 6. Track E — generality

| ID | Criterion | Passes if |
|---|---|---|
| E1 | The phenomenon exists elsewhere | On one non-laptop GPU (desktop GeForce, or a datacenter GPU with a power cap): the memory clock leaves its top serving state for ≥ 5 % of the time under the sweep's loads |
| E2 | The cause replicates | C1 passes on that GPU (one repeat of config 10) |

**Outcomes.**
- **E1 fails:** any D result is scoped to power-limited laptop GPUs. The title and abstract say so.
- **E1 passes and E2 fails:** report "same symptom, different cause".

## 7. Decision map

| A | C | D0 | D1 | D2 | Next |
|---|---|---|---|---|---|
| pass | any | any | any | any | Continue H1. D is a second paper if C passes |
| fail | pass | pass | lock refused or costly | pass | **Pivot to H4** (prevention by scheduling) |
| fail | pass | pass | lock free | pass | H4 for the unprivileged setting only, or a measurement paper with the lock as the practical advice. Decide and log |
| fail | pass | any | any | fail | Measurement and causal-identification paper. Then H2 |
| fail | fail | any | any | any | H2 (joint length and step-time uncertainty) or H3 (transfer study) |

Whatever the branch, one result is already secure: SLO-aware admission control beats vLLM's FCFS by
a wide margin above the knee. At the server SLO at 1.6 req/s it raises attainment from 0.28 to 0.90.
This is known from prior work (SLOs-Serve, PackServe and others), so it is a baseline, not our
contribution.

## 8. Order of runs on the laptop (most decision value per hour first)

1. **Clock-lock check** (2 minutes): is `nvidia-smi -lmc` accepted? Undo it at once. It decides how
   D is scoped.
2. ~~**Config 10, repeat 1** (1 h): C1–C4 and P1.~~ Done 2026-12-11 (L031).
3. **E0c, one repeat per load** (3 × 31 min): A1 and D0 on near-saturation runs, one realisation.
4. **Config 10, repeat 2, and config 11** (2 h): C5 and D2.
5. **E0c, repeats 2 and 3** (6 × 31 min, rotated order): the spread that A1 and D4 need.
6. If D1's lock is accepted: config 10 with the lock (1 h).
