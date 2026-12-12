# Randomized prefill bursts: causal analysis

Settings: {"runs": ["20261211T222252Z_e2_prefill_bursts_r1"], "pre_s": 1.0, "stable_s": 1.0, "events": 240}

Events by arm and memory state at t0:

| arm | fast | slow | unstable |
|---|---|---|---|
| b2k | 23 | 16 | 1 |
| b512 | 25 | 12 | 3 |
| b8k | 20 | 18 | 2 |
| paced8k | 23 | 14 | 3 |
| sham | 25 | 15 | 0 |
| tiny16 | 23 | 15 | 2 |

## Started fast at t0: switch to the slow state

Within 2 s:

| state0 | window_s | arm | tokens | n | switched | risk | ci_lo | ci_hi | median_delay_s | decode_ratio | risk_diff | fisher_p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 2 | sham | 0 | 25 | 0 | 0 | 0 | 0.133 | – | 1 | – | – |
| fast | 2 | tiny16 | 16 | 23 | 0 | 0 | -1.39e-17 | 0.143 | – | 1 | 0 | 1 |
| fast | 2 | b512 | 512 | 25 | 2 | 0.08 | 0.0222 | 0.25 | 0.522 | 1 | 0.08 | 0.49 |
| fast | 2 | b2k | 2000 | 23 | 9 | 0.391 | 0.222 | 0.592 | 0.641 | 1 | 0.391 | 0.000487 |
| fast | 2 | b8k | 8000 | 20 | 11 | 0.55 | 0.342 | 0.742 | 0.769 | 1 | 0.55 | 1.65e-05 |
| fast | 2 | paced8k | 8000 | 23 | 17 | 0.739 | 0.535 | 0.875 | 0.859 | 1 | 0.739 | 2.38e-08 |

Within 5 s:

| state0 | window_s | arm | tokens | n | switched | risk | ci_lo | ci_hi | median_delay_s | decode_ratio | risk_diff | fisher_p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 5 | sham | 0 | 25 | 0 | 0 | 0 | 0.133 | – | 1 | – | – |
| fast | 5 | tiny16 | 16 | 23 | 2 | 0.087 | 0.0242 | 0.268 | 3.78 | 1 | 0.087 | 0.224 |
| fast | 5 | b512 | 512 | 25 | 3 | 0.12 | 0.0417 | 0.3 | 0.546 | 1 | 0.12 | 0.235 |
| fast | 5 | b2k | 2000 | 23 | 9 | 0.391 | 0.222 | 0.592 | 0.641 | 1 | 0.391 | 0.000487 |
| fast | 5 | b8k | 8000 | 20 | 13 | 0.65 | 0.433 | 0.819 | 1.59 | 1 | 0.65 | 1.06e-06 |
| fast | 5 | paced8k | 8000 | 23 | 22 | 0.957 | 0.79 | 0.992 | 1.03 | 1 | 0.957 | 8.4e-13 |

Within 10 s:

| state0 | window_s | arm | tokens | n | switched | risk | ci_lo | ci_hi | median_delay_s | decode_ratio | risk_diff | fisher_p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fast | 10 | sham | 0 | 25 | 3 | 0.12 | 0.0417 | 0.3 | 6.58 | 1 | – | – |
| fast | 10 | tiny16 | 16 | 23 | 3 | 0.13 | 0.0454 | 0.321 | 4.29 | 1 | 0.0104 | 1 |
| fast | 10 | b512 | 512 | 25 | 3 | 0.12 | 0.0417 | 0.3 | 0.546 | 1 | 0 | 1 |
| fast | 10 | b2k | 2000 | 23 | 10 | 0.435 | 0.256 | 0.632 | 0.714 | 1 | 0.315 | 0.0224 |
| fast | 10 | b8k | 8000 | 20 | 13 | 0.65 | 0.433 | 0.819 | 1.59 | 1 | 0.53 | 0.000399 |
| fast | 10 | paced8k | 8000 | 23 | 22 | 0.957 | 0.79 | 0.992 | 1.03 | 1 | 0.837 | 1.74e-09 |

Cumulative incidence of the switch:

| arm | n | <= 0.5 s | <= 1 s | <= 2 s | <= 3 s | <= 5 s | <= 8 s |
|---|---|---|---|---|---|---|---|
| tiny16 | 23 | 0 | 0 | 0 | 0 | 0.087 | 0.087 |
| b8k | 20 | 0 | 0.3 | 0.55 | 0.65 | 0.65 | 0.65 |
| b512 | 25 | 0.04 | 0.08 | 0.08 | 0.08 | 0.12 | 0.12 |
| paced8k | 23 | 0.13 | 0.478 | 0.739 | 0.826 | 0.957 | 0.957 |
| b2k | 23 | 0.174 | 0.348 | 0.391 | 0.391 | 0.391 | 0.435 |
| sham | 25 | 0 | 0 | 0 | 0 | 0 | 0.08 |

Logistic, switch within 5 s ~ log(1 + tokens) + temperature (z): slope +0.950 ± 0.195 (p 1.1e-06), odds ratio per doubling 1.93; temperature -0.597 (p 0.012); n 139.

## Started slow at t0: switch to the fast state

Within 2 s:

| state0 | window_s | arm | tokens | n | switched | risk | ci_lo | ci_hi | median_delay_s | decode_ratio | risk_diff | fisher_p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| slow | 2 | sham | 0 | 15 | 2 | 0.133 | 0.0374 | 0.379 | 1.3 | 0.999 | – | – |
| slow | 2 | tiny16 | 16 | 15 | 1 | 0.0667 | 0.0119 | 0.298 | 0.0465 | 0.998 | -0.0667 | 1 |
| slow | 2 | b512 | 512 | 12 | 2 | 0.167 | 0.047 | 0.448 | 0.622 | 1 | 0.0333 | 1 |
| slow | 2 | b2k | 2000 | 16 | 1 | 0.0625 | 0.0111 | 0.283 | 1.73 | 1 | -0.0708 | 0.6 |
| slow | 2 | paced8k | 8000 | 14 | 0 | 0 | 0 | 0.215 | – | 0.998 | -0.133 | 0.483 |
| slow | 2 | b8k | 8000 | 18 | 6 | 0.333 | 0.163 | 0.563 | 1.32 | 1 | 0.2 | 0.242 |

Within 5 s:

| state0 | window_s | arm | tokens | n | switched | risk | ci_lo | ci_hi | median_delay_s | decode_ratio | risk_diff | fisher_p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| slow | 5 | sham | 0 | 15 | 2 | 0.133 | 0.0374 | 0.379 | 1.3 | 0.999 | – | – |
| slow | 5 | tiny16 | 16 | 15 | 3 | 0.2 | 0.0705 | 0.452 | 2.83 | 0.998 | 0.0667 | 1 |
| slow | 5 | b512 | 512 | 12 | 3 | 0.25 | 0.0889 | 0.532 | 1.18 | 1 | 0.117 | 0.628 |
| slow | 5 | b2k | 2000 | 16 | 1 | 0.0625 | 0.0111 | 0.283 | 1.73 | 1 | -0.0708 | 0.6 |
| slow | 5 | paced8k | 8000 | 14 | 2 | 0.143 | 0.0401 | 0.399 | 4.22 | 0.998 | 0.00952 | 1 |
| slow | 5 | b8k | 8000 | 18 | 11 | 0.611 | 0.386 | 0.797 | 1.92 | 1 | 0.478 | 0.011 |

Within 10 s:

| state0 | window_s | arm | tokens | n | switched | risk | ci_lo | ci_hi | median_delay_s | decode_ratio | risk_diff | fisher_p |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| slow | 10 | sham | 0 | 15 | 3 | 0.2 | 0.0705 | 0.452 | 1.99 | 0.999 | – | – |
| slow | 10 | tiny16 | 16 | 15 | 5 | 0.333 | 0.152 | 0.583 | 3.66 | 0.998 | 0.133 | 0.682 |
| slow | 10 | b512 | 512 | 12 | 4 | 0.333 | 0.138 | 0.609 | 2.26 | 1 | 0.133 | 0.662 |
| slow | 10 | b2k | 2000 | 16 | 4 | 0.25 | 0.102 | 0.495 | 7.31 | 1 | 0.05 | 1 |
| slow | 10 | paced8k | 8000 | 14 | 5 | 0.357 | 0.163 | 0.612 | 5.64 | 0.998 | 0.157 | 0.427 |
| slow | 10 | b8k | 8000 | 18 | 11 | 0.611 | 0.386 | 0.797 | 1.92 | 1 | 0.411 | 0.0329 |

Cumulative incidence of the switch:

| arm | n | <= 0.5 s | <= 1 s | <= 2 s | <= 3 s | <= 5 s | <= 8 s |
|---|---|---|---|---|---|---|---|
| paced8k | 14 | 0 | 0 | 0 | 0 | 0.143 | 0.357 |
| sham | 15 | 0 | 0.0667 | 0.133 | 0.133 | 0.133 | 0.133 |
| b2k | 16 | 0 | 0 | 0.0625 | 0.0625 | 0.0625 | 0.188 |
| b8k | 18 | 0 | 0 | 0.333 | 0.556 | 0.611 | 0.611 |
| tiny16 | 15 | 0.0667 | 0.0667 | 0.0667 | 0.133 | 0.2 | 0.267 |
| b512 | 12 | 0.0833 | 0.0833 | 0.167 | 0.167 | 0.25 | 0.25 |

Logistic, switch within 5 s ~ log(1 + tokens) + temperature (z): slope +0.138 ± 0.085 (p 0.1), odds ratio per doubling 1.10; temperature +0.027 (p 0.92); n 90.

## Prevention: paced against burst arms of the same tokens (started fast)

| paced | burst | tokens | risk_paced | risk_burst | risk_ratio | fisher_p | span_paced_s | span_burst_s | decode_ratio_paced | decode_ratio_burst |
|---|---|---|---|---|---|---|---|---|---|---|
| paced8k | b8k | 8000 | 0.957 | 0.65 | 1.47 | 0.0165 | 3.77 | 1.95 | 1 | 1 |

## Pre-registered criteria

| id | criterion | value | pass |
|---|---|---|---|
| C1 | b8k vs sham, fast at t0, switch within 5 s: risk difference >= 0.15 and Fisher p < 0.01 | RD +0.65, p 1.1e-06 (n 20 vs 25) | True |
| C1b | prefill, not request handling: b8k vs tiny16 risk difference >= 0.15, p < 0.01 | 13/20 vs 2/23, p 0.00025 | True |
| C2 | dose-response: risk non-decreasing from sham through burst sizes, and logistic slope on log(1 + tokens) > 0 with p < 0.05 | risks 0.00, 0.12, 0.39, 0.65; slope p 1.1e-06 | True |
| C3 | temporal precedence: median switch delay minus burst span <= 1 s | -0.36 s | True |
| C4 | consequence: background decode step time after the burst exceeds sham's by >= 5 % | -0.000 | False |
| P1 | prevention: paced risk <= 0.5 x burst risk of the same tokens, Fisher p < 0.05 | paced8k 0.96 vs b8k 0.65, p 0.017 | False |

