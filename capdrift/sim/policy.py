"""E1 scheduling policies for the simulator (protocol §6 and §7).

One SLO-aware admission policy, run with three kinds of capacity information. Only
the information differs between them, so the gap between them is the value of
knowing capacity:

  model     the calibrated cost model at reference capacity (s = 1), never corrected;
  reactive  the cost model corrected online by time-based EMAs of the step times it
            observes: one factor for the memory-bound part, one for the
            compute-bound part. This is the PackServe-style correction that
            RESEARCH_DIRECTION.md names as the baseline to beat. PackServe keeps one
            EMA per batch size; here the factors are shared by all batch shapes,
            which in the simulator is exact and learns faster;
  nowcast   the true factors at the moment of each decision, assumed to hold from
            then on: a perfect reactive estimator, without lag or noise;
  oracle    the true future factors s_dec(t), s_pf(t) that the simulator replays
            (the information oracle). It knows neither the one-off stalls nor
            future arrivals or output lengths.

reactive -> nowcast is what a better reactive estimator could gain;
nowcast -> oracle is what only a forecast of future capacity can gain.

vLLM's own FCFS scheduler (no policy) is the fourth reference.

The policy is consulted when vLLM would schedule the request at the head of the
waiting queue (FCFS order is kept):

  1. TTFT. Predict when the request's first token would reach the client if it were
     admitted now: the rest of this step, the queued prefill of running requests,
     then its own chunks. If that misses the TTFT target, reject it now. It is a
     failure either way, and serving it would delay everyone behind it.
  2. TPOT. Predict when each running request's last token would come with and
     without this request. Hold the request back if admitting it would make a
     running request miss a TPOT deadline that it would otherwise meet, or if its
     own decode steps would be too slow.
  3. KV (option `kv_reserve`). Hold the request back unless the cache can hold
     every admitted request at full length (prompt + max_tokens), so that admitted
     requests are never preempted.

A request held back is checked again at every step until it is admitted or its TTFT
target can no longer be met. On an idle engine there is nothing to wait for, so the
policy rejects instead of holding back. Targets are SLO x (1 - margin). Output
lengths are taken as max_tokens, which is all the scheduler knows."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from capdrift.sim.engine import Capacity, Engine, Request, Step


# ---------- capacity information ----------


class ModelCapacity:
    """Constant factors: the reference model (1, 1), or a fixed estimate."""

    name = "model"

    def __init__(self, s_dec: float = 1.0, s_pf: float = 1.0):
        self.sd, self.sp = float(s_dec), float(s_pf)

    def begin(self, t: float) -> None:
        """Called at each decision, at time t."""

    def batch(self, n_decode: int) -> None:
        """Called at each decision with the decode batch size the prediction is for."""

    def factors(self, t: float) -> tuple[float, float]:
        return self.sd, self.sp

    def step_ms(self, t: float, mem_ms: float, cmp_ms: float) -> float:
        return self.sd * mem_ms + self.sp * cmp_ms

    def adv_dec(self, t: float, mem_ms: float) -> float:
        """Time at which memory-bound work of `mem_ms` (at reference capacity),
        started at t, is done."""
        return t + self.sd * mem_ms / 1000.0

    def observe(self, st: Step) -> None:
        pass


class ReactiveCapacity(ModelCapacity):
    """EMA-corrected cost model. A step whose time is mostly memory-bound updates
    s_dec, others s_pf, each with a time constant of `tau_s`. A sample more than
    `outlier` times off the current estimate is ignored, unless three in a row are
    off in the same direction: a one-off stall should not move the estimate, but a
    large real change should."""

    name = "reactive"

    def __init__(self, beta_ms: dict[str, float], tau_s: float = 1.0, outlier: float = 2.5):
        super().__init__(1.0, 1.0)
        self.cost = Capacity(beta_ms)
        self.tau, self.outlier = float(tau_s), float(outlier)
        self.t_last = {"dec": -math.inf, "pf": -math.inf}
        self.n_off = {"dec": 0, "pf": 0}  # outliers in a row, in the direction of the last one
        self.off_up = {"dec": True, "pf": True}

    def _update(self, which: str, s: float, x: float, t: float) -> float:
        if not math.isfinite(x) or x <= 0:
            return s
        if x > s * self.outlier or x < s / self.outlier:
            up = x > s
            self.n_off[which] = self.n_off[which] + 1 if up == self.off_up[which] else 1
            self.off_up[which] = up
            if self.n_off[which] < 3:
                return s
        self.n_off[which] = 0
        a = 1.0 - math.exp(-(t - self.t_last[which]) / self.tau)
        self.t_last[which] = t
        return s + a * (x - s)

    def observe(self, st: Step) -> None:
        mem, cmp = self.cost.base_ms(st.prefill_tokens, st.decode_reqs, st.decode_kv, st.prefill_pairs)
        el = st.elapsed_ms
        if cmp <= 0.25 * (mem + cmp):
            self.sd = self._update("dec", self.sd, (el - self.sp * cmp) / mem, st.t_end)
        else:
            self.sp = self._update("pf", self.sp, (el - self.sd * mem) / cmp, st.t_end)


class NowcastCapacity(ModelCapacity):
    """The true factors at decision time, held constant over the horizon."""

    name = "nowcast"

    def __init__(self, cap: Capacity):
        super().__init__(1.0, 1.0)
        self.cap = cap

    def begin(self, t: float) -> None:
        self.sd, self.sp = self.cap.factors(t)


class ScalarReactiveCapacity(ModelCapacity):
    """One EMA factor for the whole step (observed / modelled step time), applied to the
    memory-bound and compute-bound parts alike: the usual single-factor correction.
    Same time constant and outlier rule as ReactiveCapacity."""

    name = "reactive_scalar"

    def __init__(self, beta_ms: dict[str, float], tau_s: float = 1.0, outlier: float = 2.5):
        super().__init__(1.0, 1.0)
        self._two = ReactiveCapacity(beta_ms, tau_s, outlier)  # reuse its update rule
        self.cost = self._two.cost

    def observe(self, st: Step) -> None:
        mem, cmp = self.cost.base_ms(st.prefill_tokens, st.decode_reqs, st.decode_kv, st.prefill_pairs)
        s = self._two._update("dec", self.sd, st.elapsed_ms / (mem + cmp), st.t_end)
        self.sd = self.sp = s


class PackServeCapacity(ModelCapacity):
    """PackServe-style correction (arXiv 2609.33224, §5.3): one multiplicative EMA factor
    per decode batch-size segment (segments bounded by vLLM's CUDA-graph capture sizes),
    updated with weight 0.02 per pure-decode step from the measured-to-modelled ratio,
    ratios and factors clipped. It scales the decode (memory-bound) term only; prefill
    cost stays the profiled model's."""

    name = "packserve"
    CAPTURE = (1, 2, 4) + tuple(range(8, 513, 8))

    def __init__(self, beta_ms: dict[str, float], weight: float = 0.02,
                 clip_ratio: tuple[float, float] = (0.5, 2.0),
                 clip_factor: tuple[float, float] = (0.5, 2.0)):  # fmt: skip
        super().__init__(1.0, 1.0)
        self.cost = Capacity(beta_ms)
        self.w, self.cr, self.cf = weight, clip_ratio, clip_factor
        self.f = np.ones(len(self.CAPTURE))

    def _seg(self, n: int) -> int:
        return min(int(np.searchsorted(self.CAPTURE, max(n, 1))), len(self.CAPTURE) - 1)

    def batch(self, n_decode: int) -> None:
        self.sd = float(self.f[self._seg(n_decode)])

    def observe(self, st: Step) -> None:
        if st.prefill_tokens or not st.decode_reqs:
            return  # pure-decode steps only
        mem, _ = self.cost.base_ms(0, st.decode_reqs, st.decode_kv, 0)
        r = min(max(st.elapsed_ms / mem, self.cr[0]), self.cr[1])
        k = self._seg(st.decode_reqs)
        self.f[k] = min(max(self.f[k] + self.w * (r - self.f[k]), self.cf[0]), self.cf[1])


class _Integral:
    """W(t) = integral of 1/s(u) du for a piecewise-constant s in bins, and its
    inverse: the time at which a given amount of reference-capacity work is done."""

    def __init__(self, t0: float, bin_s: float, s: np.ndarray):
        self.t0, self.bs, self.s = float(t0), float(bin_s), np.asarray(s, float)
        self.W = np.concatenate([[0.0], np.cumsum(self.bs / self.s)])
        self.t_end = self.t0 + len(self.s) * self.bs

    def w_at(self, t: float) -> float:
        if t <= self.t0:
            return (t - self.t0) / self.s[0]
        if t >= self.t_end:
            return self.W[-1] + (t - self.t_end) / self.s[-1]
        k = int((t - self.t0) // self.bs)
        return self.W[k] + (t - self.t0 - k * self.bs) / self.s[k]

    def t_at(self, w: float) -> float:
        if w <= 0:
            return self.t0 + w * self.s[0]
        if w >= self.W[-1]:
            return self.t_end + (w - self.W[-1]) * self.s[-1]
        k = int(np.searchsorted(self.W, w, side="right")) - 1
        return self.t0 + k * self.bs + (w - self.W[k]) * self.s[k]


class OracleCapacity(ModelCapacity):
    """The capacity trace the simulator replays, known in advance (not its stalls)."""

    name = "oracle"

    def __init__(self, cap: Capacity):
        super().__init__(1.0, 1.0)
        self.cap = cap
        self.Wd = _Integral(cap.t0, cap.bin_s, cap.s_dec)

    def factors(self, t: float) -> tuple[float, float]:
        return self.cap.factors(t)

    def step_ms(self, t: float, mem_ms: float, cmp_ms: float) -> float:
        sd, sp = self.cap.factors(t)
        return sd * mem_ms + sp * cmp_ms

    def adv_dec(self, t: float, mem_ms: float) -> float:
        return self.Wd.t_at(self.Wd.w_at(t) + mem_ms / 1000.0)


# ---------- the policy ----------


@dataclass
class SLOPolicy:
    """SLO-aware admission (module docstring). `info` is ModelCapacity,
    ReactiveCapacity or OracleCapacity."""

    beta_ms: dict[str, float]
    ttft_ms: float
    tpot_ms: float
    info: ModelCapacity
    margin: float = 0.0
    kv_reserve: bool = False
    delta_out_ms: float = 2.5

    def __post_init__(self) -> None:
        self.cost = Capacity(self.beta_ms)
        self.ttft_target = self.ttft_ms * (1.0 - self.margin)
        self.tpot_target = self.tpot_ms * (1.0 - self.margin)
        self.decisions = {"admit": 0, "wait": 0, "reject_ttft": 0, "reject_tpot": 0, "reject_kv": 0}

    def attach(self, eng: Engine) -> Engine:
        eng.gate = self.gate
        eng.observers.append(self.info.observe)
        return eng

    def _no(self, why: str, idle: bool) -> str:
        if idle:  # nothing running: no step will come to re-check it
            self.decisions[f"reject_{why}"] += 1
            return "reject"
        self.decisions["wait"] += 1
        return "wait"

    def gate(self, r: Request, t: float, eng: Engine, budget: int) -> str:
        info, c = self.info, self.cost
        info.begin(t)
        bs = eng.cfg.block_size
        t0 = max(t, eng.busy_until)  # the step being formed starts when the one in flight ends
        running = eng.running
        idle = not running

        # 3. KV reservation (cheap, so first)
        if self.kv_reserve:
            own = -(-(r.prompt + r.max_tokens) // bs)
            if own > eng.cfg.kv_blocks:
                self.decisions["reject_kv"] += 1
                return "reject"
            held = sum(-(-(q.prompt + q.max_tokens) // bs) for q in running)
            if held + own > eng.cfg.kv_blocks:
                return self._no("kv", idle)

        # 1. TTFT if admitted now
        pt1 = dr1 = dkv1 = pairs1 = 0
        for q, n, before, _ in eng.forming:
            if n == 1 and before >= q.prompt:
                dr1, dkv1 = dr1 + 1, dkv1 + before
            else:
                pt1, pairs1 = pt1 + n, pairs1 + n * before
        dec_kv, n_dec, queued, ctx_all = 0, 0, 0, 0
        for q in running:
            if q.computed >= q.prompt:
                n_dec += 1
                dec_kv += q.computed
                ctx_all += q.computed
            else:
                queued += q.prompt - q.computed
                ctx_all += q.prompt
        info.batch(len(running) + 1)
        hit = eng.prefix_hit(r)
        need = r.known - hit
        c1 = min(need, budget)
        mem, cmp = c.base_ms(pt1 + c1, dr1, dkv1, pairs1 + c1 * hit)
        tau = t0 + info.step_ms(t0, mem, cmp) / 1000.0
        done, left_q, n_pf = c1, queued, 1
        pairs_r = c1 * hit
        per_step = max(eng.cfg.token_budget - n_dec, 1)
        while done < need:
            take_q = min(left_q, per_step)
            left_q -= take_q
            ck = min(need - done, per_step - take_q)
            mem, cmp = c.base_ms(take_q + ck, n_dec, dec_kv, ck * (hit + done))
            tau += info.step_ms(tau, mem, cmp) / 1000.0
            pairs_r += ck * (hit + done)
            done += ck
            n_pf += 1
        t_first = tau
        if (t_first - r.t_send) * 1000.0 + self.delta_out_ms > self.ttft_target:
            self.decisions["reject_ttft"] += 1
            return "reject"

        # 2. TPOT: decode steps once everything running (and r) is decoding
        m0 = c.b0 + c.b_dr * len(running) + c.b_dkv * ctx_all
        m1 = m0 + c.b_dr + c.b_dkv * r.prompt
        if r.max_tokens > 1:
            t_last = info.adv_dec(t_first, (r.max_tokens - 1) * m1)
            if (t_last - t_first) * 1000.0 / (r.max_tokens - 1) > self.tpot_target:
                return self._no("tpot", idle)
        _, sp0 = info.factors(t0)
        cmp_q = c.b_pt * queued
        cmp_r = c.b_pt * need + c.b_x * pairs_r
        t_q = t0 + sp0 * cmp_q / 1000.0
        t_qr = t0 + sp0 * (cmp_q + cmp_r) / 1000.0
        for q in running:
            if q.sampled < 1 or q.max_tokens <= 1:
                continue  # no first token yet: covered by the decode-step check above
            rem = q.max_tokens - q.sampled - q.inflight + 1  # steps from t0, this one included
            if rem <= 0:
                continue
            deadline = q.t_first + (q.max_tokens - 1) * self.tpot_target / 1000.0
            without = info.adv_dec(t_q, rem * m0)
            if without > deadline:
                continue  # misses anyway
            k = min(n_pf, rem)
            with_r = info.adv_dec(t_qr, k * m0 + (rem - k) * m1)
            if with_r > deadline:
                return self._no("tpot", idle)
        self.decisions["admit"] += 1
        return "admit"
