# Task 06 — Stress Test: Does the ETA Conclusion Hold?

**Input:** `data/processed/deliveries_clean.csv`, filtered to `eligible_for_eta_eval == True`
**Authoritative metrics:** `outputs/metrics_summary.json` → `stress_test`
**Analysis script:** `src/04_analyze_eta.py`
**Buffer chart:** `outputs/figures/05_buffer_comparison.png`

**Synthetic data notice:** All rows use `data_origin = "synthetic_simulated"`. These stress tests check the Loop 5 conclusion under the documented simulation assumptions, not real customer logs.

## Verdict Up Front

**Does "ETA is systematically optimistic" survive without the outliers? Yes.**

- With outliers (`n = 95`): `mean_error_bias = 5.62`, `median_error = 3.0`, `mae = 6.04`, `count_late_gt_5min = 28` (`29.47%`), and `count_early_lt_minus_5min = 0` (`0.0%`).
- Without outliers (`n = 91`): `mean_error_bias = 3.85`, `median_error = 3.0`, `mae = 4.29`, `count_late_gt_5min = 24` (`26.37%`), and `count_early_lt_minus_5min = 0` (`0.0%`).

The outliers make the bias larger, but they do not create its direction. Even without the outliers, the mean error and median error stay positive. More trips arrive later than promised than earlier than promised. The first ETA still tends to be optimistic.

## Test 1 — With Outliers vs. Without Outliers

| Metric | With outliers (`n = 95`) | Without outliers (`n = 91`) |
|---|---:|---:|
| `n` | 95 | 91 |
| `mean_error_bias` | 5.62 | 3.85 |
| `median_error` | 3.0 | 3.0 |
| `mae` | 6.04 | 4.29 |
| `median_absolute_error` | 3.0 | 3.0 |
| `count_within_5min` | 67 | 67 |
| `pct_within_5min` | 70.53 | 73.63 |
| `count_late_gt_5min` | 28 | 24 |
| `pct_late_gt_5min` | 29.47 | 26.37 |
| `count_early_lt_minus_5min` | 0 | 0 |
| `pct_early_lt_minus_5min` | 0.0 | 0.0 |

## Test 2 — Mean vs. Median and Outlier Effect

Exact flagged outlier trips from `data/processed/deliveries_clean.csv`:

| trip_id | area | delivery_method | time_bucket | weather_condition | first_eta_minutes | actual_duration_minutes | eta_error_minutes |
|---|---|---|---|---|---:|---:|---:|
| RS-0014 | Edappally | scooter | peak | rain | 34 | 83 | 49 |
| RS-0041 | Kakkanad | scooter | peak | rain | 17 | 72 | 55 |
| RS-0072 | Edappally | scooter | peak | rain | 32 | 69 | 37 |
| RS-0104 | Kakkanad | bicycle | peak | rain | 26 | 69 | 43 |

**Mean vs. median effect:** the `4` flagged outlier trips are included here. With them, the mean-minus-median gap is `2.62` minutes (`5.62 - 3.0`). Without the outliers, the gap falls to `0.85` minutes (`3.85 - 3.0`). The outliers increase the mean-minus-median gap by `1.77` minutes. This is why the with-outlier mean sits above the median, while the without-outlier mean is closer to the median.

## Test 3 — Worst vs. Best Subgroup + Rain `bias == MAE` Check

| Segment group | Segment | n | mean_error_bias | mae | pct_within_5min |
|---|---|---:|---:|---:|---:|
| `weather_condition` | rain | 26 | 11.35 | 11.35 | 61.54 |
| `weather_condition` | clear | 69 | 3.46 | 4.04 | 73.91 |
| `time_bucket` | peak | 41 | 8.12 | 8.46 | 60.98 |
| `time_bucket` | off_peak | 54 | 3.72 | 4.2 | 77.78 |
| `delivery_method` | bicycle | 30 | 6.37 | 6.63 | 53.33 |
| `delivery_method` | scooter | 65 | 5.28 | 5.77 | 78.46 |
| `area` | Edappally | 54 | 6.26 | 6.41 | 61.11 |
| `area` | Kakkanad | 41 | 4.78 | 5.56 | 82.93 |

### Rain `bias == MAE` check

- `mean_error_bias` for rain: `11.35` minutes.
- `mae` for rain: `11.35` minutes.
- `bias_equals_mae`: `True`.
- Rain trips with `eta_error_minutes < 0`: `0` out of `26`.
- Minimum `eta_error_minutes` among rain trips: `0.0` minutes (RS-0078).

**Why bias equals MAE for rain:** MAE is the mean of absolute errors. No rain trip has a negative error. Therefore every absolute error equals the error itself, and the mean error equals the MAE exactly.

### Outlier concentration across subgroups

| Segment group | Segment | Extreme outliers |
|---|---|---:|
| `area` | Edappally | 2 |
| `area` | Kakkanad | 2 |
| `delivery_method` | scooter | 3 |
| `delivery_method` | bicycle | 1 |
| `time_bucket` | off_peak | 0 |
| `time_bucket` | peak | 4 |
| `weather_condition` | clear | 0 |
| `weather_condition` | rain | 4 |

Total extreme outliers: `4`. The `rain` subgroup contains `4` of `4` outliers, and the `peak` subgroup contains `4` of `4`. The outliers cluster in `rain` and `peak`, while they split across areas and delivery methods.

## Test 4 — What-If Buffer Test

Applied to all `n = 95` eligible trips. The targeted option adds `+3` minutes only when `time_bucket == "peak"` OR `weather_condition == "rain"` OR `delivery_method == "bicycle"`; it does not stack.

| Option | n | mean_error_bias | median_error | mae | count_within_5min | pct_within_5min | count_late_gt_5min | pct_late_gt_5min | count_early_lt_minus_5min | pct_early_lt_minus_5min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 95 | 5.62 | 3.0 | 6.04 | 67 | 70.53 | 28 | 29.47 | 0 | 0.0 |
| +3 Universal | 95 | 2.62 | 0.0 | 4.71 | 76 | 80.0 | 16 | 16.84 | 3 | 3.16 |
| +5 Universal | 95 | 0.62 | -2.0 | 4.96 | 74 | 77.89 | 12 | 12.63 | 9 | 9.47 |
| +3 Targeted | 95 | 3.57 | 2.0 | 5.15 | 73 | 76.84 | 20 | 21.05 | 2 | 2.11 |

**Best option on this simulated dataset: Universal +3 min.** It has the highest share within ±5 minutes (`80.0%`) and the lowest MAE (`4.71` minutes) among the buffer options.

**Trade-off:** against Baseline, late trips fall from `28` (`29.47%`) to `16` (`16.84%`). But trips more than 5 minutes early rise from `0` (`0.0%`) to `3` (`3.16%`). The promise becomes better centered, but some customers get an ETA longer than needed.

Universal `+5 min` lowers late trips further to `12` (`12.63%`), but raises early trips to `9` (`9.47%`), with a higher MAE (`4.96` minutes) and a lower within share (`77.89%`). Targeted `+3 min` gives `76.84%` within ±5 minutes, `21.05%` late, and `2.11%` early.

*This buffer test is evaluated on simulated L0 data—it is not proven on real customer deliveries.*

![Figure 5 — Buffer comparison](../outputs/figures/05_buffer_comparison.png)

**Figure 5 — Buffer comparison.** What to look for: compare the green, red, and amber bars across the four options. The best option has the tallest green bar and a low red bar, but its amber bar is not zero.

## Limitations

These findings use `n = 95` simulated Kochi trips with `data_origin = "synthetic_simulated"`. The actual durations follow the documented unmodeled-delay assumption in `docs/DATA_DICTIONARY.md`. The stress tests show how the formula behaves under that assumption. They do not prove real-world performance. The buffer test is not proven on real customer deliveries.
