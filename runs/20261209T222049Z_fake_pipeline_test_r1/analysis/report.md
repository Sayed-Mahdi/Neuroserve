# E0 analysis: 20261209T222049Z_fake_pipeline_test_r1

6208 timed steps over 121 s.

## Drift of the capacity trace

| window | CV | p5 | p50 | p95 | max/min | >10% slower | >25% slower |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1s | 0.205 | 1.000 | 1.000 | 1.500 | 1.50 | 37.2% | 37.2% |
| 10s | 0.199 | 1.000 | 1.000 | 1.500 | 1.50 | 41.0% | 37.6% |
| 60s | 0.085 | 1.000 | 1.000 | 1.250 | 1.25 | 14.1% | 0.0% |

Autocorrelation e-folding time: 6 s

## Lead/lag (positive lag = signal moves first)

```
{
  "sm_clock_mhz": {
    "peak_lag_s": 3,
    "peak_corr": -0.9925197599608355,
    "corr_at_0": -0.724779431994293
  },
  "power_w": {
    "peak_lag_s": 0,
    "peak_corr": -0.9910540185765122,
    "corr_at_0": -0.9910540185765122
  },
  "temp_c": {
    "note": "constant"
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
    "power_w",
    "temp_c",
    "throttled"
  ],
  "h1s": {
    "persistence_mae": 0.02173913043478299,
    "reactive_mae": 0.06574071619321913,
    "reactive+telemetry_mae": 0.035099995080803276,
    "telemetry_gain_pct": 46.60843825059562
  },
  "h5s": {
    "persistence_mae": 0.1111111111111117,
    "reactive_mae": 0.14014007188549749,
    "reactive+telemetry_mae": 0.08650595852696683,
    "telemetry_gain_pct": 38.271789529516454
  },
  "h10s": {
    "persistence_mae": 0.23255813953488455,
    "reactive_mae": 0.13278216030158094,
    "reactive+telemetry_mae": 0.1352410138153309,
    "telemetry_gain_pct": -1.8517950816324236
  },
  "h30s": {
    "persistence_mae": 0.22857142857142917,
    "reactive_mae": 0.11652887930359734,
    "reactive+telemetry_mae": 0.10374291204886732,
    "telemetry_gain_pct": 10.972359239307739
  }
}
```

## Clock elasticity (H1b)

```
{
  "decode_only": {
    "n": 4189,
    "note": "not enough clock variation"
  },
  "prefill_heavy": {
    "n": 75,
    "note": "not enough clock variation"
  },
  "reading": "-1 = step time scales inversely with SM clock (compute-bound); ~0 = insensitive"
}
```

## SLO impact (errors and rejections count as failures)

```
{
  "slo": {
    "ttft_ms": 200.0,
    "itl_ms": 40.0
  },
  "requests": 2509,
  "errors_counted_as_failures": 0,
  "attainment": 0.9613391789557593,
  "attainment_by_capacity_quartile": {
    "q1_fastest": {
      "attainment": 1.0,
      "mean_s": 0.9999999999999986,
      "n": 627
    },
    "q2": {
      "attainment": 1.0,
      "mean_s": 0.9999999999999992,
      "n": 627
    },
    "q3": {
      "attainment": 0.9840510366826156,
      "mean_s": 1.23444976076555,
      "n": 627
    },
    "q4_slowest": {
      "attainment": 0.861244019138756,
      "mean_s": 1.5000000000000004,
      "n": 627
    }
  }
}
```

![capacity_trace.png](capacity_trace.png)
![slo_vs_capacity.png](slo_vs_capacity.png)
