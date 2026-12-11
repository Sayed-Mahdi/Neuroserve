"""A discrete-event model of vLLM V1 continuous batching (vLLM 0.35.0), for E1.

It replays recorded arrivals and a measured capacity trace, so that scheduling
policies, including the information oracle, can be compared on identical arrivals
and identical capacity (protocol §6). What is modelled, and the measurement behind
each choice (LOG L024):

Scheduler (FCFS, vLLM V1 with chunked prefill):
  * per step a token budget (2048: the default for this GPU class; the largest step
    in every run so far is exactly 2048 tokens) and a sequence limit (max_num_seqs);
  * running requests first, in admission order: a decode takes one token, a partly
    prefilled request takes the rest of its prompt up to the budget;
  * then waiting requests, in order, while budget, sequence limit and free KV blocks
    allow; the first request that does not fit stops admission (no skipping);
  * a running request that cannot get a KV block preempts the last running request
    (recompute: its KV is dropped and it returns to the front of the queue); no
    waiting request is admitted in a step that preempted;
  * KV cache in blocks of 64 tokens, the run's own block count (from vllm.log),
    with vLLM's prefix caching: a full block keeps its content after it is freed and
    is found again by a request with the same prefix until the block is reused;
    free blocks are reused least recently freed first, a request's blocks are freed
    tail first. This matters twice: AIPerf draws prompts from 100 sessions, so
    prompts repeat (up to 23 % of prefill tokens were cache hits), and a preempted
    request finds most of its own blocks again instead of recomputing them. Without
    it a long prompt preempted on a full cache was re-admitted and preempted again
    74 times in one phase (validation run 1, LOG L024).

Async scheduling (vLLM's one-step lookahead):
  * the batch for step k+1 is formed when step k starts, from the requests that
    have reached the engine by then. A request arriving while the GPU is busy
    starts after the current step *and* the next one; on an idle engine at once;
  * a request that stops at EOS is scheduled once more (the scheduler cannot know
    it has finished), a wasted slot; one that stops at max_tokens is not.
    Measured at concurrency 1: the TTFT left after the prefill step and the ack
    delay is 2.2-3.2 ms after a max_tokens finish and 18-26 ms (one decode step
    less the client's turnaround) after an EOS finish.

Step time: the reference cost model split into a memory-bound part, scaled by
s_dec(t), and a compute-bound part, scaled by s_pf(t):
    elapsed = s_dec(t) * (b0 + b_dr * decode_reqs + b_dkv * decode_kv)
            + s_pf(t)  * (b_pt * prefill_tokens + b_pkv / 2048 * sum(chunk * context))
              + one-off stalls replayed from the run
One scalar s(t) cannot represent both: under CPU load prefill slowed by 19.8 %
and decode by 1.8 % (L021). The context term is charged per chunk, as attention
work is chunk x context; at a 2048-token chunk it equals the reference model's
linear term. Measured: a 69-token chunk after 4061 tokens of context took
47.8 ms, while the linear term alone charges it 39.6 ms; with the per-chunk form,
chunks with context have the same ratio to the model as fresh ones (LOG L024).

Client (AIPerf): a request reaches the scheduler at its HTTP ack (vLLM answers
after tokenising and queueing it); the client sees a token `delta_out_ms` after
the step that produced it ends; TTFT and TPOT are computed as AIPerf computes
them, TPOT = (last - first) / (osl - 1).
"""

from __future__ import annotations

import math
from collections import OrderedDict, deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Protocol

import numpy as np

COST_TERMS = ("intercept", "prefill_tokens", "decode_reqs", "sum_decode_kv_tokens",
              "sum_prefill_kv_tokens")  # fmt: skip
ATTN_REF_CHUNK = 2048  # chunk size at which the per-chunk context term equals the linear one
STALL_EARLY_S = 0.25  # a replayed stall hits the first step starting this soon before it ...
STALL_LATE_S = 2.0  # ... or up to this long after it; later, it is dropped


@dataclass
class EngineConfig:
    kv_blocks: int
    block_size: int = 64
    max_num_seqs: int = 128
    token_budget: int = 2048
    async_scheduling: bool = True
    step_gap_ms: float = 0.0  # CPU time between GPU steps that async scheduling does not hide
    delta_out_ms: float = 2.5  # step end -> the client has the token


@dataclass
class Request:
    rid: int
    t_send: float  # the client sent it (s)
    t_arrive: float  # it reached the scheduler (s)
    prompt: int  # prompt tokens as vLLM counts them (chat template included)
    output: int  # tokens vLLM generates (EOS included)
    max_tokens: int  # what the scheduler knows; larger than `output` if it stops at EOS
    osl: int  # AIPerf's output token count, used in its TPOT
    phase: str = ""
    user: int = -1
    priority: float = 0.0
    prompt_id: object = None  # identical prompts share cached blocks; None: unique prompt
    # scheduler state
    computed: int = 0
    sampled: int = 0
    inflight: int = 0  # scheduled steps that will sample a token, output not yet processed
    blocks: list = field(default_factory=list)  # physical KV block ids
    cache_hit_tokens: int = 0
    preemptions: int = 0
    finished: bool = False
    rejected: bool = False
    t_admit: float = math.nan
    t_first: float = math.nan  # end of the step that sampled the first token
    t_done: float = math.nan  # end of the step that sampled the last token

    @property
    def known(self) -> int:
        """Tokens the scheduler can compute now: prompt, sampled and in-flight tokens."""
        return self.prompt + self.sampled + self.inflight

    def block_key(self, j: int, block_size: int) -> tuple:
        """Content of block j: shared with identical prompts while inside the prompt,
        private to this request once it holds generated tokens."""
        if self.prompt_id is not None and (j + 1) * block_size <= self.prompt:
            return ("p", self.prompt_id, j)
        return ("r", self.rid, j)


class KVCache:
    """vLLM's KV block pool with prefix caching.

    A block that is full has a content key and can be found by `find` while it is in
    use and, after it is freed, until it is reused. Free blocks are reused least
    recently freed first; `release` frees a request's blocks tail first, so the head
    of a prompt stays findable longest."""

    def __init__(self, n_blocks: int, block_size: int):
        self.n, self.bs = n_blocks, block_size
        self.ref = [0] * n_blocks
        self.content: list = [None] * n_blocks
        self.index: dict = {}  # content key -> block id
        self.free: OrderedDict = OrderedDict((b, None) for b in range(n_blocks))

    @property
    def num_free(self) -> int:
        return len(self.free)

    def find(self, keys: Iterable) -> list[int]:
        out = []
        for k in keys:
            b = self.index.get(k)
            if b is None:
                break
            out.append(b)
        return out

    def evictable(self, blocks: Iterable[int]) -> int:
        return sum(1 for b in blocks if self.ref[b] == 0)

    def take(self, blocks: Iterable[int]) -> None:
        for b in blocks:
            if self.ref[b] == 0:
                del self.free[b]
            self.ref[b] += 1

    def new(self, n: int) -> list[int]:
        out = []
        for _ in range(n):
            b, _ = self.free.popitem(last=False)
            k = self.content[b]
            if k is not None:  # its cached content is lost
                if self.index.get(k) == b:
                    del self.index[k]
                self.content[b] = None
            self.ref[b] = 1
            out.append(b)
        return out

    def seal(self, b: int, key: tuple) -> None:
        if self.content[b] is None and key not in self.index:
            self.content[b] = key
            self.index[key] = b

    def release(self, blocks: list[int]) -> None:
        for b in reversed(blocks):
            self.ref[b] -= 1
            if self.ref[b] == 0:
                self.free[b] = None


class Capacity:
    """Step time for a batch at time t: reference cost model times capacity factors,
    plus one-off stalls (t, excess_ms) replayed from the run. It keeps which stalls
    were used, so build a fresh one for every simulation."""

    def __init__(self, beta_ms: dict[str, float], t0: float = 0.0, bin_s: float = 1.0,
                 s_dec: Iterable[float] = (1.0,), s_pf: Iterable[float] | None = None,
                 stalls: Iterable[tuple[float, float]] = ()):  # fmt: skip
        b0, bpt, bdr, bdkv, bpkv = (float(beta_ms.get(k, 0.0)) for k in COST_TERMS)
        self.b0, self.b_pt, self.b_dr, self.b_dkv = b0, bpt, bdr, bdkv
        self.b_x = bpkv / ATTN_REF_CHUNK  # per (chunk token x context token)
        self.t0, self.bin_s = float(t0), float(bin_s)
        self.s_dec = np.asarray(list(s_dec), float)
        self.s_pf = self.s_dec.copy() if s_pf is None else np.asarray(list(s_pf), float)
        if len(self.s_pf) != len(self.s_dec) or not len(self.s_dec):
            raise ValueError("s_dec and s_pf must be non-empty and of equal length")
        # (time, excess ms, needs a prefill step): a stall seen on a prefill step is
        # replayed on a step with prefill, as it came from a new prefill shape
        self.stalls = sorted((float(x[0]), float(x[1]), bool(x[2]) if len(x) > 2 else False)
                             for x in stalls)  # fmt: skip
        self._k = 0
        self.stalls_used = 0

    def factors(self, t: float) -> tuple[float, float]:
        i = min(max(int((t - self.t0) // self.bin_s), 0), len(self.s_dec) - 1)
        return float(self.s_dec[i]), float(self.s_pf[i])

    def base_ms(self, pt: int, dr: int, dkv: int, pairs: int) -> tuple[float, float]:
        """Memory-bound and compute-bound parts at reference capacity; `pairs` is the
        sum over prefill chunks of chunk tokens x context tokens."""
        return self.b0 + self.b_dr * dr + self.b_dkv * dkv, self.b_pt * pt + self.b_x * pairs

    def step_ms(self, t: float, pt: int, dr: int, dkv: int, pairs: int) -> float:
        mem, cmp = self.base_ms(pt, dr, dkv, pairs)
        sd, sp = self.factors(t)
        el = sd * mem + sp * cmp
        while self._k < len(self.stalls) and self.stalls[self._k][0] < t - STALL_LATE_S:
            self._k += 1  # no suitable step near it: dropped
        if self._k < len(self.stalls):
            ts, excess, needs_prefill = self.stalls[self._k]
            if ts <= t + STALL_EARLY_S and (pt > 0 or not needs_prefill):
                el += excess
                self._k += 1
                self.stalls_used += 1
        return el


class Source(Protocol):
    """Where requests come from: a recorded open-loop trace or closed-loop users."""

    def next_time(self) -> float: ...

    def pop_until(self, t: float) -> list[Request]: ...

    def on_finish(self, r: Request, t_client: float) -> None: ...


@dataclass
class Step:
    t_start: float
    elapsed_ms: float
    entries: list[tuple[Request, int, int, bool]]  # (request, tokens, computed before, samples)
    prefill_tokens: int = 0
    decode_reqs: int = 0
    decode_kv: int = 0
    prefill_pairs: int = 0  # sum over prefill chunks of chunk tokens x context tokens

    @property
    def t_end(self) -> float:
        return self.t_start + self.elapsed_ms / 1000.0


@dataclass
class Engine:
    """vLLM V1 engine model. Policy hooks (all optional; none = stock vLLM FCFS):
    - admit(r, t, engine) -> bool, when a request reaches the engine (False: rejected);
    - gate(r, t, engine, budget) -> "admit" | "wait" | "reject", for the request at the
      head of the waiting queue each time vLLM would try to schedule it;
    - observers: callables(step) run when a step's output is processed, i.e. what a
      real scheduler can measure (the step's duration), one step late under async
      scheduling."""

    cfg: EngineConfig
    capacity: Capacity
    admit: Callable[[Request, float, Engine], bool] | None = None
    gate: Callable[[Request, float, Engine, int], str] | None = None
    observers: list = field(default_factory=list)
    waiting: deque = field(default_factory=deque)
    running: list = field(default_factory=list)
    finished: list = field(default_factory=list)
    rejected: list = field(default_factory=list)
    step_log: list = field(default_factory=list)
    n_preemptions: int = 0

    def __post_init__(self) -> None:
        self.kv = KVCache(self.cfg.kv_blocks, self.cfg.block_size)
        self.t_now = -math.inf
        self.busy_until = -math.inf  # end of the step in flight
        self.source: Source | None = None
        self.forming: list = []
        self.held = False

    def _reject(self, r: Request, t: float) -> None:
        r.rejected = True
        self.rejected.append(r)
        if self.source is not None:
            self.source.on_finish(r, t)

    # ---- KV blocks ----
    def _need(self, r: Request, n: int) -> int:
        return -(-(r.computed + n) // self.cfg.block_size) - len(r.blocks)

    def _release(self, r: Request) -> None:
        self.kv.release(r.blocks)
        r.blocks = []

    def _preempt(self, r: Request) -> None:
        self._release(r)
        r.computed = 0
        r.preemptions += 1
        self.n_preemptions += 1
        self.waiting.appendleft(r)

    def _take(self, r: Request, n: int, batch: list) -> None:
        bs = self.cfg.block_size
        need = self._need(r, n)
        if need > 0:
            r.blocks += self.kv.new(need)
        before = r.computed
        r.computed += n
        for j in range(before // bs, r.computed // bs):  # blocks that became full
            self.kv.seal(r.blocks[j], r.block_key(j, bs))
        samples = r.computed >= r.known  # reached the end of what is known: samples a token
        if samples:
            r.inflight += 1
        batch.append((r, n, before, samples))

    def prefix_hit(self, r: Request) -> int:
        """Tokens of r that the prefix cache would supply if it were admitted now."""
        bs = self.cfg.block_size
        found = self.kv.find(r.block_key(j, bs) for j in range(r.known // bs))
        return min(len(found) * bs, r.known - 1) // bs * bs

    def _admit_waiting(self, r: Request, budget: int) -> int | None:
        """Prefix-cache lookup and allocation for a waiting request (vLLM: computed
        blocks, then allocate_slots). Returns the tokens to schedule, or None."""
        bs = self.cfg.block_size
        known = r.known
        found = self.kv.find(r.block_key(j, bs) for j in range(known // bs))
        hit = min(len(found) * bs, known - 1)  # the last token is always computed
        found = found[: hit // bs]
        hit = len(found) * bs
        n = min(known - hit, budget)
        need = -(-(hit + n) // bs) - len(found)
        if need + self.kv.evictable(found) > self.kv.num_free:
            return None
        self.kv.take(found)
        r.blocks = list(found)
        r.computed = hit
        r.cache_hit_tokens += hit
        return n

    # ---- one scheduling decision (vLLM V1 Scheduler.schedule, FCFS) ----
    def schedule(self, t: float) -> list[tuple[Request, int, int, bool]]:
        budget = self.cfg.token_budget
        batch: list = []
        self.forming = batch  # the batch being formed, for the gate
        self.held = False  # the gate held the head of the queue back
        preempted = False
        i = 0
        while i < len(self.running) and budget > 0:
            r = self.running[i]
            if r.sampled + r.inflight >= r.max_tokens:  # length stop already in flight
                i += 1
                continue
            n = min(r.known - r.computed, budget)
            if n <= 0:
                i += 1
                continue
            evicted_self = False
            while self._need(r, n) > self.kv.num_free:
                victim = self.running.pop()  # the last running request, never one already taken
                self._preempt(victim)
                preempted = True
                if victim is r:
                    evicted_self = True
                    break
            if evicted_self:
                break
            self._take(r, n, batch)
            budget -= n
            i += 1
        if not preempted:
            while self.waiting and budget > 0 and len(self.running) < self.cfg.max_num_seqs:
                r = self.waiting[0]
                if self.gate is not None and r.sampled == 0:  # a preempted request goes back in
                    d = self.gate(r, t, self, budget)
                    if d == "reject":
                        self.waiting.popleft()
                        self._reject(r, t)
                        continue
                    if d == "wait":
                        self.held = True
                        break
                n = self._admit_waiting(r, budget)
                if n is None:
                    break
                self.waiting.popleft()
                self.running.append(r)
                if math.isnan(r.t_admit):
                    r.t_admit = t
                self._take(r, n, batch)
                budget -= n
        return batch

    def _launch(self, batch: list, t: float) -> Step:
        pt = dr = dkv = pairs = 0
        for r, n, before, _ in batch:
            if n == 1 and before >= r.prompt:
                dr += 1
                dkv += before
            else:
                pt += n
                pairs += n * before
        el = self.capacity.step_ms(t, pt, dr, dkv, pairs) + self.cfg.step_gap_ms
        st = Step(t, el, batch, pt, dr, dkv, pairs)
        self.busy_until = st.t_end
        self.step_log.append((t, el, pt, dr, dkv, pairs, len(self.running), len(self.waiting),
                              self.cfg.kv_blocks - self.kv.num_free))  # fmt: skip
        return st

    def _complete(self, st: Step, source: Source) -> None:
        t = st.t_end
        for r, _, _, samples in st.entries:
            if not samples or r.finished:
                continue  # partial prefill chunk, or a wasted slot after an EOS stop
            r.inflight -= 1
            r.sampled += 1
            if r.sampled == 1:
                r.t_first = t
            if r.sampled >= r.output:
                r.finished = True
                r.t_done = t
                self._release(r)
                if r in self.running:
                    self.running.remove(r)
                elif r in self.waiting:  # preempted with its last token in flight
                    self.waiting.remove(r)
                self.finished.append(r)
                source.on_finish(r, t + self.cfg.delta_out_ms / 1000.0)
        for ob in self.observers:
            ob(st)

    def _accept(self, source: Source, t: float) -> None:
        for r in source.pop_until(t):
            if self.admit is None or self.admit(r, t, self):
                self.waiting.append(r)
            else:
                self._reject(r, r.t_arrive)

    def run(self, source: Source, max_steps: int = 50_000_000) -> Engine:
        """Serve `source` until it is exhausted and the engine is empty. Calling it again
        with another source continues with the same KV cache (phases back to back)."""
        self.source = source
        t = source.next_time()
        if not math.isfinite(t):
            return self
        t = max(t, self.t_now)
        cur: Step | None = None
        nxt: list = []
        for _ in range(max_steps):
            if cur is None:
                self._accept(source, t)
                batch = self.schedule(t)
                if not batch:
                    if self.running:
                        continue  # this call only preempted; the next one schedules
                    if self.waiting and not self.held:  # cannot fit even in an empty cache
                        self._reject(self.waiting.popleft(), t)
                        continue
                    ta = source.next_time()
                    if not math.isfinite(ta):
                        while self.waiting:  # held back by the gate on an idle engine, for good
                            self._reject(self.waiting.popleft(), t)
                        self.t_now = t
                        break
                    t = max(t, ta)
                    continue
                cur = self._launch(batch, t)
                nxt = self.schedule(t) if self.cfg.async_scheduling else []
            t = cur.t_end
            self._complete(cur, source)
            self._accept(source, t)
            if self.cfg.async_scheduling and nxt:
                cur = self._launch(nxt, t)
                nxt = self.schedule(t)
            else:
                cur = None
        else:
            raise RuntimeError("simulation did not finish within max_steps")
        return self


# ---------- sources ----------


class OpenLoop:
    """Requests arrive at recorded times, whatever the engine does."""

    def __init__(self, requests: list[Request]):
        self.q = deque(sorted(requests, key=lambda r: r.t_arrive))

    def next_time(self) -> float:
        return self.q[0].t_arrive if self.q else math.inf

    def pop_until(self, t: float) -> list[Request]:
        out = []
        while self.q and self.q[0].t_arrive <= t:
            out.append(self.q.popleft())
        return out

    def on_finish(self, r: Request, t_client: float) -> None:
        pass


class ClosedLoop:
    """N users, each sending its next request a turnaround after the previous one ends
    (AIPerf --concurrency). Sends stop at `t_stop` (AIPerf --benchmark-duration).

    `make(k, t_send)` builds the k-th request sent; in a replay it carries the k-th
    recorded request's sizes and ack delay."""

    def __init__(self, first_sends: list[float], make: Callable[[int, float], Request],
                 turnaround_s: float, t_stop: float):  # fmt: skip
        self.make, self.turnaround, self.t_stop = make, turnaround_s, t_stop
        self.k = 0
        self.pending: list[Request] = []
        for u, ts in enumerate(sorted(first_sends)):
            self._send(u, ts)

    def _send(self, user: int, ts: float) -> None:
        if ts > self.t_stop:
            return
        r = self.make(self.k, ts)
        r.user = user
        self.k += 1
        self.pending.append(r)
        self.pending.sort(key=lambda x: x.t_arrive)

    def next_time(self) -> float:
        return self.pending[0].t_arrive if self.pending else math.inf

    def pop_until(self, t: float) -> list[Request]:
        out = []
        while self.pending and self.pending[0].t_arrive <= t:
            out.append(self.pending.pop(0))
        return out

    def on_finish(self, r: Request, t_client: float) -> None:
        self._send(r.user, t_client + self.turnaround)


# ---------- per-request results ----------


def request_rows(reqs: Iterable[Request], delta_out_ms: float) -> list[dict]:
    rows = []
    for r in reqs:
        first = r.t_first + delta_out_ms / 1000.0
        done = r.t_done + delta_out_ms / 1000.0
        ok = r.finished and not r.rejected
        rows.append({
            "rid": r.rid, "phase": r.phase, "user": r.user, "t_send": r.t_send,
            "t_arrive": r.t_arrive, "prompt": r.prompt, "output": r.output, "osl": r.osl,
            "rejected": r.rejected, "preemptions": r.preemptions, "cache_hit_tokens": r.cache_hit_tokens,
            "queue_ms": (r.t_admit - r.t_arrive) * 1000.0,
            "ttft_ms": (first - r.t_send) * 1000.0 if ok else math.nan,
            "latency_ms": (done - r.t_send) * 1000.0 if ok else math.nan,
            "tpot_ms": ((done - first) * 1000.0 / (r.osl - 1)) if ok and r.osl > 1 else math.nan,
        })  # fmt: skip
    return rows
