# Single point of truth - how many pictures before it stops memorising

Source: state\diagnostics\kg35\ladder.jsonl (70 rows). Finding is the study's AUC (0.5 chance, 1.0 perfect).
Held = pictures of the same figure it never saw. Alarm = its score on a figure it never met (lower is better).

| pictures | depth | seeds | taught | held | gap | alarm | void |
|---|---|---|---|---|---|---|---|
| 1 pictures, decay 0.0, 1 nodes | 10 | 2 | 0.805 | 0.518 | +0.287 | -0.110 | -0.149 |
| 1 pictures, decay 0.0, 1 nodes | 32 | 2 | 0.863 | 0.544 | +0.319 | -0.155 | -0.345 |
| 1 pictures, decay 0.0, 1 nodes | 100 | 2 | 0.995 | 0.585 | +0.409 | -0.466 | -0.763 |
| 1 pictures, decay 0.0, 1 nodes | 316 | 2 | 0.999 | 0.553 | +0.446 | -0.792 | -0.976 |
| 1 pictures, decay 0.0, 1 nodes | 1000 | 2 | 1.000 | 0.526 | +0.474 | -0.835 | -0.992 |
| 2 pictures, decay 0.0, 1 nodes | 10 | 2 | 0.890 | 0.538 | +0.352 | -0.036 | -0.139 |
| 2 pictures, decay 0.0, 1 nodes | 32 | 2 | 0.930 | 0.514 | +0.416 | -0.117 | -0.320 |
| 2 pictures, decay 0.0, 1 nodes | 100 | 2 | 0.994 | 0.531 | +0.463 | -0.372 | -0.805 |
| 2 pictures, decay 0.0, 1 nodes | 316 | 2 | 0.999 | 0.528 | +0.470 | -0.708 | -0.972 |
| 2 pictures, decay 0.0, 1 nodes | 1000 | 2 | 0.999 | 0.582 | +0.417 | -0.770 | -0.991 |
| 4 pictures, decay 0.0, 1 nodes | 10 | 2 | 0.639 | 0.722 | -0.083 | +0.007 | -0.107 |
| 4 pictures, decay 0.0, 1 nodes | 32 | 2 | 0.694 | 0.791 | -0.097 | -0.001 | -0.262 |
| 4 pictures, decay 0.0, 1 nodes | 100 | 2 | 0.778 | 0.827 | -0.049 | +0.021 | -0.429 |
| 4 pictures, decay 0.0, 1 nodes | 316 | 2 | 0.881 | 0.811 | +0.070 | -0.293 | -0.633 |
| 4 pictures, decay 0.0, 1 nodes | 1000 | 2 | 0.998 | 0.904 | +0.093 | -0.330 | -0.701 |
| 8 pictures, decay 0.0, 1 nodes | 10 | 2 | 0.704 | 0.703 | +0.001 | +0.008 | -0.094 |
| 8 pictures, decay 0.0, 1 nodes | 32 | 2 | 0.779 | 0.787 | -0.008 | -0.007 | -0.259 |
| 8 pictures, decay 0.0, 1 nodes | 100 | 2 | 0.975 | 0.922 | +0.053 | +0.080 | -0.560 |
| 8 pictures, decay 0.0, 1 nodes | 316 | 2 | 0.992 | 0.949 | +0.043 | -0.203 | -0.876 |
| 8 pictures, decay 0.0, 1 nodes | 1000 | 2 | 0.993 | 0.967 | +0.026 | -0.301 | -0.938 |
| 16 pictures, decay 0.0, 1 nodes | 10 | 2 | 0.661 | 0.652 | +0.009 | -0.061 | -0.129 |
| 16 pictures, decay 0.0, 1 nodes | 32 | 2 | 0.762 | 0.737 | +0.025 | -0.069 | -0.219 |
| 16 pictures, decay 0.0, 1 nodes | 100 | 2 | 0.975 | 0.934 | +0.040 | +0.254 | -0.525 |
| 16 pictures, decay 0.0, 1 nodes | 316 | 2 | 0.970 | 0.951 | +0.018 | +0.043 | -0.676 |
| 16 pictures, decay 0.0, 1 nodes | 1000 | 2 | 0.981 | 0.951 | +0.031 | +0.346 | -0.721 |
| 64 pictures, decay 0.0, 1 nodes | 10 | 2 | 0.661 | 0.652 | +0.009 | -0.061 | -0.129 |
| 64 pictures, decay 0.0, 1 nodes | 32 | 2 | 0.753 | 0.782 | -0.029 | -0.014 | -0.200 |
| 64 pictures, decay 0.0, 1 nodes | 100 | 2 | 0.979 | 0.951 | +0.028 | +0.110 | -0.535 |
| 64 pictures, decay 0.0, 1 nodes | 316 | 2 | 0.982 | 0.955 | +0.027 | +0.161 | -0.707 |
| 64 pictures, decay 0.0, 1 nodes | 1000 | 2 | 0.988 | 0.969 | +0.019 | -0.056 | -0.834 |
| all new pictures, decay 0.0, 1 nodes | 10 | 2 | 0.661 | 0.652 | +0.009 | -0.061 | -0.129 |
| all new pictures, decay 0.0, 1 nodes | 32 | 2 | 0.753 | 0.782 | -0.029 | -0.014 | -0.200 |
| all new pictures, decay 0.0, 1 nodes | 100 | 2 | 0.970 | 0.964 | +0.006 | -0.023 | -0.613 |
| all new pictures, decay 0.0, 1 nodes | 316 | 2 | 0.962 | 0.937 | +0.025 | +0.201 | -0.548 |
| all new pictures, decay 0.0, 1 nodes | 1000 | 2 | 0.982 | 0.951 | +0.031 | +0.165 | -0.726 |

## Best depth per number of pictures

- 1 pictures, decay 0.0, 1 nodes: {"best_depth": 100, "held_best": 0.585, "held_deepest": 0.526, "taught_best": 0.995, "taught_deepest": 1.0, "alarm_best": -0.466, "alarm_deepest": -0.835, "deepest": 1000, "memorised_at": 100, "generalised_at": null, "times_longer": null}
- 2 pictures, decay 0.0, 1 nodes: {"best_depth": 1000, "held_best": 0.582, "held_deepest": 0.582, "taught_best": 0.999, "taught_deepest": 0.999, "alarm_best": -0.77, "alarm_deepest": -0.77, "deepest": 1000, "memorised_at": 100, "generalised_at": null, "times_longer": null}
- 4 pictures, decay 0.0, 1 nodes: {"best_depth": 1000, "held_best": 0.904, "held_deepest": 0.904, "taught_best": 0.998, "taught_deepest": 0.998, "alarm_best": -0.33, "alarm_deepest": -0.33, "deepest": 1000, "memorised_at": 1000, "generalised_at": 32, "times_longer": 0.0}
- 8 pictures, decay 0.0, 1 nodes: {"best_depth": 1000, "held_best": 0.967, "held_deepest": 0.967, "taught_best": 0.993, "taught_deepest": 0.993, "alarm_best": -0.301, "alarm_deepest": -0.301, "deepest": 1000, "memorised_at": 100, "generalised_at": 32, "times_longer": 0.3}
- 16 pictures, decay 0.0, 1 nodes: {"best_depth": 316, "held_best": 0.951, "held_deepest": 0.951, "taught_best": 0.97, "taught_deepest": 0.981, "alarm_best": 0.043, "alarm_deepest": 0.346, "deepest": 1000, "memorised_at": 100, "generalised_at": 100, "times_longer": 1.0}
- 64 pictures, decay 0.0, 1 nodes: {"best_depth": 1000, "held_best": 0.969, "held_deepest": 0.969, "taught_best": 0.988, "taught_deepest": 0.988, "alarm_best": -0.056, "alarm_deepest": -0.056, "deepest": 1000, "memorised_at": 100, "generalised_at": 32, "times_longer": 0.3}
- all new pictures, decay 0.0, 1 nodes: {"best_depth": 100, "held_best": 0.964, "held_deepest": 0.951, "taught_best": 0.97, "taught_deepest": 0.982, "alarm_best": -0.023, "alarm_deepest": 0.165, "deepest": 1000, "memorised_at": 100, "generalised_at": 32, "times_longer": 0.3}