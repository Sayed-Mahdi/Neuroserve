# E0 analysis: 20261211T020644Z_e0_cpu_coupling_r1

20593 timed steps over 606 s.

## Drift of the capacity trace

| window | CV | p5 | p50 | p95 | max/min | >10% slower | >25% slower |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1s | 0.052 | 1.011 | 1.213 | 1.229 | 1.24 | 89.8% | 0.0% |
| 10s | 0.051 | 1.011 | 1.216 | 1.227 | 1.22 | 90.2% | 0.0% |
| 60s | 0.051 | 1.011 | 1.214 | 1.221 | 1.21 | 90.0% | 0.0% |

Autocorrelation e-folding time: 32 s

## Lead/lag (positive lag = signal moves first)

```
{
  "sm_clock_mhz": {
    "peak_lag_s": 0,
    "peak_corr": -0.1931367847288119,
    "corr_at_0": -0.1931367847288119
  },
  "mem_clock_mhz": {
    "peak_lag_s": 0,
    "peak_corr": -0.9662390657999065,
    "corr_at_0": -0.9662390657999065
  },
  "power_w": {
    "peak_lag_s": 1,
    "peak_corr": -0.5915448001223631,
    "corr_at_0": -0.5912805168636245
  },
  "temp_c": {
    "peak_lag_s": -6,
    "peak_corr": 0.8069460472113549,
    "corr_at_0": 0.7343573042142351
  },
  "power_limit_w": {
    "peak_lag_s": 0,
    "peak_corr": -0.6000985684501091,
    "corr_at_0": -0.6000985684501091
  },
  "throttled": {
    "note": "constant"
  }
}
```

## Added predictive value of telemetry over a reactive (EMA) predictor

```
{
  "telemetry_features": [
    "sm_clock_mhz",
    "mem_clock_mhz",
    "power_w",
    "temp_c",
    "power_limit_w",
    "throttled"
  ],
  "h1s": {
    "persistence_mae": 0.003522702971666369,
    "reactive_mae": 0.0036527299438379136,
    "reactive+telemetry_mae": 0.0053199239550954115,
    "best_baseline": "persistence",
    "telemetry_gain_vs_best_pct": -51.018237923672885
  },
  "h5s": {
    "persistence_mae": 0.009995959818516042,
    "reactive_mae": 0.009842167509376748,
    "reactive+telemetry_mae": 0.0210241186093521,
    "best_baseline": "reactive",
    "telemetry_gain_vs_best_pct": -113.61268835672811
  },
  "h10s": {
    "persistence_mae": 0.012279420940216522,
    "reactive_mae": 0.012015761487696433,
    "reactive+telemetry_mae": 0.039292987888407245,
    "best_baseline": "reactive",
    "telemetry_gain_vs_best_pct": -227.0120493706653
  },
  "h30s": {
    "persistence_mae": 0.017826427595527404,
    "reactive_mae": 0.015170677295242541,
    "reactive+telemetry_mae": 0.05717305037946838,
    "best_baseline": "reactive",
    "telemetry_gain_vs_best_pct": -276.86551013380006
  }
}
```

## Power-state stability (a run with a changed limit mixes two machines)

```
{
  "stable": false,
  "limit_ceiling_w": 120.0,
  "limit_min_w": 85.0,
  "regimes": [
    {
      "ceiling_w": 120.0,
      "from_s": 0.0
    },
    {
      "ceiling_w": 114.0,
      "from_s": 120.0
    },
    {
      "ceiling_w": 120.0,
      "from_s": 600.0
    }
  ],
  "frac_time_limit_below_ceiling": 0.9301,
  "limit_changes": 2059,
  "host_states_seen": [
    "('ac', 'balanced')"
  ],
  "host_mismatches": [],
  "same_regime": false,
  "calibration_grade": false,
  "reference_limit_ceiling_w": 120.0,
  "same_ceiling_as_reference": true
}
```

## Disturbance ON vs OFF (model-free)

```
{
  "kind": "cpu",
  "intervals_on": 5,
  "edge_excluded_s": 5.0,
  "thermal_abort": null,
  "telemetry_on": {
    "limit_w_median": 90.0,
    "frac_limit_below_ceiling": 1.0,
    "mem_clock_share": {
      "9001": 1.0
    },
    "sm_clock_median": 1672.0,
    "power_w_median": 89.8,
    "temp_c_median": 62.0,
    "cpu_util_pct_median": 100.0,
    "util_gpu_pct_mean": 99.97
  },
  "telemetry_off": {
    "limit_w_median": 109.5,
    "frac_limit_below_ceiling": 0.984,
    "mem_clock_share": {
      "9001": 0.792,
      "11001": 0.208
    },
    "sm_clock_median": 2017.0,
    "power_w_median": 109.3,
    "temp_c_median": 63.0,
    "cpu_util_pct_median": 11.1,
    "util_gpu_pct_mean": 99.96
  },
  "limit_response_s": {
    "midpoint_w": 99.8,
    "after_on_edges": [
      0.29,
      0.2,
      0.23,
      0.31,
      0.38
    ],
    "after_off_edges": [
      0.37,
      8.03,
      0.87,
      0.63,
      0.57
    ],
    "median_after_on": 0.29,
    "median_after_off": 0.63
  },
  "dominant_memory_state_mhz": 9001.0,
  "gpu_elapsed": {
    "cells": [
      {
        "bin": "(4, 8] | kv (-1.0, 2000.0]",
        "n_on": 185,
        "n_off": 459,
        "on_median": 29.45,
        "off_median": 28.901
      },
      {
        "bin": "(4, 8] | kv (2000.0, 5000.0]",
        "n_on": 8632,
        "n_off": 9008,
        "on_median": 29.616,
        "off_median": 29.056
      }
    ],
    "weighted_diff_ms_on_minus_off": 0.56,
    "weighted_ratio_on_vs_off": 1.0193
  },
  "weighted_ratio_on_vs_off": 1.0193,
  "gpu_elapsed_within_memory_state": {
    "9001.0": {
      "cells": [
        {
          "bin": "(4, 8] | kv (-1.0, 2000.0]",
          "n_on": 185,
          "n_off": 323,
          "on_median": 29.45,
          "off_median": 28.987
        },
        {
          "bin": "(4, 8] | kv (2000.0, 5000.0]",
          "n_on": 8632,
          "n_off": 6936,
          "on_median": 29.616,
          "off_median": 29.1
        }
      ],
      "weighted_diff_ms_on_minus_off": 0.515,
      "weighted_ratio_on_vs_off": 1.0177
    },
    "11001.0": {
      "cells": []
    }
  },
  "prefill_elapsed": {
    "cells": [
      {
        "bin": "(128.0, 256.0]",
        "n_on": 244,
        "n_off": 261,
        "on_median": 53.984,
        "off_median": 45.991
      }
    ],
    "weighted_diff_ms_on_minus_off": 7.993,
    "weighted_ratio_on_vs_off": 1.1738,
    "sm_clock_median": {
      "off": 2010.0,
      "on": 1672.0
    }
  },
  "prefill_elapsed_within_dominant_state": {
    "cells": [
      {
        "bin": "(128.0, 256.0]",
        "n_on": 244,
        "n_off": 204,
        "on_median": 53.984,
        "off_median": 45.067
      }
    ],
    "weighted_diff_ms_on_minus_off": 8.917,
    "weighted_ratio_on_vs_off": 1.1979
  },
  "host_gap": {
    "cells": [
      {
        "bin": "(4, 8] | kv (-1.0, 2000.0]",
        "n_on": 185,
        "n_off": 459,
        "on_median": 0.004,
        "off_median": -0.012
      },
      {
        "bin": "(4, 8] | kv (2000.0, 5000.0]",
        "n_on": 8632,
        "n_off": 9008,
        "on_median": -0.027,
        "off_median": -0.024
      }
    ],
    "weighted_diff_ms_on_minus_off": -0.003,
    "distribution_ms": {
      "off": {
        "n": 9596,
        "mean": 0.493,
        "p50": -0.023,
        "p90": 0.395,
        "p99": 18.53
      },
      "on": {
        "n": 8817,
        "mean": 0.678,
        "p50": -0.026,
        "p90": 2.862,
        "p99": 26.073
      }
    }
  },
  "requests": {
    "mixed": {
      "n": 45,
      "ttft_ms_median": 103.620109,
      "itl_ms_median": 29.970487331730766,
      "itl_ms_p90": 30.18520929897579
    },
    "off": {
      "n": 282,
      "ttft_ms_median": 101.53188449999999,
      "itl_ms_median": 29.499270537226327,
      "itl_ms_p90": 29.770723608647792
    },
    "on": {
      "n": 250,
      "ttft_ms_median": 111.5605325,
      "itl_ms_median": 30.21430748135353,
      "itl_ms_p90": 30.48323234236941
    }
  },
  "requests_within_dominant_state": {
    "ttft_ms": {
      "off": {
        "n": 222,
        "median": 102.05,
        "p90": 125.39
      },
      "on": {
        "n": 252,
        "median": 111.01,
        "p90": 124.77
      }
    },
    "itl_ms": {
      "off": {
        "n": 227,
        "median": 29.533,
        "p90": 29.802
      },
      "on": {
        "n": 243,
        "median": 30.216,
        "p90": 30.486
      }
    }
  },
  "cycles": [
    {
      "cycle": 0,
      "start_s": 60.0,
      "norm_step_time_on": 1.018,
      "norm_step_time_off_adjacent": 0.858,
      "ratio": 1.186,
      "ratio_within_dominant_state": 1.0174,
      "temp_on": 59.0,
      "temp_off": 55.0,
      "slow_state_share_on": 1.0,
      "slow_state_share_off": 0.463
    },
    {
      "cycle": 1,
      "start_s": 180.0,
      "norm_step_time_on": 1.018,
      "norm_step_time_off_adjacent": 1.002,
      "ratio": 1.016,
      "ratio_within_dominant_state": 1.0166,
      "temp_on": 61.0,
      "temp_off": 61.0,
      "slow_state_share_on": 1.0,
      "slow_state_share_off": 1.0
    },
    {
      "cycle": 2,
      "start_s": 300.0,
      "norm_step_time_on": 1.02,
      "norm_step_time_off_adjacent": 1.003,
      "ratio": 1.017,
      "ratio_within_dominant_state": 1.0169,
      "temp_on": 62.0,
      "temp_off": 63.0,
      "slow_state_share_on": 1.0,
      "slow_state_share_off": 1.0
    },
    {
      "cycle": 3,
      "start_s": 420.0,
      "norm_step_time_on": 1.021,
      "norm_step_time_off_adjacent": 1.002,
      "ratio": 1.019,
      "ratio_within_dominant_state": 1.0191,
      "temp_on": 63.0,
      "temp_off": 64.0,
      "slow_state_share_on": 1.0,
      "slow_state_share_off": 1.0
    },
    {
      "cycle": 4,
      "start_s": 540.0,
      "norm_step_time_on": 1.02,
      "norm_step_time_off_adjacent": 1.001,
      "ratio": 1.019,
      "ratio_within_dominant_state": 1.0183,
      "temp_on": 64.0,
      "temp_off": 65.0,
      "slow_state_share_on": 1.0,
      "slow_state_share_off": 0.912
    }
  ],
  "cycles_summary": {
    "n": 5,
    "ratio_median": 1.019,
    "ratio_min": 1.016,
    "ratio_max": 1.186,
    "cycles_with_ratio_above_1": 5,
    "within_dominant_state": {
      "n": 5,
      "ratio_median": 1.0174,
      "ratio_min": 1.0166,
      "ratio_max": 1.0191
    }
  },
  "regression_norm_step_time": {
    "on": 0.0369,
    "per_deg_c": 0.0157,
    "per_minute": -0.0081,
    "n": 18413,
    "note": "all memory states pooled: confounded when the state switches during the run (L021); use regression_within_dominant_state"
  },
  "regression_within_dominant_state": {
    "n_steps": 16076,
    "note": "coefficients on log step time; ON = fractional slowdown",
    "window_0.05s": {
      "n_windows": 9748,
      "on_without_clock": {
        "coef": 0.0175,
        "se": 0.0017
      },
      "on_with_clock": {
        "coef": 0.0147,
        "se": 0.0027
      },
      "sm_clock_elasticity": {
        "coef": -0.0168,
        "se": 0.011
      },
      "temp_c": {
        "coef": 0.0013,
        "se": 0.0011
      },
      "minutes": {
        "coef": -0.0005,
        "se": 0.0006
      },
      "sm_clock_elasticity_on_only": {
        "coef": -0.039,
        "se": 0.0062
      },
      "sm_clock_elasticity_off_only": {
        "coef": -0.0141,
        "se": 0.014
      }
    },
    "window_1s": {
      "n_windows": 497,
      "on_without_clock": {
        "coef": 0.0173,
        "se": 0.0018
      },
      "on_with_clock": {
        "coef": 0.0092,
        "se": 0.0027
      },
      "sm_clock_elasticity": {
        "coef": -0.0491,
        "se": 0.0108
      },
      "temp_c": {
        "coef": 0.0025,
        "se": 0.0015
      },
      "minutes": {
        "coef": -0.0012,
        "se": 0.0009
      },
      "sm_clock_elasticity_on_only": {
        "coef": -0.069,
        "se": 0.0058
      },
      "sm_clock_elasticity_off_only": {
        "coef": -0.0496,
        "se": 0.0192
      }
    },
    "window_5s": {
      "n_windows": 99,
      "on_without_clock": {
        "coef": 0.0154,
        "se": 0.0015
      },
      "on_with_clock": {
        "coef": 0.0021,
        "se": 0.0014
      },
      "sm_clock_elasticity": {
        "coef": -0.0727,
        "se": 0.0061
      },
      "temp_c": {
        "coef": 0.0001,
        "se": 0.0005
      },
      "minutes": {
        "coef": 0.0001,
        "se": 0.0003
      },
      "sm_clock_elasticity_on_only": {
        "coef": -0.0895,
        "se": 0.0075
      },
      "sm_clock_elasticity_off_only": {
        "coef": -0.061,
        "se": 0.0095
      }
    }
  },
  "attribution": {
    "memory_state_mhz": 9001.0,
    "ttft_ms_on_minus_off": 8.96,
    "itl_ms_on_minus_off": 0.683,
    "prefill_step_ms_on_minus_off": 8.917,
    "decode_step_ms_on_minus_off": 0.515,
    "host_gap_mean_ms_on_minus_off": 0.185,
    "itl_unexplained_ms": -0.017,
    "ttft_unexplained_by_prefill_step_ms": 0.04
  }
}
```

## Memory-clock state effect (model-free)

```
{
  "reference_mem_clock_mhz": 9001.0,
  "share_of_decode_steps": {
    "9001.0": 0.888,
    "11001.0": 0.112
  },
  "matched_comparisons": [
    {
      "decode_reqs": "(4, 8]",
      "decode_kv_tokens": "(-1.0, 2000.0]",
      "mem_clock_mhz": 11001.0,
      "n": 116,
      "n_ref": 573,
      "step_time_ratio_vs_ref": 0.835
    },
    {
      "decode_reqs": "(4, 8]",
      "decode_kv_tokens": "(2000.0, 5000.0]",
      "mem_clock_mhz": 11001.0,
      "n": 1989,
      "n_ref": 17065,
      "step_time_ratio_vs_ref": 0.832
    }
  ],
  "weighted_ratio": 0.832
}
```

## Clock elasticity (H1b)

```
{
  "decode_only": {
    "n": 20033,
    "elasticity": -0.07690422410110055
  },
  "prefill_heavy": {
    "n": 1,
    "note": "not enough clock variation"
  },
  "reading": "-1 = step time scales inversely with SM clock (compute-bound); ~0 = insensitive"
}
```

## SLO impact (errors and rejections count as failures)

```
{
  "slo": {
    "ttft_ms": 2000.0,
    "itl_ms": 100.0
  },
  "requests": 577,
  "errors_counted_as_failures": 0,
  "attainment": 1.0,
  "sent": 577,
  "unrecorded_counted_as_failures": 0,
  "attainment_over_sent": 1.0,
  "attainment_by_capacity_quartile": {
    "q1_fastest": {
      "attainment": 1.0,
      "mean_s": 1.1173526339624038,
      "n": 143
    },
    "q2": {
      "attainment": 1.0,
      "mean_s": 1.2031552102941991,
      "n": 142
    },
    "q3": {
      "attainment": 1.0,
      "mean_s": 1.2175823603558018,
      "n": 142
    },
    "q4_slowest": {
      "attainment": 1.0,
      "mean_s": 1.225831467927907,
      "n": 142
    }
  }
}
```

![capacity_trace.png](capacity_trace.png)
![slo_vs_capacity.png](slo_vs_capacity.png)
