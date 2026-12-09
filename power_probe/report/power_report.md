# Power-limit characterisation

Hardware characterisation only: these traces say nothing about inference performance or SLOs. Labels were typed by the user; host state is shown only where it was measured.

## Chronology

| trace | typed label | start (UTC) | limit first→last (W) | changes | gap (s) | changed between traces |
| --- | --- | --- | --- | --- | --- | --- |
| 20261209T224128Z_ac_best-performance | ac_best-performance | 2026-12-09T22:41:29.599Z | 35→35 | 0 |  |  |
| 20261209T224403Z_ac_balanced | ac_balanced | 2026-12-09T22:44:05.021Z | 35→120 | 3 | 10.4 | False |
| 20261209T224644Z_battery_balanced | battery_balanced | 2026-12-09T22:46:44.922Z | 120→120 | 0 | 14.8 | False |

## 20261209T224128Z_ac_best-performance

```json
{
 "name": "20261209T224128Z_ac_best-performance",
 "label_typed_by_user": "ac_best-performance",
 "t_wall_start": "2026-12-09T22:41:29.599Z",
 "t_wall_end": "2026-12-09T22:43:54.663Z",
 "duration_s": 145.06,
 "samples": 2900,
 "sample_interval_ms": {
  "median": 50.0,
  "max": 84.5
 },
 "load_start_s": 19.91,
 "static": {
  "name": "NVIDIA GeForce RTX 5090 Laptop GPU",
  "driver": "610.88",
  "power_limit_default_w": 95.0,
  "power_limit_range_w": [
   5.0,
   175.0
  ],
  "max_sm_clock_mhz": 3090
 },
 "limit_first": 35.0,
 "limit_last": 35.0,
 "limit_values_s": {
  "35.0": 145.0
 },
 "host_state_records": 0,
 "idle": {
  "t": [
   0,
   19.91
  ],
  "samples": 398,
  "power_w": 7.67,
  "power_limit_w": 35.0,
  "sm_clock_mhz": 180.0,
  "mem_clock_mhz": 405.0,
  "temp_c": 34.0,
  "util_gpu_pct": 0.0,
  "pstate": 8.0,
  "power_over_limit_median": 0.219,
  "frac_at_limit": 0.0
 },
 "load": {
  "t": [
   24.91,
   146.06
  ],
  "samples": 2403,
  "power_w": 34.97,
  "power_limit_w": 35.0,
  "sm_clock_mhz": 540.0,
  "mem_clock_mhz": 810.0,
  "temp_c": 39.0,
  "util_gpu_pct": 95.0,
  "pstate": 5.0,
  "power_over_limit_median": 0.999,
  "frac_at_limit": 0.984
 },
 "nvidia_smi": {
  "before": [
   "Performance State                                  : P8",
   "Clocks Event Reasons",
   "SW Power Cap                                   : Active",
   "HW Slowdown                                    : Not Active",
   "HW Thermal Slowdown                        : Not Active",
   "HW Power Brake Slowdown                    : Not Active",
   "SW Thermal Slowdown                            : Not Active",
   "Clocks Event Reasons Counters",
   "SW Power Capping                               : 485501 us",
   "SW Thermal Slowdown                            : 485501 us",
   "HW Thermal Slowdown                            : 0 us",
   "Average Power Draw                             : 11.79 W",
   "Instantaneous Power Draw                       : 11.71 W",
   "GPU Ceiling Power Limit",
   "Current Power Limit                        : 35.00 W",
   "Requested Power Limit                      : N/A",
   "Default Power Limit                        : 95.00 W",
   "Min Power Limit                                : 5.00 W",
   "Max Power Limit                                : 175.00 W",
   "Average Power Draw                             : N/A",
   "Instantaneous Power Draw                       : N/A",
   "Average Power Draw                             : N/A",
   "Instantaneous Power Draw                       : N/A",
   "Current Power Limit                            : N/A",
   "Requested Power Limit                          : N/A",
   "Default Power Limit                            : N/A",
   "Min Power Limit                                : N/A",
   "Max Power Limit                                : N/A",
   "Graphics                                       : 180 MHz",
   "SM                                             : 180 MHz",
   "Memory                                         : 405 MHz",
   "Graphics                                       : Requested functionality has been deprecated",
   "Memory                                         : Requested functionality has been deprecated",
   "Graphics                                       : Requested functionality has been deprecated",
   "Memory                                         : Requested functionality has been deprecated",
   "Memory                                         : N/A",
   "Graphics                                       : 3090 MHz",
   "SM                                             : 3090 MHz",
   "Memory                                         : 14001 MHz",
   "Graphics                                       : N/A"
  ],
  "after": [
   "Performance State                                  : P8",
   "Clocks Event Reasons",
   "SW Power Cap                                   : Active",
   "HW Slowdown                                    : Not Active",
   "HW Thermal Slowdown                        : Not Active",
   "HW Power Brake Slowdown                    : Not Active",
   "SW Thermal Slowdown                            : Not Active",
   "Clocks Event Reasons Counters",
   "SW Power Capping                               : 145892680 us",
   "SW Thermal Slowdown                            : 145892680 us",
   "HW Thermal Slowdown                            : 0 us",
   "Average Power Draw                             : 10.32 W",
   "Instantaneous Power Draw                       : 7.78 W",
   "GPU Ceiling Power Limit",
   "Current Power Limit                        : 35.00 W",
   "Requested Power Limit                      : N/A",
   "Default Power Limit                        : 95.00 W",
   "Min Power Limit                                : 5.00 W",
   "Max Power Limit                                : 175.00 W",
   "Average Power Draw                             : N/A",
   "Instantaneous Power Draw                       : N/A",
   "Average Power Draw                             : N/A",
   "Instantaneous Power Draw                       : N/A",
   "Current Power Limit                            : N/A",
   "Requested Power Limit                          : N/A",
   "Default Power Limit                            : N/A",
   "Min Power Limit                                : N/A",
   "Max Power Limit                                : N/A",
   "Graphics                                       : 225 MHz",
   "SM                                             : 225 MHz",
   "Memory                                         : 405 MHz",
   "Graphics                                       : Requested functionality has been deprecated",
   "Memory                                         : Requested functionality has been deprecated",
   "Graphics                                       : Requested functionality has been deprecated",
   "Memory                                         : Requested functionality has been deprecated",
   "Memory                                         : N/A",
   "Graphics                                       : 3090 MHz",
   "SM                                             : 3090 MHz",
   "Memory                                         : 14001 MHz",
   "Graphics                                       : N/A"
  ]
 }
}
```

## 20261209T224403Z_ac_balanced

```json
{
 "name": "20261209T224403Z_ac_balanced",
 "label_typed_by_user": "ac_balanced",
 "t_wall_start": "2026-12-09T22:44:05.021Z",
 "t_wall_end": "2026-12-09T22:46:30.118Z",
 "duration_s": 145.1,
 "samples": 2900,
 "sample_interval_ms": {
  "median": 50.0,
  "max": 100.5
 },
 "load_start_s": 19.89,
 "static": {
  "name": "NVIDIA GeForce RTX 5090 Laptop GPU",
  "driver": "610.88",
  "power_limit_default_w": 95.0,
  "power_limit_range_w": [
   5.0,
   175.0
  ],
  "max_sm_clock_mhz": 3090
 },
 "limit_first": 35.0,
 "limit_last": 120.0,
 "limit_values_s": {
  "35.0": 116.3,
  "55.0": 0.1,
  "95.0": 0.1,
  "120.0": 28.5
 },
 "host_state_records": 0,
 "idle": {
  "t": [
   0,
   19.89
  ],
  "samples": 398,
  "power_w": 8.0,
  "power_limit_w": 35.0,
  "sm_clock_mhz": 180.0,
  "mem_clock_mhz": 405.0,
  "temp_c": 37.0,
  "util_gpu_pct": 0.0,
  "pstate": 8.0,
  "power_over_limit_median": 0.229,
  "frac_at_limit": 0.0
 },
 "load": {
  "t": [
   24.89,
   146.1
  ],
  "samples": 2402,
  "power_w": 34.98,
  "power_limit_w": 35.0,
  "sm_clock_mhz": 532.0,
  "mem_clock_mhz": 810.0,
  "temp_c": 40.0,
  "util_gpu_pct": 95.0,
  "pstate": 5.0,
  "power_over_limit_median": 0.999,
  "frac_at_limit": 0.965
 },
 "nvidia_smi": {
  "before": [
   "Performance State                                  : P8",
   "Clocks Event Reasons",
   "SW Power Cap                                   : Active",
   "HW Slowdown                                    : Not Active",
   "HW Thermal Slowdown                        : Not Active",
   "HW Power Brake Slowdown                    : Not Active",
   "SW Thermal Slowdown                            : Not Active",
   "Clocks Event Reasons Counters",
   "SW Power Capping                               : 531825 us",
   "SW Thermal Slowdown                            : 531825 us",
   "HW Thermal Slowdown                            : 0 us",
   "Average Power Draw                             : 12.06 W",
   "Instantaneous Power Draw                       : 12.06 W",
   "GPU Ceiling Power Limit",
   "Current Power Limit                        : 35.00 W",
   "Requested Power Limit                      : N/A",
   "Default Power Limit                        : 95.00 W",
   "Min Power Limit                                : 5.00 W",
   "Max Power Limit                                : 175.00 W",
   "Average Power Draw                             : N/A",
   "Instantaneous Power Draw                       : N/A",
   "Average Power Draw                             : N/A",
   "Instantaneous Power Draw                       : N/A",
   "Current Power Limit                            : N/A",
   "Requested Power Limit                          : N/A",
   "Default Power Limit                            : N/A",
   "Min Power Limit                                : N/A",
   "Max Power Limit                                : N/A",
   "Graphics                                       : 232 MHz",
   "SM                                             : 232 MHz",
   "Memory                                         : 405 MHz",
   "Graphics                                       : Requested functionality has been deprecated",
   "Memory                                         : Requested functionality has been deprecated",
   "Graphics                                       : Requested functionality has been deprecated",
   "Memory                                         : Requested functionality has been deprecated",
   "Memory                                         : N/A",
   "Graphics                                       : 3090 MHz",
   "SM                                             : 3090 MHz",
   "Memory                                         : 14001 MHz",
   "Graphics                                       : N/A"
  ],
  "after": [
   "Performance State                                  : P4",
   "Clocks Event Reasons",
   "SW Power Cap                                   : Not Active",
   "HW Slowdown                                    : Not Active",
   "HW Thermal Slowdown                        : Not Active",
   "HW Power Brake Slowdown                    : Not Active",
   "SW Thermal Slowdown                            : Not Active",
   "Clocks Event Reasons Counters",
   "SW Power Capping                               : 119914832 us",
   "SW Thermal Slowdown                            : 119914832 us",
   "HW Thermal Slowdown                            : 0 us",
   "Average Power Draw                             : 16.72 W",
   "Instantaneous Power Draw                       : 16.59 W",
   "GPU Ceiling Power Limit",
   "Current Power Limit                        : 120.00 W",
   "Requested Power Limit                      : N/A",
   "Default Power Limit                        : 95.00 W",
   "Min Power Limit                                : 5.00 W",
   "Max Power Limit                                : 175.00 W",
   "Average Power Draw                             : N/A",
   "Instantaneous Power Draw                       : N/A",
   "Average Power Draw                             : N/A",
   "Instantaneous Power Draw                       : N/A",
   "Current Power Limit                            : N/A",
   "Requested Power Limit                          : N/A",
   "Default Power Limit                            : N/A",
   "Min Power Limit                                : N/A",
   "Max Power Limit                                : N/A",
   "Graphics                                       : 180 MHz",
   "SM                                             : 180 MHz",
   "Memory                                         : 9001 MHz",
   "Graphics                                       : Requested functionality has been deprecated",
   "Memory                                         : Requested functionality has been deprecated",
   "Graphics                                       : Requested functionality has been deprecated",
   "Memory                                         : Requested functionality has been deprecated",
   "Memory                                         : N/A",
   "Graphics                                       : 3090 MHz",
   "SM                                             : 3090 MHz",
   "Memory                                         : 14001 MHz",
   "Graphics                                       : N/A"
  ]
 }
}
```

### Limit change 1: 35 W → 55 W at 2026-12-09T22:46:01.397Z

- bracketed between t = 116.327 s and 116.376 s (uncertainty 0.049 s); 96.49 s after load start
- response to 90 % of the new level (s): {'power_w': 0.0, 'sm_clock_mhz': 0.0, 'mem_clock_mhz': 0.0}

```json
{
 "before_window": {
  "t": [
   106.33,
   116.33
  ],
  "samples": 200,
  "power_w": 34.97,
  "power_limit_w": 35.0,
  "sm_clock_mhz": 517.0,
  "mem_clock_mhz": 810.0,
  "temp_c": 41.0,
  "util_gpu_pct": 95.0,
  "pstate": 5.0,
  "power_over_limit_median": 0.999,
  "frac_at_limit": 0.85
 },
 "after_window": {
  "t": [
   116.38,
   116.48
  ],
  "samples": 1,
  "power_w": 23.67,
  "power_limit_w": 55.0,
  "sm_clock_mhz": 510.0,
  "mem_clock_mhz": 9001.0,
  "temp_c": 39.0,
  "util_gpu_pct": 94.0,
  "pstate": 4.0,
  "power_over_limit_median": 0.43,
  "frac_at_limit": 0.0
 },
 "events_before": [
  {
   "t": 116.376,
   "signal": "pstate",
   "from": 5,
   "to": 4
  }
 ],
 "events_after": [],
 "host_state": []
}
```

### Limit change 2: 55 W → 95 W at 2026-12-09T22:46:01.548Z

- bracketed between t = 116.477 s and 116.527 s (uncertainty 0.05 s); 96.64 s after load start
- response to 90 % of the new level (s): {'power_w': 0.0, 'sm_clock_mhz': 0.0, 'mem_clock_mhz': 0.0}

```json
{
 "before_window": {
  "t": [
   106.48,
   116.48
  ],
  "samples": 199,
  "power_w": 34.97,
  "power_limit_w": 35.0,
  "sm_clock_mhz": 517.0,
  "mem_clock_mhz": 810.0,
  "temp_c": 41.0,
  "util_gpu_pct": 95.0,
  "pstate": 5.0,
  "power_over_limit_median": 0.999,
  "frac_at_limit": 0.839
 },
 "after_window": {
  "t": [
   116.53,
   116.58
  ],
  "samples": 1,
  "power_w": 79.16,
  "power_limit_w": 95.0,
  "sm_clock_mhz": 495.0,
  "mem_clock_mhz": 9001.0,
  "temp_c": 39.0,
  "util_gpu_pct": 94.0,
  "pstate": 4.0,
  "power_over_limit_median": 0.833,
  "frac_at_limit": 0.0
 },
 "events_before": [
  {
   "t": 116.376,
   "signal": "pstate",
   "from": 5,
   "to": 4
  }
 ],
 "events_after": [],
 "host_state": []
}
```

### Limit change 3: 95 W → 120 W at 2026-12-09T22:46:01.648Z

- bracketed between t = 116.577 s and 116.627 s (uncertainty 0.05 s); 96.74 s after load start
- response to 90 % of the new level (s): {'power_w': 0.05, 'sm_clock_mhz': 0.35, 'mem_clock_mhz': 0.0}

```json
{
 "before_window": {
  "t": [
   106.58,
   116.58
  ],
  "samples": 199,
  "power_w": 34.97,
  "power_limit_w": 35.0,
  "sm_clock_mhz": 517.0,
  "mem_clock_mhz": 810.0,
  "temp_c": 41.0,
  "util_gpu_pct": 95.0,
  "pstate": 5.0,
  "power_over_limit_median": 0.999,
  "frac_at_limit": 0.829
 },
 "after_window": {
  "t": [
   116.63,
   126.63
  ],
  "samples": 201,
  "power_w": 119.74,
  "power_limit_w": 120.0,
  "sm_clock_mhz": 1890.0,
  "mem_clock_mhz": 9001.0,
  "temp_c": 50.0,
  "util_gpu_pct": 95.0,
  "pstate": 4.0,
  "power_over_limit_median": 0.998,
  "frac_at_limit": 0.995
 },
 "events_before": [
  {
   "t": 116.376,
   "signal": "pstate",
   "from": 5,
   "to": 4
  }
 ],
 "events_after": [
  {
   "t": 116.677,
   "signal": "pstate",
   "from": 4,
   "to": 2
  },
  {
   "t": 117.427,
   "signal": "pstate",
   "from": 2,
   "to": 4
  },
  {
   "t": 124.577,
   "signal": "pstate",
   "from": 4,
   "to": 2
  },
  {
   "t": 125.177,
   "signal": "pstate",
   "from": 2,
   "to": 4
  }
 ],
 "host_state": []
}
```

## 20261209T224644Z_battery_balanced

```json
{
 "name": "20261209T224644Z_battery_balanced",
 "label_typed_by_user": "battery_balanced",
 "t_wall_start": "2026-12-09T22:46:44.922Z",
 "t_wall_end": "2026-12-09T22:49:10.010Z",
 "duration_s": 145.09,
 "samples": 2901,
 "sample_interval_ms": {
  "median": 50.0,
  "max": 84.2
 },
 "load_start_s": 20.0,
 "static": {
  "name": "NVIDIA GeForce RTX 5090 Laptop GPU",
  "driver": "610.88",
  "power_limit_default_w": 95.0,
  "power_limit_range_w": [
   5.0,
   175.0
  ],
  "max_sm_clock_mhz": 3090
 },
 "limit_first": 120.0,
 "limit_last": 120.0,
 "limit_values_s": {
  "120.0": 145.05
 },
 "host_state_records": 0,
 "idle": {
  "t": [
   0,
   20.0
  ],
  "samples": 400,
  "power_w": 8.06,
  "power_limit_w": 120.0,
  "sm_clock_mhz": 180.0,
  "mem_clock_mhz": 405.0,
  "temp_c": 42.0,
  "util_gpu_pct": 0.0,
  "pstate": 8.0,
  "power_over_limit_median": 0.067,
  "frac_at_limit": 0.0
 },
 "load": {
  "t": [
   25.0,
   146.09
  ],
  "samples": 2401,
  "power_w": 119.78,
  "power_limit_w": 120.0,
  "sm_clock_mhz": 1867.0,
  "mem_clock_mhz": 9001.0,
  "temp_c": 60.0,
  "util_gpu_pct": 96.0,
  "pstate": 4.0,
  "power_over_limit_median": 0.998,
  "frac_at_limit": 0.968
 },
 "nvidia_smi": {
  "before": [
   "Performance State                                  : P8",
   "Clocks Event Reasons",
   "SW Power Cap                                   : Not Active",
   "HW Slowdown                                    : Not Active",
   "HW Thermal Slowdown                        : Not Active",
   "HW Power Brake Slowdown                    : Not Active",
   "SW Thermal Slowdown                            : Not Active",
   "Clocks Event Reasons Counters",
   "SW Power Capping                               : 134629708 us",
   "SW Thermal Slowdown                            : 134629708 us",
   "HW Thermal Slowdown                            : 0 us",
   "Average Power Draw                             : 7.71 W",
   "Instantaneous Power Draw                       : 7.48 W",
   "GPU Ceiling Power Limit",
   "Current Power Limit                        : 120.00 W",
   "Requested Power Limit                      : N/A",
   "Default Power Limit                        : 95.00 W",
   "Min Power Limit                                : 5.00 W",
   "Max Power Limit                                : 175.00 W",
   "Average Power Draw                             : N/A",
   "Instantaneous Power Draw                       : N/A",
   "Average Power Draw                             : N/A",
   "Instantaneous Power Draw                       : N/A",
   "Current Power Limit                            : N/A",
   "Requested Power Limit                          : N/A",
   "Default Power Limit                            : N/A",
   "Min Power Limit                                : N/A",
   "Max Power Limit                                : N/A",
   "Graphics                                       : 180 MHz",
   "SM                                             : 180 MHz",
   "Memory                                         : 405 MHz",
   "Graphics                                       : Requested functionality has been deprecated",
   "Memory                                         : Requested functionality has been deprecated",
   "Graphics                                       : Requested functionality has been deprecated",
   "Memory                                         : Requested functionality has been deprecated",
   "Memory                                         : N/A",
   "Graphics                                       : 3090 MHz",
   "SM                                             : 3090 MHz",
   "Memory                                         : 14001 MHz",
   "Graphics                                       : N/A"
  ],
  "after": [
   "Performance State                                  : P5",
   "Clocks Event Reasons",
   "SW Power Cap                                   : Not Active",
   "HW Slowdown                                    : Not Active",
   "HW Thermal Slowdown                        : Not Active",
   "HW Power Brake Slowdown                    : Not Active",
   "SW Thermal Slowdown                            : Not Active",
   "Clocks Event Reasons Counters",
   "SW Power Capping                               : 160153233 us",
   "SW Thermal Slowdown                            : 159823571 us",
   "HW Thermal Slowdown                            : 0 us",
   "Average Power Draw                             : 13.84 W",
   "Instantaneous Power Draw                       : 14.03 W",
   "GPU Ceiling Power Limit",
   "Current Power Limit                        : 120.00 W",
   "Requested Power Limit                      : N/A",
   "Default Power Limit                        : 95.00 W",
   "Min Power Limit                                : 5.00 W",
   "Max Power Limit                                : 175.00 W",
   "Average Power Draw                             : N/A",
   "Instantaneous Power Draw                       : N/A",
   "Average Power Draw                             : N/A",
   "Instantaneous Power Draw                       : N/A",
   "Current Power Limit                            : N/A",
   "Requested Power Limit                          : N/A",
   "Default Power Limit                            : N/A",
   "Min Power Limit                                : N/A",
   "Max Power Limit                                : N/A",
   "Graphics                                       : 180 MHz",
   "SM                                             : 180 MHz",
   "Memory                                         : 810 MHz",
   "Graphics                                       : Requested functionality has been deprecated",
   "Memory                                         : Requested functionality has been deprecated",
   "Graphics                                       : Requested functionality has been deprecated",
   "Memory                                         : Requested functionality has been deprecated",
   "Memory                                         : N/A",
   "Graphics                                       : 3090 MHz",
   "SM                                             : 3090 MHz",
   "Memory                                         : 14001 MHz",
   "Graphics                                       : N/A"
  ]
 }
}
```

![20261209T224128Z_ac_best-performance.png](20261209T224128Z_ac_best-performance.png)
![20261209T224403Z_ac_balanced.png](20261209T224403Z_ac_balanced.png)
![20261209T224644Z_battery_balanced.png](20261209T224644Z_battery_balanced.png)
