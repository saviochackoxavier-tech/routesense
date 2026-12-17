# Task 04 — Cleaning Decisions and Reconciliation

**Raw input:** `data/raw/deliveries_raw.csv` (read only; never modified)
**Raw SHA-256:** `8040b6651230a61bbe97266ff2b45eef0e10f89218641e0d5cdf82d9284721c7`
**Cleaning script:** `src/03_clean_dataset.py`
**Clean output:** `data/processed/deliveries_clean.csv`
**Audit trail:** `data/processed/cleaning_log.csv`

This step keeps traceability over deletion. Only the 4 exact duplicate rows are
removed. Every other raw row stays in the clean file with an explicit flag or
reason label. Derived error columns are filled only when a row is eligible for
pickup-to-delivery ETA evaluation.

**Synthetic data notice:** Every clean row keeps `data_origin = "synthetic_simulated"`.

## Cleaning Rules and Rationale

### Rule 1 — Remove only the 4 exact duplicate rows

- Raw rows 117–120 are exact copies of raw rows 10, 45, 78, and 109
  (`RS-0010`, `RS-0045`, `RS-0078`, `RS-0109`).
- Action: keep the earliest occurrence of each trip and remove the later copy.
- Rationale: each duplicate counts one trip twice and distorts every count and
  average. No other row is deleted.

### Rule 2 — Keep non-completed trips and mark them ineligible

- 8 `unfinished` trips: `RS-0012`, `RS-0021`, `RS-0035`, `RS-0050`, `RS-0067`,
  `RS-0081`, `RS-0098`, `RS-0110`.
- 8 `cancelled` trips: `RS-0004`, `RS-0019`, `RS-0026`, `RS-0038`, `RS-0047`,
  `RS-0061`, `RS-0075`, `RS-0093`.
- Action: keep all 16 rows, set `eligible_for_eta_eval = False`, and set
  `ineligible_reason` to `non_completed_unfinished` or
  `non_completed_cancelled`.
- Rationale: a blank actual arrival is normal for these statuses, not a data
  error. There is no completed delivery time, so ETA error cannot be measured.

### Rule 3 — Keep impossible durations and mark them ineligible

- Trips: `RS-0031`, `RS-0064`, `RS-0101`.
- Action: keep all 3 rows, set `eligible_for_eta_eval = False`, and set
  `ineligible_reason = "impossible_duration"`.
- Rationale: `actual_arrival_timestamp` is earlier than `pickup_timestamp`, so
  the duration is physically impossible. These are likely scan errors. They
  stay visible but cannot enter ETA error math.

### Rule 4 — Keep rows with missing pickup or actual timestamps and mark them ineligible

- `RS-0023`: `pickup_timestamp` is blank (its expected arrival is also blank).
  Set `ineligible_reason = "missing_pickup_timestamp"`.
- `RS-0056`: `actual_arrival_timestamp` is blank on a completed trip. Set
  `ineligible_reason = "missing_actual_timestamp"`.
- Action: keep both rows, set `eligible_for_eta_eval = False`, and do not invent
  either time.
- Rationale: a missing pickup time blocks pickup-to-delivery timing. A missing
  actual time blocks ETA error math. Keeping the rows preserves the audit trail.

### Rule 5 — Keep a missing order timestamp only row as eligible

- Trip: `RS-0089` has a blank `order_timestamp` only.
- Action: keep `eligible_for_eta_eval = True` and set
  `missing_order_timestamp = True`.
- Rationale: the question is about the ETA given at pickup versus actual arrival.
  Pickup time, first ETA, and actual arrival are all present. Order time is not
  needed for this calculation.

### Rule 6 — Keep conflicting revised ETA messages as eligible

- Trips: `RS-0007`, `RS-0029`, `RS-0052`, `RS-0083`, `RS-0112`.
- Action: keep `eligible_for_eta_eval = True` and set
  `has_conflicting_message = True`.
- Rationale: the conflicting message is a post-pickup communication issue. It
  affects customer trust, not the first-ETA error math. The message is not used
  as an ETA input or as the actual arrival time.

### Rule 7 — Keep extreme outliers as eligible

- Trips: `RS-0014`, `RS-0041`, `RS-0072`, `RS-0104`.
- Action: keep `eligible_for_eta_eval = True` and set `is_outlier = True`.
- Rationale: these are genuine extreme delays (`actual duration - first ETA > 25`
  minutes), not data-entry errors. Deleting them would hide real operational
  risk. They stay in the clean file so a later step can compare results with and
  without outliers.

### Rule 8 — Derive error columns only for eligible rows

For each row with `eligible_for_eta_eval = True`:

- `actual_duration_minutes = (actual_arrival_timestamp - pickup_timestamp)` in minutes.
- `eta_error_minutes = actual_duration_minutes - first_eta_minutes`.
  - Positive means the parcel arrived later than the first ETA (late).
  - Negative means the parcel arrived earlier than the first ETA (early).
- `abs_error_minutes = abs(eta_error_minutes)`.
- `within_5min_flag = True` when `abs_error_minutes <= 5`; otherwise `False`.

For every row with `eligible_for_eta_eval = False`, these 4 derived columns are
left blank. No value is computed from an invalid or missing timestamp.

## Clean File Flags

| Flag / Column | Values | Meaning |
|---|---|---|
| `eligible_for_eta_eval` | `True`, `False` | Row can enter pickup-to-delivery ETA error math. |
| `ineligible_reason` | blank when eligible; otherwise one of 5 labels | Why the row is not eligible. |
| `missing_order_timestamp` | `True`, `False` | `order_timestamp` is blank. Does not block eligibility. |
| `has_conflicting_message` | `True`, `False` | `revised_eta_message` contains more than one ETA value. |
| `is_outlier` | `True`, `False` | Valid-duration completed trip with excess over 25 minutes. |

## Complete Reconciliation Table

| Step | Count | Detail |
|---|---:|---|
| Raw rows | 120 | All data rows in `deliveries_raw.csv` (header excluded). |
| Minus exact duplicate rows | -4 | Removed later copies at raw rows 117–120. |
| **Clean unique rows** | **116** | One row per unique `trip_id` in `deliveries_clean.csv`. |
| Eligible for ETA evaluation | 95 | `eligible_for_eta_eval == True`. |
| Not eligible | 21 | `eligible_for_eta_eval == False`. |
| — `non_completed_unfinished` | 8 | Blank actual arrival is normal. |
| — `non_completed_cancelled` | 8 | Blank actual arrival is normal. |
| — `impossible_duration` | 3 | Actual arrival is earlier than pickup. |
| — `missing_pickup_timestamp` | 1 | `RS-0023`; do not invent pickup time. |
| — `missing_actual_timestamp` | 1 | `RS-0056`; do not invent actual time. |
| Not-eligible breakdown total | 21 | 8 + 8 + 3 + 1 + 1 = 21. |
| **Check** | **116 = 95 + 21** | `eligible + not_eligible == clean_rows` passes. |

## Explicit Overlap Check

Expected eligible count: `116 - 16 - 3 - 2 = 95`.

Actual eligible count: **95**.

Result: **95 = exact match, zero overlap.** The 16 non-completed rows, the 3
impossible-duration rows, and the 2 missing pickup/actual rows are separate
rows. No row appears in more than one ineligible group. The 5 conflicting-message
trips, the 4 outlier trips, and `RS-0089` (missing order time only) remain
eligible, as required.

## Audit Trail (`cleaning_log.csv`)

The log has 35 rows and uses these columns:

`trip_id, raw_row_number, issue_category, action_taken, eligible_for_eta_eval, reason`

| Issue category | Log rows | Action |
|---|---:|---|
| `exact_duplicate` | 4 | Removed from clean file. `eligible_for_eta_eval = not_applicable`. |
| `conflicting_revised_eta_message` | 5 | Kept; eligible `True`. |
| `missing_order_timestamp` | 1 | Kept; eligible `True` (`RS-0089`). |
| `missing_pickup_timestamp` | 1 | Kept; eligible `False` (`RS-0023`). |
| `missing_actual_timestamp` | 1 | Kept; eligible `False` (`RS-0056`). |
| `impossible_duration` | 3 | Kept; eligible `False`. |
| `extreme_outlier` | 4 | Kept; eligible `True`. |
| `non_completed_unfinished` | 8 | Kept; eligible `False`. |
| `non_completed_cancelled` | 8 | Kept; eligible `False`. |
| **Total** | **35** | Every flagged row from Task 03 is accounted for. |

For removed duplicate rows, `eligible_for_eta_eval` is `not_applicable` because
the row is not present in `deliveries_clean.csv`. The retained original row
keeps its own eligibility in the clean file.
