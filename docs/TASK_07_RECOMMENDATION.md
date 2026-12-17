# Task 07 — Recommendations for Asha

**Authoritative metrics:** `outputs/metrics_summary.json`
**Evidence base:** Loop 5 accuracy results (`docs/TASK_05_ACCURACY_REPORT.md`) and Loop 6 stress tests (`docs/TASK_06_STRESS_TEST.md`)
**Analysis script:** `src/04_analyze_eta.py`

**Synthetic data notice:** All results use `n = 95` eligible simulated trips with `data_origin = "synthetic_simulated"`. These recommendations test Asha's pickup ETA formula against the documented simulation assumptions, not real customer logs. **Do not deploy the buffer to real customers until real Kochi delivery data is collected in L1.**

## Answer in One Paragraph

**Customers can partly rely on Asha's first ETA, but it is systematically optimistic.** On `n = 95` eligible simulated trips, only `70.53%` (`67/95`) arrive within ±5 minutes, `29.47%` (`28/95`) arrive more than 5 minutes late, and `0.0%` (`0/95`) arrive more than 5 minutes early. The mean error is `+5.62` minutes, the median error is `+3.0` minutes, and the MAE is `6.04` minutes. **Asha should add a Universal +3 min buffer to the first pickup ETA**, add special handling for peak + rain, stop conflicting SMS updates, and block logging errors at entry.

---

## Recommendation 1 (Priority 1) — Add a Universal +3 min Buffer to the First Pickup ETA

**What to change:** Add `+3` minutes to every first pickup ETA before it is shown to the customer.

**Exact evidence (`n = 95` eligible simulated trips):**

| Metric | Baseline (no buffer) | Universal +3 min | Change |
|---|---:|---:|---|
| Within ±5 minutes | 67 (`70.53%`) | 76 (`80.0%`) | +9 trips, +9.47 percentage points |
| Late (> +5 minutes) | 28 (`29.47%`) | 16 (`16.84%`) | −12 trips |
| Early (< −5 minutes) | 0 (`0.0%`) | 3 (`3.16%`) | +3 trips |
| Mean error / bias (min) | 5.62 | 2.62 | −3.00 |
| Median error (min) | 3.0 | 0.0 | −3.00 |
| MAE (min) | 6.04 | 4.71 | −1.33 |

**Why Universal +3 min is the best option on this dataset:**

- It has the highest share within ±5 minutes (`80.0%`) and the lowest MAE (`4.71` minutes) of all three buffer options.
- **Better than Universal +5 min:** within ±5 minutes is `77.89%` (`74/95`), MAE is `4.96` minutes, and early trips rise to `9` (`9.47%`), with `12` (`12.63%`) late. That is too many customers told a longer ETA than needed.
- **Better than Targeted +3 min:** within ±5 minutes is `76.84%` (`73/95`), MAE is `5.15` minutes, late trips are `20` (`21.05%`), and early trips are `2` (`2.11%`). The targeted rule adds `+3` minutes only for `peak` OR `rain` OR `bicycle`, so many late off-peak clear scooter trips get no buffer.
- **Known trade-off:** late trips fall from `28` (`29.47%`) to `16` (`16.84%`), but early trips rise from `0` (`0.0%`) to `3` (`3.16%`). Three customers wait longer than needed. This is a smaller harm than telling 28 customers the parcel would arrive earlier than it did.

**Caveat:** *This buffer test is evaluated on simulated L0 data—it is not proven on real customer deliveries.*

**Metric to track in L1:** `pct_within_5min` (target `>= 80.0%`), `mae` (target `<= 4.71` min), `pct_late_gt_5min`, and `pct_early_lt_minus_5min`.

---

## Recommendation 2 (Priority 2) — Introduce Peak + Rain Special Handling and Proactive Updates

**What to change:** When `time_bucket == "peak"` AND `weather_condition == "rain"`, send a proactive customer update and consider holding the order or adding an operational alert. Do not rely on the plain pickup ETA in this combined condition.

**Exact evidence:**

All `4` extreme outliers occurred during both `peak` and `rain`:

| trip_id | area | delivery_method | time_bucket | weather_condition | first_eta_minutes | actual_duration_minutes | eta_error_minutes |
|---|---|---|---|---|---:|---:|---:|
| RS-0014 | Edappally | scooter | peak | rain | 34 | 83 | 49 |
| RS-0041 | Kakkanad | scooter | peak | rain | 17 | 72 | 55 |
| RS-0072 | Edappally | scooter | peak | rain | 32 | 69 | 37 |
| RS-0104 | Kakkanad | bicycle | peak | rain | 26 | 69 | 43 |

- Outlier split: `4` of `4` in `rain` and `4` of `4` in `peak`; `2` Edappally and `2` Kakkanad; `3` scooter and `1` bicycle.
- **Rain subgroup (`n = 26`):** `mean_error_bias = 11.35` minutes and `mae = 11.35` minutes, with `0` early trips and a minimum error of `0.0` minutes on `RS-0078`. Every rain trip arrived at or after the first ETA.
- **Clear subgroup (`n = 69`):** `mean_error_bias = 3.46` minutes, `mae = 4.04` minutes, `pct_within_5min = 73.91%`.
- **Peak subgroup (`n = 41`):** `mean_error_bias = 8.12` minutes, `mae = 8.46` minutes, `pct_within_5min = 60.98%`.
- **Off-peak subgroup (`n = 54`):** `mean_error_bias = 3.72` minutes, `mae = 4.2` minutes, `pct_within_5min = 77.78%`.

**Why this matters:** rain is the worst weather segment (`61.54%` within ±5 minutes) and peak is the worst time segment (`60.98%` within ±5 minutes). The combined condition produces every extreme delay in the dataset. A proactive message protects customer trust even when the parcel is late.

**Metric to track in L1:** `mean_error_bias` and `mae` for `rain` and `peak`; count of proactive updates sent; share of peak + rain trips that breach +5 minutes.

---

## Recommendation 3 (Priority 3) — Stop Conflicting Revised ETA Messages (Single Source of Truth)

**What to change:** Enforce one ETA source of truth. Never send two different ETA values for the same trip without a logged trigger. If an update is needed, send one clear revised ETA and explain why it changed.

**Exact evidence:** `5` trips sent conflicting ETA updates: `RS-0007`, `RS-0029`, `RS-0052`, `RS-0083`, `RS-0112`.

**Prime example — `RS-0007`:** Kakkanad, bicycle, pickup `2026-11-08 19:44:00`, `first_eta_minutes = 12`, expected arrival `2026-11-08 19:56:00`. The raw message is `SMS 1: ETA 9 min; SMS 2: ETA 28 min.` The parcel arrived at `2026-11-08 19:58:00` (actual duration `14` minutes, error `+2` minutes). The first ETA was close and the trip counts within ±5 minutes, but the customer received two contradictory numbers: 9 minutes (which made the parcel look 5 minutes late) and 28 minutes (which made it look 14 minutes early).

**Why it matters:** these `5` trips are eligible for ETA math (`eligible_for_eta_eval == True`) because the first ETA and actual arrival are valid. The conflicting message is a post-pickup communication defect, not a formula input. It damages trust even when the first ETA is accurate.

**Metric to track in L1:** number of trips with more than one ETA value in messages (target `0`); share of completed trips with a logged update trigger.

---

## Recommendation 4 (Priority 4) — Block Logging Errors at Entry

**What to change:** Add input validation in Asha's app and dispatch system:

1. A unique `trip_id` constraint (block duplicate trip rows).
2. Non-null `pickup_timestamp` and `actual_arrival_timestamp` checks on completed trips.
3. A rule that `actual_arrival_timestamp >= pickup_timestamp` for completed trips.
4. Required `order_timestamp` at intake.

**Exact evidence from the Task 03 audit and Task 04 cleaning:**

| Problem | Count | Exact trip IDs |
|---|---:|---|
| Exact duplicate rows | 4 | `RS-0010`, `RS-0045`, `RS-0078`, `RS-0109` |
| Impossible duration (`actual_arrival < pickup`) | 3 | `RS-0031`, `RS-0064`, `RS-0101` |
| Missing critical timestamps | 3 | `RS-0023` (pickup), `RS-0056` (actual arrival), `RS-0089` (order) |
| Conflicting revised ETA messages | 5 | `RS-0007`, `RS-0029`, `RS-0052`, `RS-0083`, `RS-0112` |

The audit flagged `35` log entries across the `116` unique trips. The `4` duplicate rows were the only rows removed; the other `21` ineligible trips stayed in the clean file with reasons: `8` unfinished, `8` cancelled, `3` impossible duration, `1` missing pickup (`RS-0023`), and `1` missing actual (`RS-0056`). `RS-0089` stays eligible because only the order time is missing, which is not needed for pickup-to-delivery ETA math.

**Why it matters:** bad timestamps create unusable rows and hide real performance. Validation at entry is cheap and keeps future L1 data trustworthy.

**Metric to track in L1:** duplicate `trip_id` count (target `0`), completed trips with missing scan timestamps (target `0`), impossible durations (target `0`).

---

## Recommendation 5 (Priority 5) — Collect Real Delivery Data in L1 Before Relying on the Buffer

**What to change:** Before showing the `+3` minute buffer to real customers, collect real timestamped Kochi deliveries (pickup time, drop-off time, distance, area, delivery method, time bucket, weather) and repeat the Loop 5 and Loop 6 analysis on that real data.

**Why this matters (honest limitation):**

- Current L0 results use `synthetic_simulated` data only. They test Asha's formula against documented simulation assumptions.
- The simulated actual duration starts from the first ETA and adds an **unmodeled-delay bias** (base `+1.5` min; Edappally `+1.5` min; bicycle `+2.0` min; peak `+1.0` min; rain `+1.5` min; noise clipped to `[-8.0, +8.0]` min). These delays represent signal waiting, building/gate entry, customer handover, and parking.
- Because that bias is built into the simulation, the L0 result proves the formula omits real delay sources; it does not prove the exact size of real-world bias.
- Scope is one city (Kochi) and two areas (Edappally, Kakkanad), with `n = 95` eligible simulated trips.
- **The stress test holds under the stated assumptions:** even without the `4` outliers (`n = 91`), bias is `+3.85` minutes, median error is `+3.0` minutes, MAE is `4.29` minutes, `73.63%` (`67/91`) are within ±5 minutes, `26.37%` (`24/91`) are late, and `0.0%` (`0/91`) are early. The verdict "ETA is systematically optimistic" survives (`Yes`).

**Metric to track in L1:** real-data `pct_within_5min` with and without the `+3` buffer, real-data `mae`, real-data `mean_error_bias`, and sample size per segment (raise the small-sample threshold `n < 10` warning when needed).

---

## Priority Matrix Table

| Priority | Recommendation | Key Evidence / Trip IDs | Expected Impact | Effort | Metric to Track |
|---|---|---|---|---|---|
| 1 | Add Universal +3 min buffer to first pickup ETA | `n = 95`; within ±5 min `70.53%` (`67/95`) → `80.0%` (`76/95`); MAE `6.04` → `4.71`; late `28` (`29.47%`) → `16` (`16.84%`); early `0` (`0.0%`) → `3` (`3.16%`); better than +5 (`77.89%` within, MAE `4.96`, early `9` / `9.47%`) and Targeted +3 (`76.84%` within, MAE `5.15`) | Higher reliability and lower error; small early-arrival trade-off | Low (one formula constant; re-run L1 validation first) | `pct_within_5min`, `mae`, `pct_late_gt_5min`, `pct_early_lt_minus_5min` |
| 2 | Peak + Rain special handling and proactive updates | `4` outliers all peak + rain: `RS-0014` (+49), `RS-0041` (+55), `RS-0072` (+37), `RS-0104` (+43); rain `n = 26` bias = MAE = `11.35`, `0` early, min `0.0` on `RS-0078`; peak `pct_within_5min = 60.98%`, rain `61.54%` | Fewer surprise delays; proactive trust protection in worst conditions | Medium (weather + peak rule + alert workflow) | Rain and peak `mean_error_bias`, `mae`; proactive update count |
| 3 | Single source of truth for ETA messages | `5` conflicting-message trips: `RS-0007`, `RS-0029`, `RS-0052`, `RS-0083`, `RS-0112`; `RS-0007` first ETA `12` vs SMS `9` and `28` | Removes contradictory promises; clearer customer trust | Low–Medium (message template + dispatch rule) | Conflicting-message trips (target `0`) |
| 4 | Block logging errors at entry | Duplicates `RS-0010`, `RS-0045`, `RS-0078`, `RS-0109`; impossible `RS-0031`, `RS-0064`, `RS-0101`; missing `RS-0023` pickup, `RS-0056` actual, `RS-0089` order; `35` log rows | Cleaner data; fewer excluded rows; reliable L1 analysis | Medium (app validation + DB constraint) | Duplicate IDs, missing timestamps, impossible durations (target `0`) |
| 5 | Collect real Kochi delivery data in L1 before deploying the buffer | `n = 95` `synthetic_simulated` trips; verdict survives without outliers (`n = 91`, bias `3.85`, median `3.0`, MAE `4.29`, `73.63%` within ±5, `26.37%` late, `0.0%` early) | Validates the buffer on real customer deliveries | Medium–High (field data collection and repeat analysis) | Real-data `pct_within_5min`, `mae`, `mean_error_bias`, sample size |

## Suggested Next-Step Order for Asha

1. Validate the database and app logging rules (Recommendation 4) so new data is clean.
2. Collect real L1 timestamps and repeat the accuracy and buffer tests (Recommendation 5).
3. If real data confirms the direction, enable Universal +3 min (Recommendation 1) and keep it under weekly review.
4. Add peak + rain proactive updates (Recommendation 2) and one-source ETA messaging (Recommendation 3) in the same release.
5. Track the metrics above monthly and re-check segment sample sizes.

**Honest limitation:** all L0 numbers come from simulated data. They test Asha's formula against the documented simulation assumptions in `docs/DATA_DICTIONARY.md`. They do not prove real customer performance.
