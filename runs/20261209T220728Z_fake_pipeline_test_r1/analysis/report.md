# E0 analysis: 20261209T220728Z_fake_pipeline_test_r1

6536 timed steps over 121 s.

## Drift of the capacity trace

| window | CV | p5 | p50 | p95 | max/min | >10% slower | >25% slower |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1s | 0.205 | 1.000 | 1.000 | 1.500 | 1.50 | 37.2% | 37.2% |
| 10s | 0.199 | 1.000 | 1.000 | 1.500 | 1.50 | 41.0% | 36.8% |
| 60s | 0.085 | 1.000 | 1.000 | 1.250 | 1.25 | 14.1% | 0.0% |

Autocorrelation e-folding time: 6 s

## Lead/lag (positive lag = signal moves first)

```
{
  "sm_clock_mhz": {
    "peak_lag_s": 3,
    "peak_corr": -0.999924775673146,
    "corr_at_0": -0.6860329699238378
  },
  "power_w": {
    "peak_lag_s": 0,
    "peak_corr": -0.9999265836753302,
    "corr_at_0": -0.9999265836753302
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
    "persistence_mae": 0.021739130434783274,
    "reactive_mae": 0.06574071619321954,
    "reactive+telemetry_mae": 0.03134607747102428,
    "telemetry_gain_pct": 52.3186249159584
  },
  "h5s": {
    "persistence_mae": 0.11111111111111217,
    "reactive_mae": 0.14014007188549757,
    "reactive+telemetry_mae": 0.08185246660820576,
    "telemetry_gain_pct": 41.59239002311638
  },
  "h10s": {
    "persistence_mae": 0.23255813953488513,
    "reactive_mae": 0.13278216030158116,
    "reactive+telemetry_mae": 0.1381011280996777,
    "telemetry_gain_pct": -4.005784953352043
  },
  "h30s": {
    "persistence_mae": 0.2285714285714296,
    "reactive_mae": 0.11652887930359884,
    "reactive+telemetry_mae": 0.1055094342182246,
    "telemetry_gain_pct": 9.456406987888977
  }
}
```

## Clock elasticity (H1b)

```
{
  "decode_only": {
    "n": 4492,
    "note": "not enough clock variation"
  },
  "prefill_heavy": {
    "n": 69,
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
  "attainment": 0.9960143483459546,
  "attainment_by_capacity_quartile": {
    "q1_fastest": {
      "attainment": 1.0,
      "mean_s": 0.9999999999999968,
      "n": 627
    },
    "q2": {
      "attainment": 1.0,
      "mean_s": 0.9999999999999978,
      "n": 627
    },
    "q3": {
      "attainment": 0.9952153110047847,
      "mean_s": 1.235247208931418,
      "n": 627
    },
    "q4_slowest": {
      "attainment": 0.988835725677831,
      "mean_s": 1.5,
      "n": 627
    }
  }
}
```

![capacity_trace.png](capacity_trace.png)
![slo_vs_capacity.png](slo_vs_capacity.png)
