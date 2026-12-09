# SLO Gateway (working name)

**Deadline-aware scheduling for LLM serving on a single GPU.**

When one GPU serves many users at once, today's engines treat requests first come, first served.
A live chat user can end up waiting behind a long document or a batch job, even though the batch job
could easily have waited. This project builds a gateway and engine-level scheduler that knows each
request's latency target (its *SLO*) and orders work so that as many targets as possible are met,
on the same hardware.

- **Problem, solution, research questions and step-by-step plan:** [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md)
- **Research direction, hypothesis and kill criteria:** [docs/RESEARCH_DIRECTION.md](docs/RESEARCH_DIRECTION.md)
- **Status:** research direction under review. Nothing is implemented yet; the first phase is a measurement study.

## Hardware

Development and experiments run on an NVIDIA GeForce RTX 5090 Laptop GPU (24 GB) under WSL2 (Ubuntu).
