# RouteSense — Delivery Intelligence AI

## Level L0: Foundation & Dataset Preparation

| Metadata | Value |
|---|---|
| Project | AI Super 20 — Quasar \| Route Sense - Delivery Intelligence AI |
| Level | L0 — Foundation & Dataset Preparation |
| Author | Savio Chacko Xavier |
| City / scope | Kochi, India — Edappally and Kakkanad, scooter and bicycle |
| Observation window | 2026-11-02 to 2026-11-15 (14 days, IST, UTC+05:30) |
| Data origin | `synthetic_simulated` (120 raw rows, 116 unique simulated trips) |
| Raw SHA-256 | `8040b6651230a61bbe97266ff2b45eef0e10f89218641e0d5cdf82d9284721c7` |
| Single source of truth | `outputs/metrics_summary.json` |
| Run command | `python src/run_all.py` |
| Submission status | Complete for L0; not yet submitted |

**Honest synthetic notice:** Every record in this study has `data_origin = "synthetic_simulated"`. The trips are simulated from local Kochi patterns. They are not real customer orders, riders, or parcels. L0 tests Asha's pickup ETA formula against documented simulation assumptions, not against real customer data.

---

## 01 Objective

Asha is a delivery dispatcher in Kochi. At pickup, she gives the customer a first ETA in minutes from pickup. The customer plans around that number. If the parcel arrives much later, trust drops. If the promise is too generous, customers wait unnecessarily.

**Asha's core question:**

> "At pickup, Asha gives customers a first ETA in minutes from pickup. Can customers rely on that first estimate? What, if anything, should Asha change on the 1. Pickup or 2. First ETA?"

**Plain-English answer:** Customers can partly rely on the first ETA, but it is **systematically optimistic**. On `n = 95` eligible simulated trips, `67` (`70.53%`) arrive within ±5 minutes, `28` (`29.47%`) arrive more than 5 minutes late, and `0` (`0.0%`) arrive more than 5 minutes early. The mean error is `+5.62` minutes, the median error is `+3.0` minutes, and the MAE is `6.04` minutes. **Asha should add a Universal +3 min buffer to the first pickup ETA**, after validating it on real data in L1.

**How success is defined for L0:**

1. **Reproducible audit.** Anyone can re-run `python src/run_all.py` on the locked raw file and get the same outputs. The raw file is read-only and checksum-locked.
2. **Clear accuracy metrics.** Bias, median error, MAE, and the within ±5 minute share are stated for the eligible trips, with no hidden rows.
3. **Stress-tested recommendation.** The answer must survive an outlier test and a buffer comparison before Asha acts on it.

---

## 02 Approach

The pipeline is a one-way flow. Raw data is read-only. Every change is logged.

```text
data/raw/deliveries_raw.csv (120 rows, locked SHA-256, read only)
        │
        ▼
02_audit_records.py  →  docs/TASK_03_ANOMALY_AUDIT.md
        │               (find duplicates, conflicts, missing times, impossible durations, outliers)
        ▼
03_clean_dataset.py  →  data/processed/deliveries_clean.csv (116 rows)
        │               data/processed/cleaning_log.csv (35 rows)
        │               (remove 4 exact duplicates only; flag every other issue)
        ▼
04_analyze_eta.py    →  outputs/metrics_summary.json
        │               docs/TASK_05_ACCURACY_REPORT.md
        │               docs/TASK_06_STRESS_TEST.md
        │               outputs/figures/01..05.png
        │               (filter to eligible_for_eta_eval == True, n = 95;
        │                accuracy metrics + 4 stress tests + buffer comparison)
        ▼
07 Recommendations   →  docs/TASK_07_RECOMMENDATION.md
                       docs/TECHNICAL_DOCUMENT.md, VIDEO_WALKTHROUGH_SCRIPT.md, INTERVIEW_QA.md
```

`src/run_all.py` runs the stages in order. **Safety rule:** if `data/raw/deliveries_raw.csv` exists, it is never regenerated; the script checks its SHA-256 equals `8040b6651230a61bbe97266ff2b45eef0e10f89218641e0d5cdf82d9284721c7` and aborts on any mismatch. `01_generate_dataset.py` runs only when the raw file is missing. The hash is checked again at the very end.

The report tables in `docs/TASK_05_ACCURACY_REPORT.md` and `docs/TASK_06_STRESS_TEST.md` are generated from the same metrics dictionary written to `outputs/metrics_summary.json`, so JSON and Markdown cannot drift apart.

**Why this approach fits the problem:** Asha's question is about one number — the first ETA — against one outcome — the real arrival. The pipeline keeps a full audit trail from raw row to reported metric, so every claim can be traced back to a trip ID. The stress tests answer the obvious doubt ("is this just four bad trips?") before any change is proposed.

---

## 03 Technical Decisions

### 3.1 Pickup-only ETA clock vs. order-to-delivery clock

| Option | What it measures | Why it was chosen or rejected |
|---|---|---|
| **Pickup-only clock (chosen)** | Minutes from `pickup_timestamp` to `actual_arrival_timestamp` | Matches Asha's promise. She speaks to the customer at pickup and gives a number from that moment. The clock and the promise use the same start point. |
| Order-to-delivery clock (rejected) | Minutes from `order_timestamp` to `actual_arrival_timestamp` | Adds a hidden wait before pickup that Asha does not control or promise. It would mix order backlog with travel time and hide the true travel error. |

Trade-off: the pickup-only clock ignores the time the customer waits before the rider reaches the pickup point. L0 accepts that gap, because Asha's promise starts at pickup.

### 3.2 Excluding 21 trips (`n = 95`) instead of imputing them

| Option | What it does | Why it was chosen or rejected |
|---|---|---|
| **Exclude the 21 ineligible trips (chosen)** | Keeps `95` trips with valid pickup time and valid actual arrival | Every remaining trip has a measured error. No value is invented, so no metric rests on a guess. |
| Impute missing or impossible times (rejected) | Fills `3` impossible durations and `2` missing timestamps with an estimate | Imputed values would enter the error math as if measured. The audit could no longer be traced to a raw row. |

Trade-off: the sample falls from `116` to `95`, which is smaller. The `21` excluded rows are still in `deliveries_clean.csv` with flags, and `16` of them are simply not completed (8 unfinished, 8 cancelled), so they carry no real arrival time to compare.

### 3.3 Universal `+3 min` buffer vs. targeted `+3 min` vs. `+5 min`

| Option | Within ±5 min | MAE (min) | Late > +5 min | Early < −5 min | Decision |
|---|---:|---:|---:|---:|---|
| Baseline (+0) | `70.53%` | `6.04` | `28` (`29.47%`) | `0` (`0.0%`) | Reference case. |
| **Universal `+3 min` (chosen)** | `80.0%` | `4.71` | `16` (`16.84%`) | `3` (`3.16%`) | Highest within-±5 share and lowest MAE. Only `3` early trips. |
| Universal `+5 min` (rejected) | `77.89%` | `4.96` | `12` (`12.63%`) | `9` (`9.47%`) | Fewer late trips, but `9` customers wait too long and the within share is lower. |
| Targeted `+3 min` (rejected) | `76.84%` | `5.15` | `20` (`21.05%`) | `2` (`2.11%`) | Rules add complexity and still score below the universal buffer. |

A universal buffer needs one rule for Asha to remember. The targeted rule meets peak, rain, or bicycle trips only, so it is harder to apply and it scores lower on the main metric. The extra `+2` minutes in the `+5` option overshoots and makes `9` trips early.

*This buffer test is evaluated on simulated L0 data—it is not proven on real customer deliveries.*

---

## 04 Implementation

### 4.1 What was built

| Script | Task | What it does | Main output |
|---|---|---|---|
| `src/01_generate_dataset.py` | 01 | Builds the raw synthetic dataset. Runs only if the raw CSV is missing. | `data/raw/deliveries_raw.csv` (120 rows) |
| `src/02_audit_records.py` | 03 | Finds duplicates, conflicting messages, missing timestamps, impossible durations, and outliers. | `docs/TASK_03_ANOMALY_AUDIT.md`, `outputs/audit_summary.json` |
| `src/03_clean_dataset.py` | 04 | Removes the 4 exact duplicates and flags every other issue. Writes an audit log. | `data/processed/deliveries_clean.csv` (116 rows), `data/processed/cleaning_log.csv` (35 rows) |
| `src/04_analyze_eta.py` | 05, 06 | Filters eligible trips, computes accuracy metrics, runs 4 stress tests, writes figures and the metrics JSON. | `outputs/metrics_summary.json`, `outputs/figures/01..05.png` |
| `src/run_all.py` | all | Runs the stages in order, protects the raw file by SHA-256, and re-checks the hash at the end. | Console PASS/FAIL lines, exit code 0 |

**Tools used:** Python 3 standard library (`csv`, `json`, `datetime`, `statistics`, `random`), `pandas` for tables, `numpy` for array math, and `matplotlib` for the five charts. Exact versions are pinned in `requirements.txt`.

**How the parts work together:** `run_all.py` calls the scripts in order. `02_audit_records.py` reads the raw CSV only. `03_clean_dataset.py` reads the raw CSV only, never the audit output, so cleaning is independent of the report. `04_analyze_eta.py` reads `deliveries_clean.csv` and writes one metrics dictionary to `outputs/metrics_summary.json`. Every Markdown table and every number in this document comes from that JSON file.

### 4.2 Dataset Summary

| Item | Value |
|---|---:|
| Raw rows (header excluded) | 120 |
| Unique simulated trips | 116 |
| Exact duplicate rows | 4 |
| Clean rows | 116 |
| Eligible for ETA evaluation | 95 |
| Not eligible | 21 |
| Time window | 14 days, 2026-11-02 to 2026-11-15 (IST) |
| Areas | Edappally, Kakkanad |
| Delivery methods | scooter, bicycle |
| Time buckets | off_peak, peak |
| Weather conditions | clear, rain |
| Random seed | 42 |

### 4.3 Pickup-Only First ETA Formula

```text
first_eta_minutes = round((distance_km / base_speed_kmh) * 60
                          + area_buffer + peak_buffer + weather_buffer)
```

| Input | Value | Known at pickup? |
|---|---|---|
| `base_speed_kmh` | `scooter = 25 km/h`, `bicycle = 12 km/h` | Yes: delivery method is known at pickup. |
| `area_buffer` | `Edappally = +3 min`, `Kakkanad = +0 min` | Yes: area is known at pickup. |
| `peak_buffer` | `peak = +5 min`, `off_peak = +0 min` | Yes: pickup clock is known at pickup. |
| `weather_buffer` | `rain = +4 min`, `clear = +0 min` | Yes: weather at pickup is known at pickup. |

Rounding is to the nearest whole minute with exact halves rounded up. The generator avoids exact half-minute ties, so paper rounding and Python `round()` agree on every row.

**No-leakage rule:** `first_eta_minutes` uses only `distance_km`, `delivery_method`, `area`, `time_bucket`, and `weather_condition`. It never uses `actual_arrival_timestamp`, `revised_eta_message`, `delivery_status`, `notes`, or any post-pickup event. All `120` raw rows match the formula.

### 4.4 Worked Manual Example — `RS-0002`

| Field | Raw value |
|---|---|
| `trip_id` | `RS-0002` |
| `area` | `Edappally` |
| `delivery_method` | `scooter` |
| `pickup_timestamp` | `2026-11-05 15:31:00` |
| `distance_km` | `7.6` |
| `time_bucket` | `off_peak` (15:31 is outside both peak windows) |
| `weather_condition` | `clear` |
| `first_eta_minutes` | `21` |
| `expected_arrival_timestamp` | `2026-11-05 15:52:00` |

Step-by-step paper calculation:

1. Base travel time: `(7.6 / 25) * 60 = 0.304 * 60 = 18.24` minutes
2. Area buffer for Edappally: `+3` minutes
3. Peak buffer for `off_peak`: `+0` minutes
4. Weather buffer for `clear`: `+0` minutes
5. Total before rounding: `18.24 + 3 + 0 + 0 = 21.24` minutes
6. Round to nearest whole minute: `21` minutes

Result: `first_eta_minutes = 21`. Pickup `15:31` plus `21` minutes is `15:52`. Both match the raw row. The actual arrival is `2026-11-05 15:55:00`: actual duration `24` minutes, ETA error `+3` minutes, within ±5 minutes.

### 4.5 Actual Duration Simulation Assumption (Disclosure)

The raw `actual_arrival_timestamp` was not simulated from an independent speed model. For normal completed trips, it starts from the pickup-time ETA and adds delay and noise:

```text
actual_duration = max(2, round_half_up(first_eta_minutes + unmodeled_delay_bias + noise))
```

- **Unmodeled delay bias:** base `+1.5` min for every trip; `Edappally +1.5`; `bicycle +2.0`; `peak +1.0`; `rain +1.5` (maximum stacked bias `+7.5` min before noise for Edappally + bicycle + peak + rain).
- **Noise:** `gauss(0.0, 3.0)` clipped to `[-8.0, +8.0]` minutes.
- **Outliers and impossible rows:** outlier trips add `randint(35, 55)` min; impossible trips place actual arrival `randint(5, 15)` min before pickup; unfinished and cancelled trips leave actual arrival blank.
- **Meaning:** the bias represents real delays that Asha's simple formula does not include: signal waiting, building/gate entry, customer handover, and parking.
- **Honest limitation statement:** *"Because these delays are built into the simulation, L0 findings test Asha's simple formula against these stated operational assumptions—not against real customer data. This is a documented limitation of the synthetic L0 dataset."*

---

## 05 Experiments

Two experiments were run. Every experiment uses the same `95` eligible trips and the same metrics function, so results are comparable.

| Experiment | What changed | What stayed constant |
|---|---|---|
| Outlier sensitivity test (Test 1, Test 2, Test 3) | The `4` extreme outliers (`RS-0014`, `RS-0041`, `RS-0072`, `RS-0104`) were removed, so `n = 91` instead of `n = 95`. | Raw file, cleaning rules, ETA formula, error definition, metrics function. |
| Buffer comparison (Test 4) | A buffer of `+0`, universal `+3`, targeted `+3`, or `+5` minutes was added to the first ETA. | The dataset stayed at `n = 95`. No row was added or removed. |

### Test 1 — With Outliers vs. Without Outliers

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

### Test 2 — Outlier Effect on Mean vs. Median

| trip_id | area | delivery_method | time_bucket | weather_condition | first_eta_minutes | actual_duration_minutes | eta_error_minutes |
|---|---|---|---|---|---:|---:|---:|
| RS-0014 | Edappally | scooter | peak | rain | 34 | 83 | 49 |
| RS-0041 | Kakkanad | scooter | peak | rain | 17 | 72 | 55 |
| RS-0072 | Edappally | scooter | peak | rain | 32 | 69 | 37 |
| RS-0104 | Kakkanad | bicycle | peak | rain | 26 | 69 | 43 |

- Mean-minus-median gap with outliers: `2.62` minutes (`5.62 − 3.0`).
- Mean-minus-median gap without outliers: `0.85` minutes (`3.85 − 3.0`).
- Gap increase from outliers: `1.77` minutes.
- Outlier concentration: `4` of `4` in `rain`, `4` of `4` in `peak`, `2` Edappally / `2` Kakkanad, `3` scooter / `1` bicycle.

### Test 3 — Worst vs. Best Subgroup + Rain `bias == MAE` Check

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

**Rain `bias == MAE` check:** `mean_error_bias = 11.35`, `mae = 11.35`, `bias_equals_mae = True`, rain trips with error `< 0` = `0` out of `26`, minimum rain error = `0.0` minutes (`RS-0078`). Because no rain error is negative, every absolute error equals the error itself, so bias equals MAE exactly.

### Test 4 — What-If Buffer Test

Applied to all `n = 95` eligible trips. Targeted +3 adds `+3` minutes only when `time_bucket == "peak"` OR `weather_condition == "rain"` OR `delivery_method == "bicycle"`; it does not stack.

| Option | n | mean_error_bias | median_error | mae | count_within_5min | pct_within_5min | count_late_gt_5min | pct_late_gt_5min | count_early_lt_minus_5min | pct_early_lt_minus_5min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 95 | 5.62 | 3.0 | 6.04 | 67 | 70.53 | 28 | 29.47 | 0 | 0.0 |
| +3 Universal | 95 | 2.62 | 0.0 | 4.71 | 76 | 80.0 | 16 | 16.84 | 3 | 3.16 |
| +5 Universal | 95 | 0.62 | -2.0 | 4.96 | 74 | 77.89 | 12 | 12.63 | 9 | 9.47 |
| +3 Targeted | 95 | 3.57 | 2.0 | 5.15 | 73 | 76.84 | 20 | 21.05 | 2 | 2.11 |

**Best option on this simulated dataset: Universal +3 min** (`best_option = "universal_plus_3"`), chosen by highest `pct_within_5min`, then lowest `mae`.

- Within ±5 minutes rises from `70.53%` (`67/95`) to `80.0%` (`76/95`).
- MAE falls from `6.04` to `4.71` minutes.
- Late trips fall from `28` (`29.47%`) to `16` (`16.84%`).
- Early trips rise from `0` (`0.0%`) to `3` (`3.16%`).
- Universal +5 min gives `77.89%` within, MAE `4.96`, late `12` (`12.63%`), early `9` (`9.47%`).
- Targeted +3 min gives `76.84%` within, MAE `5.15`, late `20` (`21.05%`), early `2` (`2.11%`).

*This buffer test is evaluated on simulated L0 data—it is not proven on real customer deliveries.*

---

## 06 Results

All metrics use `eligible_for_eta_eval == True` only (`n = 95`). Source: top level of `outputs/metrics_summary.json`.

### 6.1 Headline Metrics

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
| Extreme outliers flagged | 4 |

**Count check:** `67 + 28 + 0 = 95`. Positive error means the parcel arrived later than the first ETA.

**Why the mean is above the median:** the `4` flagged extreme outliers have very large positive errors (`RS-0014` +49, `RS-0041` +55, `RS-0072` +37, `RS-0104` +43). They pull the mean (`5.62`) above the median (`3.0`).

**Stress-test verdict:** **Does "ETA is systematically optimistic" survive without the outliers? Yes.** With outliers (`n = 95`): bias `5.62`, median `3.0`, MAE `6.04`, late `28` (`29.47%`), early `0` (`0.0%`). Without outliers (`n = 91`): bias `3.85`, median `3.0`, MAE `4.29`, late `24` (`26.37%`), early `0` (`0.0%`). The outliers make the bias larger, but they do not create its direction.

### 6.2 Segment Breakdowns

All segment metrics use the same `95` eligible trips. No segment has `n < 10`, so no small-sample warning is raised (`small_sample_warning = false` for all segments).

**By Area**

| Segment | n | Mean error / bias (min) | Median error (min) | MAE (min) | Within ±5 min (%) |
|---|---:|---:|---:|---:|---:|
| Edappally | 54 | 6.26 | 4.0 | 6.41 | 61.11% |
| Kakkanad | 41 | 4.78 | 3.0 | 5.56 | 82.93% |

**By Delivery Method**

| Segment | n | Mean error / bias (min) | Median error (min) | MAE (min) | Within ±5 min (%) |
|---|---:|---:|---:|---:|---:|
| scooter | 65 | 5.28 | 3.0 | 5.77 | 78.46% |
| bicycle | 30 | 6.37 | 5.0 | 6.63 | 53.33% |

**By Pickup Time Bucket**

| Segment | n | Mean error / bias (min) | Median error (min) | MAE (min) | Within ±5 min (%) |
|---|---:|---:|---:|---:|---:|
| off_peak | 54 | 3.72 | 3.0 | 4.2 | 77.78% |
| peak | 41 | 8.12 | 4.0 | 8.46 | 60.98% |

**By Weather Condition**

| Segment | n | Mean error / bias (min) | Median error (min) | MAE (min) | Within ±5 min (%) |
|---|---:|---:|---:|---:|---:|
| clear | 69 | 3.46 | 3.0 | 4.04 | 73.91% |
| rain | 26 | 11.35 | 5.0 | 11.35 | 61.54% |

### 6.3 Charts

All charts use the `95` eligible trips and are saved in `outputs/figures/`.

![Figure 1 — Distribution of ETA error](../outputs/figures/01_error_distribution.png)

**Figure 1 — `01_error_distribution.png`:** Histogram of ETA error with 0 and ±5 minute lines; most trips sit near zero with a long right tail. This is the chart that shows why the median (`3.0`) is below the mean (`5.62`).

![Figure 2 — Actual duration vs. first ETA](../outputs/figures/02_actual_vs_first_eta.png)

**Figure 2 — `02_actual_vs_first_eta.png`:** Scatter with the y = x line; points above the line arrived late, and red X marks show the 4 outliers.

![Figure 3 — MAE by area and delivery method](../outputs/figures/03_mae_by_area_and_method.png)

**Figure 3 — `03_mae_by_area_and_method.png`:** Grouped MAE bars by area and delivery method; bicycle and Edappally show higher error.

![Figure 4 — Bias by time bucket and weather](../outputs/figures/04_bias_by_time_and_weather.png)

**Figure 4 — `04_bias_by_time_and_weather.png`:** Grouped bias bars by pickup time and weather; rain and peak bars rise clearly above clear and off-peak.

![Figure 5 — Buffer comparison](../outputs/figures/05_buffer_comparison.png)

**Figure 5 — `05_buffer_comparison.png`:** Within, late, and early shares for Baseline, +3 Universal, +5 Universal, and +3 Targeted; +3 Universal has the tallest green bar.

### 6.4 Recommendation for Asha

Full detail and the priority matrix are in `docs/TASK_07_RECOMMENDATION.md`.

1. **Add a Universal +3 min buffer to the first pickup ETA.** Within ±5 minutes: `70.53%` (`67/95`) → `80.0%` (`76/95`); MAE: `6.04` → `4.71`; late: `28` (`29.47%`) → `16` (`16.84%`); early: `0` (`0.0%`) → `3` (`3.16%`). Better than +5 min (`77.89%` within, early `9` / `9.47%`) and Targeted +3 min (`76.84%` within, MAE `5.15`).
2. **Add Peak + Rain special handling and proactive updates.** All `4` outliers are peak + rain: `RS-0014` (+49), `RS-0041` (+55), `RS-0072` (+37), `RS-0104` (+43). Rain (`n = 26`): bias = MAE = `11.35`, `0` early, min error `0.0` (`RS-0078`). Peak within ±5 minutes: `60.98%`.
3. **Stop conflicting revised ETA messages.** `5` trips: `RS-0007`, `RS-0029`, `RS-0052`, `RS-0083`, `RS-0112`. Example `RS-0007`: first ETA `12` min, SMS says `9` and `28`. Enforce one source of truth.
4. **Block logging errors at entry.** Duplicates `RS-0010`, `RS-0045`, `RS-0078`, `RS-0109`; impossible durations `RS-0031`, `RS-0064`, `RS-0101`; missing timestamps `RS-0023` (pickup), `RS-0056` (actual arrival), `RS-0089` (order). Enforce a unique `trip_id`, required pickup/actual timestamps on completed trips, and `actual >= pickup`.
5. **Collect real Kochi delivery data in L1 before relying on the buffer.** L0 uses `synthetic_simulated` data with the stated unmodeled-delay assumptions. Validate the +3 min buffer on real timestamps before showing it to real customers.

**Priority Matrix**

| Priority | Recommendation | Key Evidence / Trip IDs | Expected Impact | Effort | Metric to Track |
|---|---|---|---|---|---|
| 1 | Universal +3 min buffer | `70.53%` → `80.0%` within ±5 min; MAE `6.04` → `4.71`; late `28` → `16`; early `0` → `3` | Higher reliability, lower error | Low | `pct_within_5min`, `mae` |
| 2 | Peak + Rain handling | `4` outliers all peak + rain (`RS-0014`, `RS-0041`, `RS-0072`, `RS-0104`); rain bias = MAE = `11.35` | Fewer surprise delays | Medium | rain/peak bias and MAE |
| 3 | One ETA source of truth | `5` conflicting trips (`RS-0007`, `RS-0029`, `RS-0052`, `RS-0083`, `RS-0112`) | Clearer customer trust | Low–Medium | conflicting-message trips (`0`) |
| 4 | Validation at entry | `4` duplicates, `3` impossible durations, `3` missing timestamps (`35` log rows) | Cleaner data | Medium | error counts (`0`) |
| 5 | Real data in L1 | `n = 95` simulated; verdict survives at `n = 91` (bias `3.85`, median `3.0`, MAE `4.29`, `73.63%` within) | Validates buffer on real trips | Medium–High | real-data accuracy metrics |

---

## 07 Challenges

### 7.1 Audit Findings (Task 03)

| Category | Count | Exact trip IDs | Handling |
|---|---:|---|---|
| Exact duplicate rows | 4 | `RS-0010`, `RS-0045`, `RS-0078`, `RS-0109` (raw rows 117–120) | Remove the later copy only. |
| Conflicting revised ETA messages | 5 | `RS-0007`, `RS-0029`, `RS-0052`, `RS-0083`, `RS-0112` | Keep; flag; never use in formula. |
| Extra missing timestamps on completed trips | 3 | `RS-0023` (pickup), `RS-0056` (actual arrival), `RS-0089` (order) | Keep; do not invent times; `RS-0023` and `RS-0056` ineligible; `RS-0089` eligible. |
| Impossible duration (`actual_arrival < pickup`) | 3 | `RS-0031`, `RS-0064`, `RS-0101` | Keep; mark actual arrival invalid; ineligible. |
| Extreme outliers (excess > 25 min) | 4 | `RS-0014`, `RS-0041`, `RS-0072`, `RS-0104` | Keep; flag; eligible; report separately. |
| Non-completed trips | 16 | 8 unfinished, 8 cancelled | Keep; expected blank actual; ineligible. |

Additional consistency checks on the raw file: first ETA formula check `120` rows checked with `0` mismatches; expected arrival = pickup + first ETA with `0` mismatches; order timestamp before pickup with `0` violations; timestamps inside the window with `0` violations; no extra anomaly categories found.

**Main difficulty:** the data quality problems are not one kind of error. Duplicates are a copy problem, missing timestamps are a recording problem, impossible durations are a clock problem, and outliers are a real-world weather problem. Each kind needs a different answer, so each row was labelled instead of silently fixed.

### 7.2 Reconciliation (Task 04)

| Step | Count | Detail |
|---|---:|---|
| Raw rows | 120 | All data rows in `deliveries_raw.csv` (header excluded). |
| Minus exact duplicate rows | −4 | Removed later copies at raw rows 117–120. |
| **Clean unique rows** | **116** | One row per unique `trip_id` in `deliveries_clean.csv`. |
| Eligible for ETA evaluation | 95 | `eligible_for_eta_eval == True`. |
| Not eligible | 21 | `eligible_for_eta_eval == False`. |
| — `non_completed_unfinished` | 8 | Blank actual arrival is normal. |
| — `non_completed_cancelled` | 8 | Blank actual arrival is normal. |
| — `impossible_duration` | 3 | Actual arrival is earlier than pickup. |
| — `missing_pickup_timestamp` | 1 | `RS-0023`; do not invent pickup time. |
| — `missing_actual_timestamp` | 1 | `RS-0056`; do not invent actual time. |
| **Check** | **116 = 95 + 21** | Zero overlap between ineligible groups. |

- Only the `4` exact duplicate rows were removed. Every other raw row stays in `deliveries_clean.csv` with explicit flags and a reason label.
- `cleaning_log.csv` has `35` rows: `4` duplicates, `5` conflicting messages, `1` missing order, `1` missing pickup, `1` missing actual, `3` impossible duration, `4` extreme outliers, `8` unfinished, `8` cancelled.
- `RS-0089` remains eligible because only `order_timestamp` is missing; order time is not a pickup ETA input.
- `RS-0007` remains eligible because the conflicting SMS is post-pickup and is not an ETA input.
- Raw SHA-256 after cleaning: `8040b6651230a61bbe97266ff2b45eef0e10f89218641e0d5cdf82d9284721c7` (unchanged).

---

## 08 Limitations

- **Synthetic data:** all `120` raw rows are `synthetic_simulated`; no real customer, rider, or parcel is in the file. No personal data is present.
- **Built-in bias assumption:** actual durations start from the first ETA and add a documented unmodeled-delay bias plus noise. L0 therefore tests the formula against those assumptions and shows which delays the formula omits; it does not measure the exact real-world bias size.
- **Sample size:** `n = 95` eligible simulated trips. Segment groups range from `n = 26` (rain) to `n = 69` (clear); the small-sample warning threshold `n < 10` is not triggered, but subgroup results are still estimates from small counts.
- **Single-city scope:** Kochi only, two areas (Edappally, Kakkanad), two modes (scooter, bicycle), 14 days. Do not generalize to other cities without new data.
- **Simulation seed:** fixed seed `42`; results are reproducible for this dataset, not a random sample of real operations.
- **Buffer not proven:** the `+3` minute buffer is a what-if result on simulated data. It must be validated on real Kochi deliveries in L1 before customer use.
- **Ethical handling:** anomalies were kept and flagged instead of hidden, no timestamp was invented, and the raw file is checksum-locked.

---

## 09 Reproducibility

### 9.1 Inputs

| Input | Path | Status |
|---|---|---|
| Raw dataset | `data/raw/deliveries_raw.csv` | Read-only. `120` rows. |
| Field notes | `data/raw/field_notes_raw.md` | Read-only. Kochi observations and the synthetic declaration. |
| Processed dataset | `data/processed/deliveries_clean.csv` | Rebuilt by `03_clean_dataset.py`. `116` rows. |
| Cleaning log | `data/processed/cleaning_log.csv` | Rebuilt by `03_clean_dataset.py`. `35` rows. |

### 9.2 Tools

Python 3 with `pandas`, `numpy`, and `matplotlib`, pinned in `requirements.txt`. No network access and no external service are needed.

### 9.3 Locked raw file

```text
SHA-256  data/raw/deliveries_raw.csv
         8040b6651230a61bbe97266ff2b45eef0e10f89218641e0d5cdf82d9284721c7
```

`src/run_all.py` aborts if this hash changes.

### 9.4 Commands

```bash
python -m pip install -r requirements.txt
sha256sum data/raw/deliveries_raw.csv     # must print 8040b665...4721c7
python src/run_all.py                     # exits with code 0
```

This rebuilds `deliveries_clean.csv`, `cleaning_log.csv`, `outputs/metrics_summary.json`, and the five charts `01_error_distribution.png` to `05_buffer_comparison.png`. The run prints PASS/FAIL lines for each stage and repeats the raw hash check at the end.

### 9.5 Screenshot Checklist (for the Final PDF/DOCX Upload)

Capture these screenshots in order and paste them into the final submission document:

1. **Project tree:** `routesense-l0/` folder tree showing `data/`, `docs/`, `src/`, `outputs/`, `README.md`, `LICENSE`, `SECURITY.md`, `PRIVACY_POLICY.md`, `requirements.txt`.
2. **Raw file lock:** terminal showing `sha256sum data/raw/deliveries_raw.csv` equal to `8040b6651230a61bbe97266ff2b45eef0e10f89218641e0d5cdf82d9284721c7`, and the first rows of the raw CSV showing `data_origin = synthetic_simulated`.
3. **Full pipeline run:** terminal output of `python src/run_all.py` showing PASS lines for Task 01 (or "not regenerated"), Task 03, Task 04, Task 05/06, and the final hash check.
4. **Task 02 journey:** `docs/TASK_02_PARCEL_JOURNEY.md` section for `RS-0007` showing first ETA `12`, SMS `9` and `28`, actual arrival `19:58:00`.
5. **Task 03 audit:** `docs/TASK_03_ANOMALY_AUDIT.md` summary count table (4 duplicates, 5 conflicts, 3 missing timestamps, 3 impossible, 4 outliers, 16 non-completed).
6. **Task 04 reconciliation:** reconciliation table showing `120 − 4 = 116 = 95 eligible + 21 not eligible` and the `35`-row cleaning log.
7. **Task 05 accuracy report:** headline metrics table (`n = 95`, bias `5.62`, median `3.0`, MAE `6.04`, `70.53%` within ±5 min).
8. **Charts 01–04:** screenshots of `01_error_distribution.png`, `02_actual_vs_first_eta.png`, `03_mae_by_area_and_method.png`, and `04_bias_by_time_and_weather.png`.
9. **Task 06 stress test:** Test 1 table (`n = 91`, bias `3.85`, MAE `4.29`, `73.63%` within) and Test 4 buffer table (`80.0%` within, MAE `4.71` for +3 Universal).
10. **Chart 05:** screenshot of `05_buffer_comparison.png`.
11. **Task 07 recommendations:** the Priority Matrix Table from `docs/TASK_07_RECOMMENDATION.md`.
12. **Technical document cover:** this document's title and metadata table, showing author Savio Chacko Xavier and the L0 status.
13. **Metrics JSON:** `outputs/metrics_summary.json` open at the top-level Loop 5 keys and the `stress_test` section, proving the single source of truth.
14. **Interview Q&A and video script:** file headers of `docs/INTERVIEW_QA.md` and `docs/VIDEO_WALKTHROUGH_SCRIPT.md`.

---

## 10 References

### 10.1 Data source

- **RouteSense L0 delivery dataset (this repository).** `data/raw/deliveries_raw.csv`. `100%` synthetic and simulated. Generated from Kochi patterns for Edappally and Kakkanad, 2026-11-02 to 2026-11-15, with seed `42`. No real customer, rider, parcel, or third-party dataset is used. Field observations are in `data/raw/field_notes_raw.md`.
- **No external data provider.** No public dataset, no vendor feed, and no customer database were read or merged.

### 10.2 Code and libraries

| Item | Use | Licence |
|---|---|---|
| Python 3 standard library (`csv`, `json`, `datetime`, `statistics`, `random`, `pathlib`) | File I/O, timestamps, sampling | PSF Licence |
| `pandas` | Table filtering and grouped metrics | BSD 3-Clause |
| `numpy` | Array math and clipping | BSD 3-Clause |
| `matplotlib` | Charts `01` to `05` | PSF-based Matplotlib Licence |

Project scripts referenced in this document: `src/01_generate_dataset.py`, `src/02_audit_records.py`, `src/03_clean_dataset.py`, `src/04_analyze_eta.py`, `src/run_all.py`. Task documents: `docs/TASK_02_PARCEL_JOURNEY.md`, `docs/TASK_03_ANOMALY_AUDIT.md`, `docs/TASK_04_CLEANING_DECISIONS.md`, `docs/TASK_05_ACCURACY_REPORT.md`, `docs/TASK_06_STRESS_TEST.md`, `docs/TASK_07_RECOMMENDATION.md`.

### 10.3 Method references

- Mean absolute error and bias are computed as defined in standard forecast-accuracy practice: bias is the mean signed error, MAE is the mean absolute error, and the within ±5 minute share counts trips whose absolute error is 5 minutes or less.
- The buffer what-if test is a simple additive shift on the first ETA. It is a re-scoring of existing trips, not a new simulation.

### 10.4 AI tool disclosure

- **AI assistance was used for drafting, auditing, and formatting only.** An AI coding assistant helped to write and review the Markdown documents, to check that every number matched `outputs/metrics_summary.json`, and to restructure this document into the 01–10 template.
- **No AI model is part of the pipeline.** Every metric, table, and chart is produced by the Python scripts in `src/` from the locked raw CSV. `outputs/metrics_summary.json` is the single source of truth.
- **No AI-generated data.** The synthetic rows come from `src/01_generate_dataset.py` with fixed seed `42` and the stated delay assumptions, not from a language model.
- **Human review.** The author, Savio Chacko Xavier, is responsible for the content and for the recommendation given to Asha.
