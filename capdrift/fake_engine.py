"""A fake OpenAI-compatible engine with a known, time-varying capacity.

Used to test the whole pipeline (runner -> AIPerf -> analysis) on a machine
without a GPU, and to check that the analysis recovers a capacity trace that we
planted on purpose. It is a test fixture, not a model of vLLM.

It runs a step loop like a continuous-batching engine: each step serves every
running request one token, plus up to `chunk` prefill tokens. A step takes

    (base_ms + per_seq_ms * batch + per_prefill_tok_ms * prefill_tokens) * slowdown(t)

where `slowdown(t)` follows a planted schedule. It writes the same step-log
format as `capdrift.vllm_steplog`, and a telemetry file in which `sm_clock_mhz`
falls `lead_s` seconds *before* each slowdown starts, so the lead/lag analysis
has a known answer.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import time
import uuid
from dataclasses import dataclass, field

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse


@dataclass
class Params:
    base_ms: float = 8.0
    per_seq_ms: float = 0.25
    per_prefill_tok_ms: float = 0.02
    chunk: int = 2048
    max_seqs: int = 64
    period_s: float = 40.0
    slow_s: float = 15.0
    slow_factor: float = 1.5
    lead_s: float = 3.0
    offset_s: float = 10.0


def slowdown(t: float, p: Params) -> float:
    if t < p.offset_s:
        return 1.0
    return p.slow_factor if (t - p.offset_s) % p.period_s < p.slow_s else 1.0


def planted_clock(t: float, p: Params, max_mhz: float = 2500.0) -> float:
    """Clock that drops `lead_s` before the slowdown and recovers with it."""
    return max_mhz / slowdown(t + p.lead_s, p)


@dataclass
class Seq:
    prompt_tokens: int
    max_tokens: int
    queue: asyncio.Queue
    prefilled: int = 0
    generated: int = 0
    done: bool = False


@dataclass
class Engine:
    p: Params
    waiting: list = field(default_factory=list)
    running: list = field(default_factory=list)
    t0: float = field(default_factory=time.monotonic)
    it: int = 0

    async def loop(self, steplog, telem):
        while True:
            if not self.waiting and not self.running:
                await asyncio.sleep(0.002)
                continue
            budget = self.p.chunk
            prefill_tokens = prefill_reqs = 0
            while self.waiting and len(self.running) < self.p.max_seqs and budget > 0:
                s = self.waiting[0]
                take = min(budget, s.prompt_tokens - s.prefilled)
                s.prefilled += take
                budget -= take
                prefill_tokens += take
                prefill_reqs += 1
                if s.prefilled >= s.prompt_tokens:
                    self.running.append(self.waiting.pop(0))
                else:
                    break
            decode = [s for s in self.running if s.generated > 0 or s.prefilled >= s.prompt_tokens]
            t = time.monotonic() - self.t0
            ms = (
                self.p.base_ms
                + self.p.per_seq_ms * len(decode)
                + self.p.per_prefill_tok_ms * prefill_tokens
            ) * slowdown(t, self.p)
            await asyncio.sleep(ms / 1000)
            for s in decode:
                s.generated += 1
                await s.queue.put("tok")
                if s.generated >= s.max_tokens:
                    s.done = True
                    await s.queue.put(None)
            self.running = [s for s in self.running if not s.done]
            row = {
                "t_wall": time.time(),
                "t_mono": time.monotonic(),
                "iter": self.it,
                "elapsed_ms": ms,
                "prefill_reqs": prefill_reqs,
                "prefill_tokens": prefill_tokens,
                "decode_reqs": len(decode),
                "decode_tokens": len(decode),
                "num_running_reqs": len(self.running),
                "num_waiting_reqs": len(self.waiting),
                "num_preempted_reqs": 0,
                "kv_cache_usage": min(1.0, len(self.running) / self.p.max_seqs),
                "engine": 0,
                "planted_slowdown": slowdown(t, self.p),  # test-only ground truth
            }
            self.it += 1
            if steplog:
                steplog.write(json.dumps(row) + "\n")
            if telem:
                telem.write(
                    json.dumps(
                        {
                            "type": "sample",
                            "t_wall": time.time(),
                            "t_mono": time.monotonic(),
                            "sm_clock_mhz": planted_clock(t, self.p),
                            "power_w": 80.0 / slowdown(t, self.p),
                            "temp_c": 70.0,
                            "throttle": [],
                        }
                    )
                    + "\n"
                )


def make_app(p: Params) -> FastAPI:
    app = FastAPI()
    eng = Engine(p)
    steplog_path = os.environ.get("CAPDRIFT_STEPLOG")
    telem_path = os.environ.get("CAPDRIFT_FAKE_TELEMETRY")

    @app.on_event("startup")
    async def _start():
        steplog = open(steplog_path, "a", buffering=1) if steplog_path else None
        telem = open(telem_path, "a", buffering=1) if telem_path else None
        if telem:
            telem.write(json.dumps({"type": "header", "name": "fake", "interval_s": None}) + "\n")
        asyncio.get_event_loop().create_task(eng.loop(steplog, telem))

    @app.get("/health")
    async def health():
        return PlainTextResponse("ok")

    @app.get("/v1/models")
    async def models():
        return {"object": "list", "data": [{"id": "fake", "object": "model"}]}

    @app.get("/metrics")
    async def metrics():
        return PlainTextResponse(
            f"vllm:num_requests_running {len(eng.running)}\n"
            f"vllm:num_requests_waiting {len(eng.waiting)}\n"
        )

    @app.post("/v1/chat/completions")
    async def chat(req: Request):
        body = await req.json()
        text = " ".join(m.get("content", "") if isinstance(m.get("content"), str) else ""
                        for m in body.get("messages", []))  # fmt: skip
        prompt_tokens = max(1, len(text.split()))
        max_tokens = int(body.get("max_completion_tokens") or body.get("max_tokens") or 64)
        seq = Seq(prompt_tokens, max_tokens, asyncio.Queue())
        eng.waiting.append(seq)
        rid = f"chatcmpl-{uuid.uuid4().hex[:12]}"
        model = body.get("model", "fake")

        def chunk(delta: dict, finish=None, usage=None) -> str:
            d = {
                "id": rid,
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": model,
                "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
            }
            if usage is not None:
                d["usage"] = usage
            return f"data: {json.dumps(d)}\n\n"

        if not body.get("stream"):
            n = 0
            while await seq.queue.get() is not None:
                n += 1
            return JSONResponse(
                {
                    "id": rid,
                    "object": "chat.completion",
                    "model": model,
                    "choices": [
                        {"index": 0, "message": {"role": "assistant", "content": "x " * n},
                         "finish_reason": "length"}
                    ],
                    "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": n,
                              "total_tokens": prompt_tokens + n},
                }
            )  # fmt: skip

        async def gen():
            n = 0
            yield chunk({"role": "assistant", "content": ""})
            while await seq.queue.get() is not None:
                n += 1
                yield chunk({"content": "x "})
            usage = {"prompt_tokens": prompt_tokens, "completion_tokens": n,
                     "total_tokens": prompt_tokens + n}  # fmt: skip
            yield chunk({}, finish="length", usage=usage)
            yield "data: [DONE]\n\n"

        return StreamingResponse(gen(), media_type="text/event-stream")

    @app.post("/v1/completions")
    async def completions(req: Request):
        """Non-streaming completions. The prompt may be text or a list of token ids
        (capdrift.bursts sends token ids)."""
        body = await req.json()
        prompt = body.get("prompt", "")
        prompt_tokens = max(1, len(prompt) if isinstance(prompt, list) else len(str(prompt).split()))
        seq = Seq(prompt_tokens, int(body.get("max_tokens") or 16), asyncio.Queue())
        eng.waiting.append(seq)
        n = 0
        while await seq.queue.get() is not None:
            n += 1
        return JSONResponse({"id": f"cmpl-{uuid.uuid4().hex[:12]}", "object": "text_completion",
                             "model": body.get("model", "fake"),
                             "choices": [{"index": 0, "text": "x " * n, "finish_reason": "length"}],
                             "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": n,
                                       "total_tokens": prompt_tokens + n}})  # fmt: skip

    return app


def main(argv: list[str] | None = None) -> None:
    import uvicorn

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8000)
    for k, v in Params().__dict__.items():
        ap.add_argument(f"--{k.replace('_', '-')}", type=type(v), default=v)
    a, _ = ap.parse_known_args(argv)  # ignore vLLM-only flags passed by the runner
    p = Params(**{k: getattr(a, k) for k in Params().__dict__})
    uvicorn.run(make_app(p), host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
