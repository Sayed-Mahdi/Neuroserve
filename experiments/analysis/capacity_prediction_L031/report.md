# Capacity prediction across runs

Runs (each held out in turn): 20261211T011829Z_e0_calibration_r1, 20261211T013031Z_e0_calibration_r2, 20261211T014055Z_e0_calibration_r3, 20261211T020644Z_e0_cpu_coupling_r1, 20261211T203338Z_e0_saturation_sweep_r1, 20261211T222252Z_e2_prefill_bursts_r1

Slow/fast state ratio used by the state-aware predictors (pooled): 1.1901

## Horizon 1 s (pooled over held-out runs)

| predictor | MAE % | skill vs persistence % | switch_now | switch_future | edge_future | phase_edge | steady |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ema | 2.017 | 0.0 | 4.537 | 12.054 | 0.174 | 3.698 | 1.05 |
| persistence | 2.017 | 0.0 | 4.537 | 12.054 | 0.174 | 3.698 | 1.05 |
| state_nowcast | 2.32 | -15.0 | 5.086 | 15.577 | 0.174 | 8.778 | 1.125 |
| state_oracle (not causal) | 1.16 | 42.5 | 2.369 | 3.362 | 0.174 | 2.304 | 0.843 |
| state_share | 2.555 | -26.7 | 7.344 | 13.778 | 0.319 | 4.697 | 1.16 |
| telemetry_raw | 3.46 | -71.5 | 6.179 | 11.663 | 1.116 | 5.369 | 2.566 |
| telemetry_structured | 4.398 | -118.0 | 6.027 | 12.366 | 2.467 | 6.967 | 3.688 |

Share of time by regime: {'edge_future': 0.002, 'phase_edge': 0.001, 'steady': 0.82, 'switch_future': 0.046, 'switch_now': 0.13}

Share of persistence error by regime: {'edge_future': 0.0, 'phase_edge': 0.002, 'steady': 0.427, 'switch_future': 0.278, 'switch_now': 0.293}

Slowdowns of >= 10 % ahead: {"ema": {"slowdowns_ge_10pct": 291, "recall": 0.0, "precision_ge_5pct": null}, "persistence": {"slowdowns_ge_10pct": 291, "recall": 0.0, "precision_ge_5pct": null}, "state_nowcast": {"slowdowns_ge_10pct": 291, "recall": 0.127, "precision_ge_5pct": 0.269}, "state_oracle (not causal)": {"slowdowns_ge_10pct": 291, "recall": 0.897, "precision_ge_5pct": 0.738}, "state_share": {"slowdowns_ge_10pct": 291, "recall": 0.371, "precision_ge_5pct": 0.29}, "telemetry_raw": {"slowdowns_ge_10pct": 291, "recall": 0.089, "precision_ge_5pct": 0.128}, "telemetry_structured": {"slowdowns_ge_10pct": 291, "recall": 0.278, "precision_ge_5pct": 0.136}}

## Horizon 5 s (pooled over held-out runs)

| predictor | MAE % | skill vs persistence % | switch_now | switch_future | edge_future | phase_edge | steady |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ema | 2.937 | 2.5 | 5.798 | 9.076 | 0.775 | 3.246 | 0.767 |
| persistence | 3.012 | 0.0 | 5.769 | 9.624 | 0.821 | 2.945 | 0.736 |
| state_nowcast | 3.201 | -6.3 | 6.288 | 10.023 | 0.789 | 4.227 | 0.805 |
| state_oracle (not causal) | 0.924 | 69.3 | 1.455 | 1.882 | 0.831 | 2.162 | 0.564 |
| state_share | 2.871 | 4.7 | 5.526 | 8.623 | 0.768 | 3.797 | 0.841 |
| telemetry_raw | 4.107 | -36.4 | 5.85 | 6.358 | 2.039 | 9.98 | 3.179 |
| telemetry_structured | 4.748 | -57.6 | 5.729 | 6.321 | 2.791 | 8.33 | 4.152 |

Share of time by regime: {'edge_future': 0.008, 'phase_edge': 0.001, 'steady': 0.678, 'switch_future': 0.181, 'switch_now': 0.131}

Share of persistence error by regime: {'edge_future': 0.002, 'phase_edge': 0.001, 'steady': 0.166, 'switch_future': 0.579, 'switch_now': 0.251}

Slowdowns of >= 10 % ahead: {"ema": {"slowdowns_ge_10pct": 337, "recall": 0.098, "precision_ge_5pct": 0.35}, "persistence": {"slowdowns_ge_10pct": 337, "recall": 0.0, "precision_ge_5pct": null}, "state_nowcast": {"slowdowns_ge_10pct": 337, "recall": 0.071, "precision_ge_5pct": 0.457}, "state_oracle (not causal)": {"slowdowns_ge_10pct": 337, "recall": 0.997, "precision_ge_5pct": 0.88}, "state_share": {"slowdowns_ge_10pct": 337, "recall": 0.282, "precision_ge_5pct": 0.473}, "telemetry_raw": {"slowdowns_ge_10pct": 337, "recall": 0.344, "precision_ge_5pct": 0.242}, "telemetry_structured": {"slowdowns_ge_10pct": 337, "recall": 0.448, "precision_ge_5pct": 0.164}}

## Horizon 10 s (pooled over held-out runs)

| predictor | MAE % | skill vs persistence % | switch_now | switch_future | edge_future | phase_edge | steady |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ema | 3.562 | 2.8 | 6.004 | 7.575 | 0.953 | 2.0 | 0.926 |
| persistence | 3.665 | 0.0 | 6.238 | 8.3 | 0.954 | 1.158 | 0.678 |
| state_nowcast | 3.844 | -4.9 | 6.886 | 8.595 | 0.953 | 1.142 | 0.69 |
| state_oracle (not causal) | 0.875 | 76.1 | 1.224 | 1.373 | 0.949 | 1.062 | 0.523 |
| state_share | 3.3 | 10.0 | 5.003 | 7.471 | 0.953 | 1.806 | 0.751 |
| telemetry_raw | 4.352 | -18.7 | 5.405 | 5.244 | 2.017 | 5.671 | 3.674 |
| telemetry_structured | 4.917 | -34.2 | 5.518 | 5.278 | 3.012 | 4.414 | 4.634 |

Share of time by regime: {'edge_future': 0.014, 'phase_edge': 0.005, 'steady': 0.554, 'switch_future': 0.294, 'switch_now': 0.133}

Share of persistence error by regime: {'edge_future': 0.004, 'phase_edge': 0.001, 'steady': 0.103, 'switch_future': 0.665, 'switch_now': 0.227}

Slowdowns of >= 10 % ahead: {"ema": {"slowdowns_ge_10pct": 369, "recall": 0.173, "precision_ge_5pct": 0.386}, "persistence": {"slowdowns_ge_10pct": 369, "recall": 0.0, "precision_ge_5pct": null}, "state_nowcast": {"slowdowns_ge_10pct": 369, "recall": 0.1, "precision_ge_5pct": 0.517}, "state_oracle (not causal)": {"slowdowns_ge_10pct": 369, "recall": 1.0, "precision_ge_5pct": 0.91}, "state_share": {"slowdowns_ge_10pct": 369, "recall": 0.279, "precision_ge_5pct": 0.543}, "telemetry_raw": {"slowdowns_ge_10pct": 369, "recall": 0.583, "precision_ge_5pct": 0.262}, "telemetry_structured": {"slowdowns_ge_10pct": 369, "recall": 0.604, "precision_ge_5pct": 0.193}}

## Horizon 30 s (pooled over held-out runs)

| predictor | MAE % | skill vs persistence % | switch_now | switch_future | edge_future | phase_edge | steady |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ema | 4.306 | 17.1 | 4.738 | 5.604 | 0.963 | 6.274 | 1.98 |
| persistence | 5.192 | 0.0 | 7.09 | 7.387 | 1.04 | 0.609 | 0.551 |
| state_nowcast | 5.283 | -1.8 | 7.517 | 7.432 | 1.105 | 0.546 | 0.575 |
| state_oracle (not causal) | 0.741 | 85.7 | 0.935 | 0.819 | 1.037 | 0.831 | 0.447 |
| state_share | 4.757 | 8.4 | 4.623 | 5.145 | 1.582 | 6.65 | 4.497 |
| telemetry_raw | 4.718 | 9.1 | 4.588 | 4.767 | 2.817 | 3.31 | 4.974 |
| telemetry_structured | 5.103 | 1.7 | 5.032 | 4.915 | 4.181 | 5.725 | 5.646 |

Share of time by regime: {'edge_future': 0.041, 'phase_edge': 0.002, 'steady': 0.275, 'switch_future': 0.55, 'switch_now': 0.131}

Share of persistence error by regime: {'edge_future': 0.008, 'phase_edge': 0.0, 'steady': 0.029, 'switch_future': 0.783, 'switch_now': 0.179}

Slowdowns of >= 10 % ahead: {"ema": {"slowdowns_ge_10pct": 626, "recall": 0.387, "precision_ge_5pct": 0.617}, "persistence": {"slowdowns_ge_10pct": 626, "recall": 0.0, "precision_ge_5pct": null}, "state_nowcast": {"slowdowns_ge_10pct": 626, "recall": 0.072, "precision_ge_5pct": 0.635}, "state_oracle (not causal)": {"slowdowns_ge_10pct": 626, "recall": 1.0, "precision_ge_5pct": 0.946}, "state_share": {"slowdowns_ge_10pct": 626, "recall": 0.538, "precision_ge_5pct": 0.472}, "telemetry_raw": {"slowdowns_ge_10pct": 626, "recall": 0.869, "precision_ge_5pct": 0.37}, "telemetry_structured": {"slowdowns_ge_10pct": 626, "recall": 0.797, "precision_ge_5pct": 0.349}}

## 20261211T020644Z_e0_cpu_coupling_r1: all predictors on this run's bins

| horizon | ema | persistence | schedule_aware | state_nowcast | state_oracle (not causal) | state_share | telemetry_raw | telemetry_structured |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 s | 0.336 | 0.336 | 0.416 | 0.424 | 0.418 | 0.413 | 1.374 | 2.471 |
| 5 s | 0.629 | 0.579 | 0.593 | 0.645 | 0.511 | 0.614 | 1.954 | 2.795 |
| 10 s | 0.826 | 0.733 | 0.653 | 0.777 | 0.564 | 0.79 | 1.954 | 2.786 |
| 30 s | 1.687 | 1.307 | 0.947 | 1.302 | 0.764 | 2.261 | 2.84 | 4.075 |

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
 },
 "20261211T203338Z_e0_saturation_sweep_r1": {
  "fast": {
   "n": 111,
   "median_s": 1.0,
   "p90_s": 5.0,
   "share_le_3s": 0.829,
   "max_s": 13.0
  },
  "slow": {
   "n": 102,
   "median_s": 2.0,
   "p90_s": 8.0,
   "share_le_3s": 0.706,
   "max_s": 23.0
  }
 },
 "20261211T222252Z_e2_prefill_bursts_r1": {
  "fast": {
   "n": 107,
   "median_s": 9.0,
   "p90_s": 37.400000000000006,
   "share_le_3s": 0.243,
   "max_s": 71.0
  },
  "slow": {
   "n": 51,
   "median_s": 7.0,
   "p90_s": 49.0,
   "share_le_3s": 0.392,
   "max_s": 118.0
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
 },
 "20261211T203338Z_e0_saturation_sweep_r1": {
  "switches_to_slow": 115,
  "switches_to_fast": 121,
  "to_slow_after_limit_drop": {
   "switches": 115,
   "with_event_within_1s": 8,
   "with_event_within_2s": 11,
   "lead_s_median": 3.5000126361846924,
   "events": 89,
   "events_followed_within_2s": 12,
   "precision": 0.135,
   "base_rate_per_2s": 0.1816
  },
  "to_fast_after_limit_rise": {
   "switches": 121,
   "with_event_within_1s": 5,
   "with_event_within_2s": 12,
   "lead_s_median": 3.629256010055542,
   "events": 75,
   "events_followed_within_2s": 12,
   "precision": 0.16,
   "base_rate_per_2s": 0.1911
  }
 },
 "20261211T222252Z_e2_prefill_bursts_r1": {
  "switches_to_slow": 68,
  "switches_to_fast": 69,
  "to_slow_after_limit_drop": {
   "switches": 68,
   "with_event_within_1s": 7,
   "with_event_within_2s": 22,
   "lead_s_median": 1.6309998035430908,
   "events": 306,
   "events_followed_within_2s": 22,
   "precision": 0.072,
   "base_rate_per_2s": 0.0375
  },
  "to_fast_after_limit_rise": {
   "switches": 69,
   "with_event_within_1s": 4,
   "with_event_within_2s": 14,
   "lead_s_median": 3.0795973539352417,
   "events": 289,
   "events_followed_within_2s": 14,
   "precision": 0.048,
   "base_rate_per_2s": 0.038
  }
 }
}
```
