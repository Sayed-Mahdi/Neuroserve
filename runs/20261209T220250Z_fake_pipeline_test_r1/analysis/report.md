# E0 analysis: 20261209T220250Z_fake_pipeline_test_r1

6546 timed steps over 121 s.

## Drift of the capacity trace

| window | CV | p5 | p50 | p95 | max/min | >10% slower | >25% slower |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1s | 0.146 | 0.921 | 1.171 | 1.453 | 1.99 | 63.6% | 38.8% |
| 10s | 0.114 | 1.030 | 1.152 | 1.415 | 1.48 | 68.4% | 40.2% |
| 60s | 0.040 | 1.109 | 1.172 | 1.252 | 1.17 | 95.7% | 9.8% |

Autocorrelation e-folding time: 4 s

## Lead/lag (positive lag = signal moves first)

```
{
  "sm_clock_mhz": {
    "peak_lag_s": 2,
    "peak_corr": -0.7972073055272806,
    "corr_at_0": -0.6777370496156617
  },
  "power_w": {
    "peak_lag_s": -1,
    "peak_corr": -0.7819733468814585,
    "corr_at_0": -0.780674874592099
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
    "persistence_mae": 0.08031588227101964,
    "reactive_mae": 0.08308526563956971,
    "reactive+telemetry_mae": 0.07656854519950025,
    "telemetry_gain_pct": 7.84341289626429
  },
  "h5s": {
    "persistence_mae": 0.16267047355791056,
    "reactive_mae": 0.1357247303704575,
    "reactive+telemetry_mae": 0.12212588841799413,
    "telemetry_gain_pct": 10.019428231940974
  },
  "h10s": {
    "persistence_mae": 0.21662963384723585,
    "reactive_mae": 0.12865665052797126,
    "reactive+telemetry_mae": 0.13809337323900728,
    "telemetry_gain_pct": -7.334811432063804
  },
  "h30s": {
    "persistence_mae": 0.20512690063220188,
    "reactive_mae": 0.1300735393149328,
    "reactive+telemetry_mae": 0.1389159077011412,
    "telemetry_gain_pct": -6.797976308462994
  }
}
```

## Clock elasticity (H1b)

```
{
  "decode_only": {
    "n": 4509,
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
  "attainment": 0.9928258270227183,
  "attainment_by_capacity_quartile": {
    "q1_fastest": {
      "attainment": 0.9824561403508771,
      "mean_s": 0.9750520761429244,
      "n": 627
    },
    "q2": {
      "attainment": 1.0,
      "mean_s": 1.0874460308796594,
      "n": 627
    },
    "q3": {
      "attainment": 0.9888178913738019,
      "mean_s": 1.2469132750840939,
      "n": 626
    },
    "q4_slowest": {
      "attainment": 1.0,
      "mean_s": 1.420041358211301,
      "n": 627
    }
  }
}
```

![capacity_trace.png](capacity_trace.png)
![slo_vs_capacity.png](slo_vs_capacity.png)
