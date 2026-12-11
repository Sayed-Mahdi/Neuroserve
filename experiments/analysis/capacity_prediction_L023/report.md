# Capacity prediction across runs

Runs (each held out in turn): 20261211T011829Z_e0_calibration_r1, 20261211T013031Z_e0_calibration_r2, 20261211T014055Z_e0_calibration_r3, 20261211T020644Z_e0_cpu_coupling_r1

Slow/fast state ratio used by the state-aware predictors (pooled): 1.1869

## Horizon 1 s (pooled over held-out runs)

| predictor | MAE % | skill vs persistence % | switch_now | switch_future | edge_future | phase_edge | steady |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ema | 1.283 | 0.0 | 4.093 | 9.805 | 0.174 | 0.403 | 0.716 |
| persistence | 1.283 | 0.0 | 4.093 | 9.805 | 0.174 | 0.403 | 0.716 |
| state_nowcast | 1.599 | -24.6 | 4.713 | 14.803 | 0.174 | 0.403 | 0.842 |
| state_oracle (not causal) | 0.976 | 23.9 | 2.617 | 3.044 | 0.174 | 0.403 | 0.747 |
| state_share | 1.683 | -31.2 | 6.325 | 12.5 | 0.306 | 1.171 | 0.852 |
| telemetry_raw | 2.008 | -56.5 | 4.647 | 9.355 | 1.384 | 2.788 | 1.49 |
| telemetry_structured | 2.935 | -128.8 | 4.901 | 12.094 | 2.78 | 1.539 | 2.424 |

Share of time by regime: {'edge_future': 0.008, 'phase_edge': 0.002, 'steady': 0.872, 'switch_future': 0.03, 'switch_now': 0.088}

Share of persistence error by regime: {'edge_future': 0.001, 'phase_edge': 0.001, 'steady': 0.486, 'switch_future': 0.23, 'switch_now': 0.281}

Slowdowns of >= 10 % ahead: {"ema": {"slowdowns_ge_10pct": 30, "recall": 0.0, "precision_ge_5pct": null}, "persistence": {"slowdowns_ge_10pct": 30, "recall": 0.0, "precision_ge_5pct": null}, "state_nowcast": {"slowdowns_ge_10pct": 30, "recall": 0.167, "precision_ge_5pct": 0.212}, "state_oracle (not causal)": {"slowdowns_ge_10pct": 30, "recall": 0.833, "precision_ge_5pct": 0.491}, "state_share": {"slowdowns_ge_10pct": 30, "recall": 0.333, "precision_ge_5pct": 0.2}, "telemetry_raw": {"slowdowns_ge_10pct": 30, "recall": 0.133, "precision_ge_5pct": 0.308}, "telemetry_structured": {"slowdowns_ge_10pct": 30, "recall": 0.233, "precision_ge_5pct": 0.233}}

## Horizon 5 s (pooled over held-out runs)

| predictor | MAE % | skill vs persistence % | switch_now | switch_future | edge_future | phase_edge | steady |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ema | 2.118 | 2.1 | 4.97 | 9.845 | 0.79 | 1.288 | 0.599 |
| persistence | 2.163 | 0.0 | 5.068 | 10.164 | 0.821 | 1.127 | 0.594 |
| state_nowcast | 2.309 | -6.7 | 5.443 | 10.095 | 0.789 | 1.177 | 0.759 |
| state_oracle (not causal) | 0.947 | 56.2 | 1.954 | 2.394 | 0.821 | 1.177 | 0.602 |
| state_share | 2.193 | -1.4 | 5.476 | 9.313 | 0.77 | 1.683 | 0.728 |
| telemetry_raw | 2.77 | -28.1 | 4.328 | 7.28 | 2.109 | 10.139 | 1.848 |
| telemetry_structured | 3.666 | -69.5 | 5.042 | 7.273 | 3.283 | 8.344 | 2.913 |

Share of time by regime: {'edge_future': 0.037, 'phase_edge': 0.004, 'steady': 0.752, 'switch_future': 0.123, 'switch_now': 0.084}

Share of persistence error by regime: {'edge_future': 0.014, 'phase_edge': 0.002, 'steady': 0.206, 'switch_future': 0.58, 'switch_now': 0.198}

Slowdowns of >= 10 % ahead: {"ema": {"slowdowns_ge_10pct": 40, "recall": 0.0, "precision_ge_5pct": 0.091}, "persistence": {"slowdowns_ge_10pct": 40, "recall": 0.0, "precision_ge_5pct": null}, "state_nowcast": {"slowdowns_ge_10pct": 40, "recall": 0.075, "precision_ge_5pct": 0.419}, "state_oracle (not causal)": {"slowdowns_ge_10pct": 40, "recall": 1.0, "precision_ge_5pct": 0.89}, "state_share": {"slowdowns_ge_10pct": 40, "recall": 0.225, "precision_ge_5pct": 0.362}, "telemetry_raw": {"slowdowns_ge_10pct": 40, "recall": 0.275, "precision_ge_5pct": 0.5}, "telemetry_structured": {"slowdowns_ge_10pct": 40, "recall": 0.35, "precision_ge_5pct": 0.538}}

## Horizon 10 s (pooled over held-out runs)

| predictor | MAE % | skill vs persistence % | switch_now | switch_future | edge_future | phase_edge | steady |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ema | 2.801 | 3.3 | 5.459 | 8.183 | 0.946 | 1.535 | 0.636 |
| persistence | 2.896 | 0.0 | 5.963 | 8.504 | 0.954 | 1.263 | 0.606 |
| state_nowcast | 2.986 | -3.1 | 5.982 | 8.769 | 0.953 | 1.365 | 0.651 |
| state_oracle (not causal) | 1.135 | 60.8 | 1.752 | 2.284 | 0.947 | 1.377 | 0.632 |
| state_share | 2.738 | 5.5 | 4.936 | 8.024 | 0.953 | 2.041 | 0.656 |
| telemetry_raw | 3.428 | -18.4 | 4.406 | 5.718 | 2.72 | 7.571 | 2.407 |
| telemetry_structured | 3.962 | -36.8 | 4.856 | 5.994 | 3.438 | 7.343 | 3.047 |

Share of time by regime: {'edge_future': 0.065, 'phase_edge': 0.015, 'steady': 0.606, 'switch_future': 0.225, 'switch_now': 0.089}

Share of persistence error by regime: {'edge_future': 0.021, 'phase_edge': 0.006, 'steady': 0.127, 'switch_future': 0.661, 'switch_now': 0.184}

Slowdowns of >= 10 % ahead: {"ema": {"slowdowns_ge_10pct": 59, "recall": 0.068, "precision_ge_5pct": 0.375}, "persistence": {"slowdowns_ge_10pct": 59, "recall": 0.0, "precision_ge_5pct": null}, "state_nowcast": {"slowdowns_ge_10pct": 59, "recall": 0.169, "precision_ge_5pct": 0.514}, "state_oracle (not causal)": {"slowdowns_ge_10pct": 59, "recall": 1.0, "precision_ge_5pct": 0.785}, "state_share": {"slowdowns_ge_10pct": 59, "recall": 0.22, "precision_ge_5pct": 0.467}, "telemetry_raw": {"slowdowns_ge_10pct": 59, "recall": 0.576, "precision_ge_5pct": 0.626}, "telemetry_structured": {"slowdowns_ge_10pct": 59, "recall": 0.576, "precision_ge_5pct": 0.482}}

## Horizon 30 s (pooled over held-out runs)

| predictor | MAE % | skill vs persistence % | switch_now | switch_future | edge_future | phase_edge | steady |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ema | 3.956 | 4.8 | 5.689 | 6.478 | 0.963 | 6.095 | 1.745 |
| persistence | 4.157 | 0.0 | 6.689 | 7.649 | 1.04 | 0.609 | 0.645 |
| state_nowcast | 4.158 | -0.0 | 6.551 | 7.675 | 1.101 | 0.546 | 0.614 |
| state_oracle (not causal) | 1.118 | 73.1 | 1.566 | 1.416 | 1.036 | 0.826 | 0.633 |
| state_share | 4.166 | -0.2 | 5.005 | 6.09 | 1.576 | 6.181 | 2.802 |
| telemetry_raw | 3.972 | 4.5 | 4.454 | 4.466 | 3.553 | 6.282 | 3.315 |
| telemetry_structured | 4.521 | -8.8 | 4.898 | 4.828 | 4.206 | 8.069 | 4.041 |

Share of time by regime: {'edge_future': 0.191, 'phase_edge': 0.012, 'steady': 0.295, 'switch_future': 0.417, 'switch_now': 0.085}

Share of persistence error by regime: {'edge_future': 0.048, 'phase_edge': 0.002, 'steady': 0.046, 'switch_future': 0.768, 'switch_now': 0.137}

Slowdowns of >= 10 % ahead: {"ema": {"slowdowns_ge_10pct": 136, "recall": 0.213, "precision_ge_5pct": 0.671}, "persistence": {"slowdowns_ge_10pct": 136, "recall": 0.0, "precision_ge_5pct": null}, "state_nowcast": {"slowdowns_ge_10pct": 136, "recall": 0.059, "precision_ge_5pct": 0.571}, "state_oracle (not causal)": {"slowdowns_ge_10pct": 136, "recall": 1.0, "precision_ge_5pct": 0.893}, "state_share": {"slowdowns_ge_10pct": 136, "recall": 0.419, "precision_ge_5pct": 0.514}, "telemetry_raw": {"slowdowns_ge_10pct": 136, "recall": 0.86, "precision_ge_5pct": 0.604}, "telemetry_structured": {"slowdowns_ge_10pct": 136, "recall": 0.993, "precision_ge_5pct": 0.561}}

## 20261211T020644Z_e0_cpu_coupling_r1: all predictors on this run's bins

| horizon | ema | persistence | schedule_aware | state_nowcast | state_oracle (not causal) | state_share | telemetry_raw | telemetry_structured |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 s | 0.336 | 0.336 | 0.412 | 0.418 | 0.409 | 0.411 | 1.508 | 2.803 |
| 5 s | 0.594 | 0.579 | 0.592 | 0.639 | 0.508 | 0.613 | 2.115 | 3.308 |
| 10 s | 0.763 | 0.733 | 0.653 | 0.771 | 0.568 | 0.791 | 2.651 | 3.219 |
| 30 s | 1.687 | 1.307 | 0.964 | 1.298 | 0.789 | 2.232 | 3.501 | 4.121 |

## How long each memory state lasts (pure-state seconds during serving)

```
{
 "20261211T011829Z_e0_calibration_r1": {
  "fast": {
   "n": 14,
   "median_s": 5.5,
   "p90_s": 11.200000000000006,
   "share_le_3s": 0.357,
   "max_s": 14.0
  },
  "slow": {
   "n": 7,
   "median_s": 2.0,
   "p90_s": 23.000000000000007,
   "share_le_3s": 0.714,
   "max_s": 32.0
  }
 },
 "20261211T013031Z_e0_calibration_r2": {
  "fast": {
   "n": 8,
   "median_s": 3.5,
   "p90_s": 12.599999999999998,
   "share_le_3s": 0.5,
   "max_s": 21.0
  },
  "slow": {
   "n": 4,
   "median_s": 19.0,
   "p90_s": 43.0,
   "share_le_3s": 0.5,
   "max_s": 46.0
  }
 },
 "20261211T014055Z_e0_calibration_r3": {
  "fast": {
   "n": 6,
   "median_s": 1.5,
   "p90_s": 12.5,
   "share_le_3s": 0.667,
   "max_s": 19.0
  },
  "slow": {
   "n": 8,
   "median_s": 8.0,
   "p90_s": 46.0,
   "share_le_3s": 0.375,
   "max_s": 46.0
  }
 },
 "20261211T020644Z_e0_cpu_coupling_r1": {
  "fast": {
   "n": 4,
   "median_s": 11.0,
   "p90_s": 22.1,
   "share_le_3s": 0.0,
   "max_s": 26.0
  },
  "slow": {
   "n": 1,
   "median_s": 543.0,
   "p90_s": 543.0,
   "share_le_3s": 0.0,
   "max_s": 543.0
  }
 }
}
```

## Telemetry lead before memory-state switches

```
{
 "20261211T011829Z_e0_calibration_r1": {
  "switches_to_slow": 18,
  "switches_to_fast": 20,
  "to_slow_after_limit_drop": {
   "switches": 18,
   "with_event_within_1s": 1,
   "with_event_within_2s": 2,
   "lead_s_median": 3.0749943256378174,
   "events": 20,
   "events_followed_within_2s": 2,
   "precision": 0.1,
   "base_rate_per_2s": 0.0984
  },
  "to_fast_after_limit_rise": {
   "switches": 20,
   "with_event_within_1s": 1,
   "with_event_within_2s": 3,
   "lead_s_median": 2.752537250518799,
   "events": 23,
   "events_followed_within_2s": 3,
   "precision": 0.13,
   "base_rate_per_2s": 0.1094
  }
 },
 "20261211T013031Z_e0_calibration_r2": {
  "switches_to_slow": 7,
  "switches_to_fast": 11,
  "to_slow_after_limit_drop": {
   "switches": 7,
   "with_event_within_1s": 2,
   "with_event_within_2s": 2,
   "lead_s_median": 3.0177927017211914,
   "events": 45,
   "events_followed_within_2s": 2,
   "precision": 0.044,
   "base_rate_per_2s": 0.0393
  },
  "to_fast_after_limit_rise": {
   "switches": 11,
   "with_event_within_1s": 2,
   "with_event_within_2s": 4,
   "lead_s_median": 2.7000139951705933,
   "events": 44,
   "events_followed_within_2s": 4,
   "precision": 0.091,
   "base_rate_per_2s": 0.0617
  }
 },
 "20261211T014055Z_e0_calibration_r3": {
  "switches_to_slow": 18,
  "switches_to_fast": 21,
  "to_slow_after_limit_drop": {
   "switches": 18,
   "with_event_within_1s": 1,
   "with_event_within_2s": 3,
   "lead_s_median": 3.0280601978302,
   "events": 41,
   "events_followed_within_2s": 3,
   "precision": 0.073,
   "base_rate_per_2s": 0.1018
  },
  "to_fast_after_limit_rise": {
   "switches": 21,
   "with_event_within_1s": 0,
   "with_event_within_2s": 1,
   "lead_s_median": 4.128055691719055,
   "events": 37,
   "events_followed_within_2s": 1,
   "precision": 0.027,
   "base_rate_per_2s": 0.1187
  }
 },
 "20261211T020644Z_e0_cpu_coupling_r1": {
  "switches_to_slow": 1,
  "switches_to_fast": 2,
  "to_slow_after_limit_drop": {
   "switches": 1,
   "with_event_within_1s": 0,
   "with_event_within_2s": 1,
   "lead_s_median": 1.699997901916504,
   "events": 53,
   "events_followed_within_2s": 1,
   "precision": 0.019,
   "base_rate_per_2s": 0.0033
  },
  "to_fast_after_limit_rise": {
   "switches": 2,
   "with_event_within_1s": 0,
   "with_event_within_2s": 0,
   "lead_s_median": 2.0499820709228516,
   "events": 45,
   "events_followed_within_2s": 0,
   "precision": 0.0,
   "base_rate_per_2s": 0.0066
  }
 }
}
```
