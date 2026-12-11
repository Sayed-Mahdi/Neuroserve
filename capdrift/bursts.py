"""Randomized prefill bursts: does admitting prefill work make the GPU's memory clock drop?

LOG L023 found that switches to the slow memory state (P4, 9001 MHz; decode ~19 %
slower) followed prefill-heavy seconds far more often than random moments, but in
those runs the prefill-heavy phases came late and together: association, not cause.
This tool runs the intervention instead. While a steady background load runs, it
sends prefill-only requests to the vLLM server at random times; each event's *arm*
is drawn at random:

  sham      nothing is sent (the control: same timing, no prefill);
  burst     n requests of L tokens sent at once, so vLLM prefills them back to
            back in full chunks;
  paced     the same tokens as a burst, as smaller requests spaced in time: the
            prevention arm. If paced work triggers fewer switches than the same
            work as a burst, the scheduler can avoid the slowdown by shaping when
            it admits prefill, not only by predicting it.

Arms are given as NAME:NxL[@GAP] items, e.g.
  "sham:0x0,tiny16:1x16,b512:1x512,b2k:1x2000,b8k:1x8000,paced8k:8x1000@0.5"
(tiny16 is a request with almost no prefill: it separates request handling from
GPU prefill work)
(n requests of L prompt tokens, GAP seconds between them; 0x0 sends nothing).

Each request is a /v1/completions call with max_tokens 1 and a prompt of random
token ids, so it is pure prefill of exactly L tokens with no prefix-cache hits.
Event times are random (exponential gaps above a minimum) and the arms are
assigned by a seeded shuffle of balanced blocks, so every arm sees the same mix of
temperatures, times and background states. The schedule and every request (send
and finish times, status, tokens) go to the JSONL log for `capdrift-causal`."""

from __future__ import annotations

import argparse
import json
import random
import re
import signal
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass(frozen=True)
class Arm:
    name: str
    n: int  # requests
    tokens: int  # prompt tokens per request
    gap_s: float = 0.0  # between requests

    @property
    def total_tokens(self) -> int:
        return self.n * self.tokens


ARM_RE = re.compile(r"^(\w+):(\d+)x(\d+)(?:@([\d.]+))?$")


def parse_arms(spec: str) -> list[Arm]:
    arms = []
    for item in spec.split(","):
        m = ARM_RE.match(item.strip())
        if not m:
            raise ValueError(f"bad arm {item!r}: expected NAME:NxL[@GAP]")
        arms.append(Arm(m[1], int(m[2]), int(m[3]), float(m[4] or 0.0)))
    if len({a.name for a in arms}) != len(arms):
        raise ValueError("arm names must be unique")
    return arms


def schedule(arms: list[Arm], duration_s: float, mean_gap_s: float, min_gap_s: float,
             offset_s: float, seed: int) -> list[tuple[float, str]]:  # fmt: skip
    """(time from start, arm name) for each event. Gaps: min_gap + Exp(mean_gap - min_gap).
    Arms: balanced blocks (each arm once per block) in random order."""
    rng = random.Random(seed)
    times, t = [], offset_s
    while True:
        t += min_gap_s + rng.expovariate(1.0 / max(mean_gap_s - min_gap_s, 1e-9))
        if t >= duration_s:
            break
        times.append(t)
    names: list[str] = []
    while len(names) < len(times):
        block = [a.name for a in arms]
        rng.shuffle(block)
        names += block
    return list(zip(times, names[: len(times)], strict=True))


def _post(url: str, body: dict, timeout_s: float) -> tuple[int, dict | str]:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")[:500]
    except Exception as e:  # noqa: BLE001
        return -1, repr(e)[:500]


def run(arms: list[Arm], events: list[tuple[float, str]], url: str, model: str, duration_s: float,
        vocab: tuple[int, int], seed: int, log, timeout_s: float = 120.0) -> None:  # fmt: skip
    by_name = {a.name: a for a in arms}
    rng = random.Random(seed + 1)
    lock = threading.Lock()
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())

    def send(ev: int, j: int, prompt: list[int]) -> None:
        t_send = time.time()
        status, resp = _post(f"{url}/v1/completions", {"model": model, "prompt": prompt, "max_tokens": 1,
                                                        "temperature": 0.0}, timeout_s)  # fmt: skip
        rec = {"type": "request", "event": ev, "j": j, "t_send": t_send, "t_done": time.time(), "status": status,
               "tokens_sent": len(prompt)}  # fmt: skip
        if isinstance(resp, dict):
            rec["prompt_tokens"] = (resp.get("usage") or {}).get("prompt_tokens")
        else:
            rec["error"] = resp
        with lock:
            log(rec)

    def fire(ev: int, arm: Arm, prompts: list[list[int]]) -> None:
        for j, p in enumerate(prompts):
            if stop.is_set():
                return
            threading.Thread(target=send, args=(ev, j, p), daemon=True).start()
            if arm.gap_s and j < len(prompts) - 1:
                time.sleep(arm.gap_s)

    t0 = time.monotonic()
    threads = []
    for ev, (t_ev, name) in enumerate(events):
        arm = by_name[name]
        # prompts are drawn before the event so that drawing them does not delay it
        prompts = [[rng.randrange(*vocab) for _ in range(arm.tokens)] for _ in range(arm.n)]
        while not stop.is_set() and (wait := t_ev - (time.monotonic() - t0)) > 0:
            time.sleep(min(wait, 0.05))
        if stop.is_set():
            break
        with lock:
            log({"type": "event", "event": ev, "arm": name, "t_sched_s": t_ev, "t_wall": time.time(),
                 "n": arm.n, "tokens": arm.tokens, "gap_s": arm.gap_s})  # fmt: skip
        th = threading.Thread(target=fire, args=(ev, arm, prompts), daemon=True)
        th.start()
        threads.append(th)
    while not stop.is_set() and time.monotonic() - t0 < duration_s:
        time.sleep(0.2)
    for th in threads:
        th.join(timeout=1.0)
    with lock:
        log({"type": "end", "t_wall": time.time(), "stopped_early": stop.is_set()})


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="capdrift-bursts", description=__doc__.splitlines()[0])
    p.add_argument("--out", required=True, help="JSONL log of the schedule and every request")
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--model", required=True)
    p.add_argument("--duration-s", type=float, required=True)
    p.add_argument("--arms", default="sham:0x0,tiny16:1x16,b512:1x512,b2k:1x2000,b8k:1x8000,paced8k:8x1000@0.5")
    p.add_argument("--mean-gap-s", type=float, default=15.0)
    p.add_argument("--min-gap-s", type=float, default=8.0)
    p.add_argument("--offset-s", type=float, default=60.0, help="no event before this (warm-up)")
    p.add_argument("--vocab-lo", type=int, default=1000)
    p.add_argument("--vocab-hi", type=int, default=100000, help="token ids are drawn from [lo, hi)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--dry-run", action="store_true", help="write the schedule only")
    a = p.parse_args(argv)
    arms = parse_arms(a.arms)
    events = schedule(arms, a.duration_s, a.mean_gap_s, a.min_gap_s, a.offset_s, a.seed)
    with open(a.out, "w", buffering=1) as f:

        def log(rec: dict) -> None:
            f.write(json.dumps(rec) + "\n")

        log({"type": "header", "t_wall_start": time.time(), "args": vars(a),
             "arms": [vars(x) for x in arms], "schedule": events})  # fmt: skip
        if not a.dry_run:
            run(arms, events, a.url.rstrip("/"), a.model, a.duration_s, (a.vocab_lo, a.vocab_hi), a.seed, log)


if __name__ == "__main__":
    main()
