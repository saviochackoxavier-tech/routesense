# Task 05 — Accuracy of Asha's First Pickup ETA

**Input:** `data/processed/deliveries_clean.csv`, filtered to `eligible_for_eta_eval == True` (n = 95)
**Authoritative metrics:** `outputs/metrics_summary.json`
**Analysis script:** `src/04_analyze_eta.py`
**Charts:** `outputs/figures/`
**Raw SHA-256:** `8040b6651230a61bbe97266ff2b45eef0e10f89218641e0d5cdf82d9284721c7` (unchanged)

**Synthetic data notice:** All rows use `data_origin = "synthetic_simulated"`. These results test Asha's pickup ETA formula against the documented simulation assumptions, not real customer logs.

## Plain-English Answer First

**Can customers rely on that first estimate? Partly.**

For **67 of 95** eligible trips (**70.53%**), the parcel arrived within ±5 minutes of the first ETA. For **28 of 95** trips (**29.47%**), the parcel arrived more than 5 minutes late. For **0 of 95** trips (**0.0%**), the parcel arrived more than 5 minutes early.

The median trip arrived **3.0 minutes late**, and the mean error was **5.62 minutes late**. The mean absolute error (MAE) was **6.04 minutes**, with a median absolute error of **3.0 minutes**.

**What this means for customers:** the first ETA is a useful guide. Most trips arrive close to it. But 29.47% of trips arrive more than 5 minutes late, so customers should not treat the first ETA as a firm promise.

## Headline Metrics

| Metric | Value |
|---|---:|
| Eligible trips (`n`) | 95 |
| Mean error / bias (minutes) | 5.62 |
| Median error (minutes) | 3.0 |
| Mean absolute error / MAE (minutes) | 6.04 |
| Median absolute error (minutes) | 3.0 |
| Within ±5 minutes — count | 67 |
| Within ±5 minutes — share | 70.53% |
| Late (> +5 minutes) — count | 28 |
| Late (> +5 minutes) — share | 29.47% |
| Early (< −5 minutes) — count | 0 |
| Early (< −5 minutes) — share | 0.0% |

**Why the mean is higher than the median:** the mean error (5.62 minutes) is above the median error (3.0 minutes) because **4** flagged extreme outliers have very large positive errors. The median shows the typical trip. The mean is pulled upward by this extreme late tail.

**Count check:** `67 + 28 + 0 = 95`. The shares add to 100% within rounding.

## Segment Breakdowns

All segment metrics use the same 95 eligible trips. A positive bias means the parcel arrived later than the first ETA.

### By Area

| Segment | n | Small-sample warning (`n < 10`) | Mean error / bias (min) | Median error (min) | MAE (min) | Within ±5 min (%) |
|---|---:|---|---:|---:|---:|---:|
| Edappally | 54 | False | 6.26 | 4.0 | 6.41 | 61.11% |
| Kakkanad | 41 | False | 4.78 | 3.0 | 5.56 | 82.93% |

### By Delivery Method

| Segment | n | Small-sample warning (`n < 10`) | Mean error / bias (min) | Median error (min) | MAE (min) | Within ±5 min (%) |
|---|---:|---|---:|---:|---:|---:|
| scooter | 65 | False | 5.28 | 3.0 | 5.77 | 78.46% |
| bicycle | 30 | False | 6.37 | 5.0 | 6.63 | 53.33% |

### By Pickup Time Bucket

| Segment | n | Small-sample warning (`n < 10`) | Mean error / bias (min) | Median error (min) | MAE (min) | Within ±5 min (%) |
|---|---:|---|---:|---:|---:|---:|
| off_peak | 54 | False | 3.72 | 3.0 | 4.2 | 77.78% |
| peak | 41 | False | 8.12 | 4.0 | 8.46 | 60.98% |

### By Weather Condition

| Segment | n | Small-sample warning (`n < 10`) | Mean error / bias (min) | Median error (min) | MAE (min) | Within ±5 min (%) |
|---|---:|---|---:|---:|---:|---:|
| clear | 69 | False | 3.46 | 3.0 | 4.04 | 73.91% |
| rain | 26 | False | 11.35 | 5.0 | 11.35 | 61.54% |

**Small-sample check:** No segment has `n < 10`, so no small-sample warning is raised in any table.

## Charts and What to Look For

![Figure 1 — Distribution of ETA error](../outputs/figures/01_error_distribution.png)

**Figure 1 — Distribution of ETA error.** What to look for: most trips cluster near zero, while a small tail of extreme late trips stretches far to the right. The vertical lines mark exact prediction and the ±5 minute tolerance.

![Figure 2 — Actual duration vs. first ETA](../outputs/figures/02_actual_vs_first_eta.png)

**Figure 2 — Actual duration vs. first ETA.** What to look for: points on the dashed line match the first ETA exactly; points above it arrived late. Red X marks show the extreme outliers.

![Figure 3 — MAE by area and delivery method](../outputs/figures/03_mae_by_area_and_method.png)

**Figure 3 — MAE by area and delivery method.** What to look for: higher bars mean larger typical error. Compare scooter and bicycle within each area.

![Figure 4 — Bias by time bucket and weather](../outputs/figures/04_bias_by_time_and_weather.png)

**Figure 4 — Bias by time bucket and weather.** What to look for: bars above zero mean parcels arrived later than promised. Compare clear and rain within each pickup time bucket.

## Honesty Note

These metrics evaluate Asha's pickup ETA formula against our documented simulation assumptions. They do **not** come from real customer logs. As described in `docs/DATA_DICTIONARY.md`, the simulated actual duration adds unmodeled delays and noise to the first ETA, and extreme outliers add a large delay. The results are therefore a controlled L0 check of the formula, not proof of real-world performance.
