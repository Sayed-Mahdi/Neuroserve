# Project plan: deadline-aware LLM serving on a single GPU

> **Superseded in part (Dec 2026):** the research direction, hypothesis and phases were revised after a deeper literature review. See [RESEARCH_DIRECTION.md](RESEARCH_DIRECTION.md). Sections 1 and 4 still apply.

## 1. The problem

### 1.1 In plain words

One GPU serves many users at the same time. Their needs are very different:

| User | What they are doing | What they need |
| --- | --- | --- |
| Alice | Live chat | The reply must **start** within ~0.3 s, then stream smoothly |
| Bob | Overnight batch job (summarize 500 documents) | Each result within ~30 s is fine |
| Carol | Pastes a 5,000-word document and asks a question | A few seconds is acceptable |

Serving engines such as vLLM schedule requests **first come, first served** by default. If Bob's
batch and Carol's long prompt arrive just before Alice, Alice waits behind them and her chat freezes,
even though Bob could have waited. **The GPU is not too slow; it is working on the wrong thing first.**

### 1.2 In technical terms

An LLM request has two phases:

- **Prefill:** the whole prompt is processed in one pass. Long prompts make this slow and it blocks
  every other request in the same step (*head-of-line blocking*).
- **Decode:** one token is generated per step. Its speed sets the *inter-token latency* (ITL).

Services promise **SLOs** (service-level objectives), for example *"95% of chat requests get their
first token within 300 ms and then a token at least every 50 ms."* Under load, a scheduler that does
not know these targets:

1. lets long prefills delay urgent requests (time-to-first-token, TTFT, explodes);
2. accepts requests it cannot finish in time, so they fail late after using GPU time
   (wasted work, and everyone else gets slower);
3. treats relaxed batch work and urgent interactive work the same.

The usual fix is buying more GPUs. The goal of this project is to meet more SLOs **on the same GPU**.

### 1.3 Why it is still open (as of Dec 2026)

- Research is active: JITServe (NSDI 2026), FlowPrefill (2026), SlidingServe (2026), SLOs-Serve,
  FairBatching, Tempo and others report large SLO gains over plain vLLM. Most are research
  prototypes, not features of the mainstream engines.
- NVIDIA Dynamo has priority scheduling, but its documentation states that it is not admission
  control, does not reserve capacity for high-priority requests, and does not preempt admitted work.
- Almost all published evaluations use data-center GPUs (A100/H100). **Whether these ideas carry
  over to a single consumer GPU**, with smaller batches and tighter memory, is largely unmeasured.

## 2. The solution

### 2.1 One sentence

A deadline-aware scheduler for LLM serving, prototyped as a gateway in front of stock engines, then
built into the engine (TensorRT-LLM, C++), and supported by a GPU kernel that makes fine-grained
prefill cheap, all measured against the engines' own scheduling on an RTX 5090 Laptop GPU.

### 2.2 How it works

```
 clients (OpenAI-compatible API)
        │  each request carries an SLO class: chat | batch | ...
 ┌──────▼─────────────────────────────────────────────────────┐
 │ Gateway (Python, FastAPI)                                  │
 │  • SLO classes: TTFT and ITL targets per class             │
 │  • latency predictor: "how long would this take right now?"│
 │  • policies (pluggable): FCFS, EDF, least-slack-first,     │
 │    early rejection / admission control, deferral           │
 │  • metrics: SLO attainment, goodput, decision log          │
 └──────┬─────────────────────────────────────────────────────┘
        │
 ┌──────▼──────────────────┐     ┌────────────────────────────┐
 │ vLLM (stock)            │ or  │ TensorRT-LLM               │
 │ priority scheduling     │     │ + our SLO policy in its    │
 │                         │     │   C++ batch scheduler      │
 └──────┬──────────────────┘     └──────────┬─────────────────┘
        │       attention kernels (ours for mixed prefill/decode batches)
 ┌──────▼───────────────────────────────────▼─────────────────┐
 │ RTX 5090 Laptop GPU (24 GB)                                │
 └────────────────────────────────────────────────────────────┘
```

Three levers, from easiest to hardest:

1. **Order and admission (gateway, Python).** Serve the request closest to missing its deadline
   first; refuse or defer requests early when the predictor says their SLO cannot be met, instead
   of failing them late.
2. **Per-step decisions inside the engine (TensorRT-LLM, C++).** The gateway only decides once per
   request; the engine decides every step which requests join the batch and how large a prefill
   chunk to run. Moving the policy there makes it far more precise.
3. **Cheap small prefill chunks (Triton / CUDA kernel).** Chunked prefill lets urgent work run
   between pieces of a long prompt, but each chunk pays fixed overhead, so time-to-first-token
   rises. An attention kernel tuned for mixed prefill + decode batches lowers that cost, so the
   scheduler can chunk more finely without the penalty.

### 2.3 Research questions

- **RQ1.** How much SLO attainment does stock vLLM / TensorRT-LLM lose under load on a single
  consumer GPU, and where does the time go?
- **RQ2.** Which published scheduling ideas (EDF, least-slack-first, admission control, deferral)
  still help at single-GPU scale, and by how much?
- **RQ3.** How much does moving the policy from the gateway into the engine (per-step) add?
- **RQ4.** Does a kernel optimized for mixed prefill/decode batches let the scheduler use smaller
  chunks, and how many more SLOs does that meet?

### 2.4 How success is measured

| Metric | Meaning |
| --- | --- |
| **SLO attainment** (per class) | % of requests meeting both their TTFT and ITL targets. **Headline metric** |
| **Goodput** | Requests (or tokens) per second that met their SLO |
| Throughput | Total output tokens per second. Must not drop much |
| Rejection / deferral rate | How often admission control says no |
| TTFT, ITL, end-to-end latency | P50 / P95 / P99 |
| GPU state | Utilization, memory, clocks, power, temperature (laptops throttle) |

**Target result:** at the same load, chat SLO attainment rises substantially (aim: from roughly 60%
to 90%+; real numbers come from Step 1), batch SLO attainment stays near 100%, and throughput stays
within a few percent of the baseline.

**Rules for the experiments:** fixed random seeds, repeated rounds with error bars, order-balanced
comparisons, GPU clocks and temperature recorded, raw results kept, and results that go against us
reported too.

## 3. Steps

Each step ends with something that works and a committed result.

### Step 1 — Baseline (Python, Nsight, NVML)

- Set up vLLM with an 8B instruct model (Llama-3.1-8B or Qwen2.5-7B) on the RTX 5090 in WSL2.
- Write the **load generator**: Poisson arrivals, a mix of chat and batch requests, prompt and output
  lengths drawn from ShareGPT, seeded and reproducible.
- Measure stock vLLM (FCFS and its priority mode) at increasing load; record GPU state with NVML.
- Profile one overloaded run with Nsight Systems to see where latency comes from.
- **Deliverable:** baseline report and the SLO-attainment-vs-load curve (answers RQ1 for vLLM).

### Step 2 — Gateway and scheduling policies (Python)

- OpenAI-compatible FastAPI gateway with streaming, in front of vLLM.
- SLO classes in YAML config; policy plugin interface; decision log; Prometheus metrics.
- Policies: FCFS (baseline), EDF, least-slack-first, admission control, deferral of batch work.
- A **fake engine** for tests, so the logic is tested without a GPU; CI on GitHub Actions.
- **Deliverable:** policy comparison on the RTX 5090 (answers RQ2).

### Step 3 — GPU cost profiler (C++ / CUDA)

- A C++ tool that times prefill and decode steps with CUDA events across prompt lengths, batch sizes
  and chunk sizes on the RTX 5090.
- Fit a **latency predictor** from the measurements (start with regression, scikit-learn) and use it
  in admission control.
- **Deliverable:** cost model with its prediction error, and the gain from prediction-based admission.

### Step 4 — Policy inside TensorRT-LLM (C++)

- Set up TensorRT-LLM (NVIDIA container if WSL2 is difficult); rerun the Step 1 baseline on it.
- Study its C++ batch scheduler; implement the best Step 2 policy there, deciding per step.
- Compare the gateway version with the in-engine version, and against NVIDIA Dynamo's priority
  scheduling.
- **Deliverable:** answers RQ3; candidate upstream issue or pull request.

### Step 5 — Kernel for cheap chunked prefill (Triton → CUDA C++, Nsight Compute)

- Measure the fixed cost per prefill chunk and the cost of mixed prefill/decode batches.
- Write an attention kernel for those mixed batches in Triton; profile with Nsight Compute; move hot
  paths to CUDA C++ if it pays off.
- Integrate as an attention backend; rerun the scheduler with smaller chunks.
- **Deliverable:** kernel benchmark plus the end-to-end SLO gain (answers RQ4). The project's results
  stand without this step; it is the stretch goal.

### Step 6 — Results and publication

- Final experiments with repeated runs; graphs; reproducible scripts (Docker).
- README results, blog post, arXiv preprint, then an ML-systems workshop submission.
- Upstream contributions to TensorRT-LLM / Dynamo / vLLM where the results support them.

## 4. Tools

| Area | Tools |
| --- | --- |
| Environment | WSL2 (Ubuntu), NVIDIA driver + CUDA, uv, Docker |
| Engines | vLLM, TensorRT-LLM, NVIDIA Dynamo (baseline) |
| Models | Llama-3.1-8B-Instruct or Qwen2.5-7B-Instruct (Hugging Face); smaller models for quick tests |
| Gateway | Python 3.12, FastAPI, Uvicorn, asyncio, httpx, Pydantic, YAML |
| Engine work | C++, CMake, TensorRT-LLM batch scheduler |
| Kernels | Triton, CUDA C++, Nsight Compute |
| Measurement | Custom load generator, ShareGPT, NVML / DCGM, Nsight Systems, pandas, matplotlib, scikit-learn |
| Observability | Prometheus, Grafana |
| Quality | Git, GitHub Actions, pytest, ruff |
| Paper | LaTeX (Overleaf), Zotero |

## 5. Risks

| Risk | Plan |
| --- | --- |
| RTX 5090 (Blackwell) or WSL2 support issues in vLLM / TensorRT-LLM | Use recent releases and NVIDIA's containers; fall back to native Linux if needed |
| TensorRT-LLM's scheduler is hard to modify | Keep the gateway results as the main result; document what was learned |
| The kernel does not beat the engine's existing kernels | Narrow the goal to the small mixed batches the scheduler needs; Step 5 is optional |
| Laptop thermal throttling skews results | Record clocks and temperature, fix power mode, balance run order, repeat rounds |
| Overclaiming | Cite the papers whose ideas are implemented; report negative results |

## 6. Related work (starting list)

- JITServe: SLO-aware LLM Serving with Imprecise Request Information (NSDI 2026) — https://www.usenix.org/node/316749
- FlowPrefill: preemption decoupled from prefill granularity — https://arxiv.org/abs/2602.16603
- Beyond Greedy Chunking: SLO-Aware Sliding-Window Scheduling — https://arxiv.org/abs/2606.05933
- SLOs-Serve: Optimized Serving of Multi-SLO LLMs — https://arxiv.org/abs/2504.08784
- FairBatching: Fairness-Aware Batch Formation for LLM Inference — https://arxiv.org/abs/2510.14392
- Tempo: Application-aware LLM Serving with Mixed SLO Requirements — https://arxiv.org/abs/2504.20068
- SLO-Aware Scheduling for Large Language Model Inferences — https://arxiv.org/abs/2504.14966
- NVIDIA Dynamo, priority scheduling — https://docs.nvidia.com/dynamo/agents/priority-scheduling
- Background to read: Orca (continuous batching, OSDI 2022), vLLM / PagedAttention (SOSP 2023),
  Sarathi-Serve (chunked prefill, OSDI 2024), DistServe (prefill/decode disaggregation, OSDI 2024).
