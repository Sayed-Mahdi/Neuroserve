"""capdrift.bursts: arm parsing, randomized schedule, and requests against a stub server."""

import json
import threading
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from capdrift.bursts import Arm, parse_arms, run, schedule


def test_parse_arms():
    arms = parse_arms("sham:0x0, burst8k:1x8000,paced8k:8x1000@0.5")
    assert arms == [Arm("sham", 0, 0), Arm("burst8k", 1, 8000), Arm("paced8k", 8, 1000, 0.5)]
    assert arms[2].total_tokens == arms[1].total_tokens == 8000
    with pytest.raises(ValueError):
        parse_arms("burst:8000")
    with pytest.raises(ValueError):
        parse_arms("a:1x10,a:2x10")


def test_schedule_is_random_balanced_and_spaced():
    arms = parse_arms("sham:0x0,b2:1x2000,b8:1x8000,p8:8x1000@0.5")
    ev = schedule(arms, 3600, mean_gap_s=15, min_gap_s=8, offset_s=60, seed=3)
    times = [t for t, _ in ev]
    assert times[0] >= 68 and times[-1] < 3600
    assert min(b - a for a, b in zip(times[:-1], times[1:], strict=True)) >= 8
    assert 180 < len(ev) < 290  # about (3600 - 60) / 15
    counts = Counter(name for _, name in ev)
    assert max(counts.values()) - min(counts.values()) <= 1  # balanced blocks
    assert ev == schedule(arms, 3600, 15, 8, 60, seed=3)  # reproducible from the seed
    assert ev != schedule(arms, 3600, 15, 8, 60, seed=4)


class _Stub(BaseHTTPRequestHandler):
    bodies: list = []

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Stub.bodies.append((self.path, body))
        out = json.dumps({"usage": {"prompt_tokens": len(body["prompt"]), "completion_tokens": 1}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


def test_run_sends_each_arm_as_specified():
    _Stub.bodies = []
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Stub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    arms = parse_arms("sham:0x0,burst:1x50,paced:3x10@0.02")
    events = [(0.05, "burst"), (0.15, "paced"), (0.3, "sham")]
    recs = []
    try:
        run(arms, events, f"http://127.0.0.1:{srv.server_address[1]}", "m", 0.8, (1000, 2000), 0, recs.append)
    finally:
        srv.shutdown()
    evs = [r for r in recs if r["type"] == "event"]
    reqs = [r for r in recs if r["type"] == "request"]
    assert [e["arm"] for e in evs] == ["burst", "paced", "sham"]
    assert sorted((r["event"], r["tokens_sent"]) for r in reqs) == [(0, 50), (1, 10), (1, 10), (1, 10)]
    assert all(r["status"] == 200 and r["prompt_tokens"] == r["tokens_sent"] for r in reqs)
    assert recs[-1]["type"] == "end"
    for path, body in _Stub.bodies:
        assert path == "/v1/completions" and body["max_tokens"] == 1 and body["model"] == "m"
        assert all(1000 <= x < 2000 for x in body["prompt"])
    paced = sorted(r["t_send"] for r in reqs if r["event"] == 1)
    assert paced[2] - paced[0] >= 0.035  # spaced by the gap
