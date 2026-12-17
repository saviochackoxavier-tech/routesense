# Interview Q&A — RouteSense L0

**Authoritative source:** `outputs/metrics_summary.json`
**Audience:** reviewer or Asha interview panel
**Rule for every answer:** cite exact values from the JSON and state the synthetic-data limit when relevant.

---

### 1. Why can't customers rely on Asha's first ETA?

Because the first ETA is **systematically optimistic**. On `n = 95` eligible simulated trips, only `70.53%` (`67/95`) arrive within ±5 minutes, while `29.47%` (`28/95`) arrive more than 5 minutes late and `0.0%` (`0/95`) arrive more than 5 minutes early. The mean error is `+5.62` minutes, the median error is `+3.0` minutes, and MAE is `6.04` minutes. The first ETA is a useful guide, not a firm promise.

### 2. Walk me through one trip by hand using your pickup ETA formula.

Use `RS-0002`: Edappally, scooter, `7.6` km, `off_peak`, `clear`.
1. Base travel time: `(7.6 / 25) * 60 = 18.24` minutes.
2. Area buffer for Edappally: `+3` minutes.
3. Peak buffer for `off_peak`: `+0` minutes.
4. Weather buffer for `clear`: `+0` minutes.
5. Total before rounding: `18.24 + 3 + 0 + 0 = 21.24` minutes.
6. Round to the nearest whole minute: `21` minutes.
The raw row has `first_eta_minutes = 21`, pickup `2026-11-05 15:31:00`, and expected arrival `2026-11-05 15:52:00`. Actual arrival is `2026-11-05 15:55:00` — duration `24` minutes, error `+3` minutes, within ±5 minutes. The formula uses only pickup-time facts: distance, delivery method, area, time bucket, and weather.

### 3. Why did you keep cancelled, unfinished, and impossible rows instead of deleting them?

Because they are real records with different meanings, and deleting them would hide what happened. In the clean file, `116` unique trips = `95` eligible + `21` not eligible: `8` unfinished, `8` cancelled, `3` impossible durations (`RS-0031`, `RS-0064`, `RS-0101`), `1` missing pickup (`RS-0023`), and `1` missing actual arrival (`RS-0056`). Only the `4` exact duplicate rows were removed. Blank actual arrivals on unfinished and cancelled trips are normal, not corruption. Impossible durations are likely scan errors and cannot enter error math. Keeping them with flags preserves the audit trail, and the zero-overlap check confirms the `21` rows sit in separate groups.

### 4. Why is RS-0089 still eligible even though order_timestamp is missing?

Because the study measures **pickup-to-delivery** ETA error, and order time is not an input to the pickup ETA formula. `RS-0089` has pickup `2026-11-04 09:17:00`, first ETA `26` minutes, and actual arrival `09:52:00`. That gives actual duration `35` minutes and ETA error `+9` minutes, all valid. The formula uses `distance_km`, `delivery_method`, `area`, `time_bucket`, and `weather_condition` only. The missing order timestamp is flagged (`missing_order_timestamp = True`) and logged, but it does not block the calculation.

### 5. What happened with RS-0007, and why does it matter even though it's eligible for ETA math?

`RS-0007` is a Kakkanad bicycle trip, pickup `2026-11-08 19:44:00`, `first_eta_minutes = 12`, expected arrival `19:56:00`. The revised message says `SMS 1: ETA 9 min; SMS 2: ETA 28 min.` The parcel arrived at `19:58:00` — actual duration `14` minutes, error `+2` minutes, within ±5 minutes. So it is eligible for ETA math because pickup, first ETA, and actual arrival are all valid, and the message is post-pickup (never a formula input). It matters because it is one of `5` conflicting-message trips (`RS-0007`, `RS-0029`, `RS-0052`, `RS-0083`, `RS-0112`): the customer was told two contradictory ETAs even though the first ETA was accurate. That is a customer-trust defect, separate from accuracy.

### 6. Why is mean bias (+5.62) so much higher than median error (+3.0)?

Because of the right tail. The median shows the typical trip (`+3.0` minutes). The mean is pulled up by `4` extreme late outliers: `RS-0014` (+49), `RS-0041` (+55), `RS-0072` (+37), and `RS-0104` (+43). The mean-minus-median gap is `2.62` minutes with all trips; without the outliers it is `0.85` minutes. The outliers increase the gap by `1.77` minutes. Both numbers are reported because they answer different questions: median = typical experience, mean = total lateness including rare severe delays.

### 7. Does your conclusion survive without the 4 outliers?

Yes. Remove the `4` outliers and `n = 91` trips remain: `mean_error_bias = 3.85`, `median_error = 3.0`, `mae = 4.29`, `median_absolute_error = 3.0`, `67` trips (`73.63%`) within ±5 minutes, `24` (`26.37%`) late, and `0` (`0.0%`) early. Mean and median stay positive, and late trips still outnumber early trips. The `eta_systematically_optimistic_survives` flag is `True` with verdict `Yes`. The outliers make the bias bigger, but they do not create its direction.

### 8. Why is rain mean_error_bias == MAE == 11.35 exactly?

Because MAE is the mean of absolute errors, and **no rain trip has a negative error**. In rain (`n = 26`), the minimum error is `0.0` minutes (`RS-0078`) and `count_early_lt_0 = 0`. When every error is zero or positive, the absolute error equals the error itself, so the mean of errors equals the mean of absolute errors: both are `11.35` minutes. The `bias_equals_mae` flag is `True`. Rain also has `pct_within_5min = 61.54%`.

### 9. Why did Universal +3 min beat Targeted +3 min and Universal +5 min?

Because it balances the errors best on this dataset.

- **Universal +3 min:** `80.0%` (`76/95`) within ±5 minutes, MAE `4.71`, late `16` (`16.84%`), early `3` (`3.16%`), bias `2.62`, median `0.0`.
- **Universal +5 min:** lowers late trips to `12` (`12.63%`), but pushes early trips to `9` (`9.47%`), raises MAE to `4.96`, and drops within share to `77.89%` (`74/95`).
- **Targeted +3 min** (adds +3 only for `peak` OR `rain` OR `bicycle`): `76.84%` (`73/95`) within ±5 minutes, MAE `5.15`, late `20` (`21.05%`), early `2` (`2.11%`). Many late off-peak clear scooter trips get no buffer.

The selection rule is highest `pct_within_5min`, then lowest `mae`. Universal +3 min wins on both. Caveat: this is tested on simulated L0 data and is not proven on real customer deliveries.

### 10. What is the biggest limitation of this L0 study?

**Synthetic data and a built-in delay assumption.** All `n = 95` eligible trips are `synthetic_simulated`; they are not real customer orders. The simulated actual duration starts from the first ETA and adds an unmodeled-delay bias (base `+1.5` min, Edappally `+1.5`, bicycle `+2.0`, peak `+1.0`, rain `+1.5`, plus bounded noise) that represents signals, building entry, handover, and parking. Because that bias is built in, L0 tests the formula against stated assumptions and shows which delay sources the formula omits; it does not measure real-world bias size. Other limits: one city (Kochi), two areas, `n = 95`, and no real L1 timestamps yet. Next step: collect real Kochi delivery data, repeat the exact same analysis, and validate the `+3` buffer before showing it to real customers.
