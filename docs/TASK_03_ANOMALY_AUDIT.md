# Task 03 — Anomaly Audit Report

**Source file:** `data/raw/deliveries_raw.csv` (read only; never modified)
**Rows scanned:** 120 data rows (header excluded)
**Raw SHA-256:** `8040b6651230a61bbe97266ff2b45eef0e10f89218641e0d5cdf82d9284721c7`
**Script:** `src/02_audit_records.py`

Raw row numbers below count data rows only. Data row 1 is `RS-0001`; the header is not counted.

## Summary Count Table

| Category | Count | Data Error vs. Operational vs. Status | Recommended Handling in Loop 4 |
|---|---|---|---|
| 1. Exact duplicate rows | 4 rows | Data error | Remove the later duplicate rows (rows 117–120). Keep the original rows 10, 45, 78, 109. |
| 2. Conflicting `revised_eta_message` entries | 5 trips | Data / communication error (post-pickup) | Keep the trip row. Do not use the message in ETA math. Report the message conflict separately. |
| 3. Extra missing timestamps on completed trips | 3 trips | Data error (missing scan) | Do not invent timestamps. `RS-0023`: pickup missing, so timing from pickup is blocked. `RS-0056`: actual missing, so exclude from error math. `RS-0089`: order missing; ETA formula is not affected. |
| 3b. Natural blank actual arrival on non-completed trips | 16 trips | Normal status (expected blank) | Keep as non-completed. Do not count these blanks as extra missing-timestamp errors. Exclude from ETA error averages. |
| 4. Impossible duration (`actual_arrival < pickup`) | 3 trips | Data error | Mark the actual arrival invalid. Exclude from ETA error math. Do not delete the row. |
| 5. Extreme outliers (`actual_duration - first_eta_minutes > 25`) | 4 trips | Operational (genuine extreme delay) | Keep the rows. Report them separately from normal ETA error. Do not delete or cap them. |
| 6. Non-completed trips (`unfinished` 8, `cancelled` 8) | 16 trips | Normal status | Keep as non-completed outcomes. Exclude from ETA error averages. Do not treat as data corruption. |

## Detailed Flagged Records Table

| Trip ID | Raw Row | Issue Category | Exact Raw Value(s) | Why It Deserves a Closer Look |
|---|---|---|---|---|
| `RS-0010` | 117 | Exact duplicate row | Exact copy of raw row 10 (`RS-0010`); pickup=2026-11-08 07:56:00, distance=8.7, actual=2026-11-08 08:28:00 | All 15 fields match an earlier row. Keeping it inflates counts and averages. |
| `RS-0045` | 118 | Exact duplicate row | Exact copy of raw row 45 (`RS-0045`); pickup=2026-11-06 14:38:00, distance=2.4, actual=2026-11-06 14:53:00 | All 15 fields match an earlier row. Keeping it inflates counts and averages. |
| `RS-0078` | 119 | Exact duplicate row | Exact copy of raw row 78 (`RS-0078`); pickup=2026-11-05 20:11:00, distance=8.8, actual=2026-11-05 20:39:00 | All 15 fields match an earlier row. Keeping it inflates counts and averages. |
| `RS-0109` | 120 | Exact duplicate row | Exact copy of raw row 109 (`RS-0109`); pickup=2026-11-11 14:58:00, distance=4.5, actual=2026-11-11 15:10:00 | All 15 fields match an earlier row. Keeping it inflates counts and averages. |
| `RS-0007` | 7 | Conflicting revised ETA message | first_eta_minutes=12; revised_eta_message=`SMS 1: ETA 9 min; SMS 2: ETA 28 min.`; ETA values found=[9, 28] | One message gives two different ETA values. The customer cannot tell which estimate to trust. The message is post-pickup and is not a formula input. |
| `RS-0029` | 29 | Conflicting revised ETA message | first_eta_minutes=32; revised_eta_message=`SMS 1: ETA 29 min; SMS 2: ETA 46 min.`; ETA values found=[29, 46] | One message gives two different ETA values. The customer cannot tell which estimate to trust. The message is post-pickup and is not a formula input. |
| `RS-0052` | 52 | Conflicting revised ETA message | first_eta_minutes=12; revised_eta_message=`SMS 1: ETA 6 min; SMS 2: ETA 28 min.`; ETA values found=[6, 28] | One message gives two different ETA values. The customer cannot tell which estimate to trust. The message is post-pickup and is not a formula input. |
| `RS-0083` | 83 | Conflicting revised ETA message | first_eta_minutes=12; revised_eta_message=`SMS 1: ETA 9 min; SMS 2: ETA 21 min.`; ETA values found=[9, 21] | One message gives two different ETA values. The customer cannot tell which estimate to trust. The message is post-pickup and is not a formula input. |
| `RS-0112` | 112 | Conflicting revised ETA message | first_eta_minutes=5; revised_eta_message=`SMS 1: ETA 5 min; SMS 2: ETA 13 min.`; ETA values found=[5, 13] | One message gives two different ETA values. The customer cannot tell which estimate to trust. The message is post-pickup and is not a formula input. |
| `RS-0023` | 23 | Extra missing timestamp | pickup_timestamp=(blank); expected_arrival_timestamp=(blank); expected_arrival_timestamp is derived from the missing pickup; delivery_status=completed; notes=`Pickup scan missing in the app.` | Completed trip with a missing timestamp. Do not invent a time. A missing actual time blocks error math; a missing order time does not change the ETA formula. |
| `RS-0056` | 56 | Extra missing timestamp | actual_arrival_timestamp=(blank); delivery_status=completed; notes=`Drop-off scan missing in the app.` | Completed trip with a missing timestamp. Do not invent a time. A missing actual time blocks error math; a missing order time does not change the ETA formula. |
| `RS-0089` | 89 | Extra missing timestamp | order_timestamp=(blank); delivery_status=completed; notes=`Order timestamp not recorded at intake.` | Completed trip with a missing timestamp. Do not invent a time. A missing actual time blocks error math; a missing order time does not change the ETA formula. |
| `RS-0031` | 31 | Impossible duration | pickup_timestamp=2026-11-14 06:57:00; actual_arrival_timestamp=2026-11-14 06:47:00; actual minus pickup=-10 min; first_eta_minutes=21 | Drop-off is recorded before pickup, which is physically impossible. Likely a scan error; the actual time cannot be used in ETA error math. |
| `RS-0064` | 64 | Impossible duration | pickup_timestamp=2026-11-06 19:25:00; actual_arrival_timestamp=2026-11-06 19:16:00; actual minus pickup=-9 min; first_eta_minutes=18 | Drop-off is recorded before pickup, which is physically impossible. Likely a scan error; the actual time cannot be used in ETA error math. |
| `RS-0101` | 101 | Impossible duration | pickup_timestamp=2026-11-03 15:14:00; actual_arrival_timestamp=2026-11-03 15:00:00; actual minus pickup=-14 min; first_eta_minutes=6 | Drop-off is recorded before pickup, which is physically impossible. Likely a scan error; the actual time cannot be used in ETA error math. |
| `RS-0014` | 14 | Extreme outlier | pickup_timestamp=2026-11-13 18:19:00; actual_arrival_timestamp=2026-11-13 19:42:00; actual_duration=83 min; first_eta_minutes=34; excess=49 min; notes=`Extreme rain and traffic delay after pickup.` | Genuine extreme delay far past the first ETA (over 25 min excess). This is an operational event, not a data-entry error. Keep it and report it separately. |
| `RS-0041` | 41 | Extreme outlier | pickup_timestamp=2026-11-04 19:01:00; actual_arrival_timestamp=2026-11-04 20:13:00; actual_duration=72 min; first_eta_minutes=17; excess=55 min; notes=`Extreme rain and traffic delay after pickup.` | Genuine extreme delay far past the first ETA (over 25 min excess). This is an operational event, not a data-entry error. Keep it and report it separately. |
| `RS-0072` | 72 | Extreme outlier | pickup_timestamp=2026-11-09 18:38:00; actual_arrival_timestamp=2026-11-09 19:47:00; actual_duration=69 min; first_eta_minutes=32; excess=37 min; notes=`Extreme rain and traffic delay after pickup.` | Genuine extreme delay far past the first ETA (over 25 min excess). This is an operational event, not a data-entry error. Keep it and report it separately. |
| `RS-0104` | 104 | Extreme outlier | pickup_timestamp=2026-11-11 17:13:00; actual_arrival_timestamp=2026-11-11 18:22:00; actual_duration=69 min; first_eta_minutes=26; excess=43 min; notes=`Extreme rain and traffic delay after pickup.` | Genuine extreme delay far past the first ETA (over 25 min excess). This is an operational event, not a data-entry error. Keep it and report it separately. |
| `RS-0012` | 12 | Non-completed: unfinished | delivery_status=unfinished; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-14 08:37:00; first_eta_minutes=31; notes=`Still in transit at the end of the 14-day observation window.` | Normal `unfinished` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0021` | 21 | Non-completed: unfinished | delivery_status=unfinished; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-11 14:47:00; first_eta_minutes=5; notes=`Still in transit at the end of the 14-day observation window.` | Normal `unfinished` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0035` | 35 | Non-completed: unfinished | delivery_status=unfinished; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-06 17:49:00; first_eta_minutes=24; notes=`Still in transit at the end of the 14-day observation window.` | Normal `unfinished` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0050` | 50 | Non-completed: unfinished | delivery_status=unfinished; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-08 10:01:00; first_eta_minutes=13; notes=`Still in transit at the end of the 14-day observation window.` | Normal `unfinished` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0067` | 67 | Non-completed: unfinished | delivery_status=unfinished; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-03 13:28:00; first_eta_minutes=13; notes=`Still in transit at the end of the 14-day observation window.` | Normal `unfinished` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0081` | 81 | Non-completed: unfinished | delivery_status=unfinished; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-06 07:38:00; first_eta_minutes=9; notes=`Still in transit at the end of the 14-day observation window.` | Normal `unfinished` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0098` | 98 | Non-completed: unfinished | delivery_status=unfinished; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-13 07:20:00; first_eta_minutes=9; notes=`Still in transit at the end of the 14-day observation window.` | Normal `unfinished` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0110` | 110 | Non-completed: unfinished | delivery_status=unfinished; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-14 13:29:00; first_eta_minutes=11; notes=`Still in transit at the end of the 14-day observation window.` | Normal `unfinished` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0004` | 4 | Non-completed: cancelled | delivery_status=cancelled; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-15 18:32:00; first_eta_minutes=27; notes=`Customer cancelled after pickup; parcel returned to hub.` | Normal `cancelled` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0019` | 19 | Non-completed: cancelled | delivery_status=cancelled; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-02 08:30:00; first_eta_minutes=16; notes=`Customer cancelled after pickup; parcel returned to hub.` | Normal `cancelled` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0026` | 26 | Non-completed: cancelled | delivery_status=cancelled; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-15 09:51:00; first_eta_minutes=26; notes=`Customer cancelled after pickup; parcel returned to hub.` | Normal `cancelled` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0038` | 38 | Non-completed: cancelled | delivery_status=cancelled; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-09 17:18:00; first_eta_minutes=19; notes=`Customer cancelled after pickup; parcel returned to hub.` | Normal `cancelled` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0047` | 47 | Non-completed: cancelled | delivery_status=cancelled; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-08 10:16:00; first_eta_minutes=20; notes=`Customer cancelled after pickup; parcel returned to hub.` | Normal `cancelled` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0061` | 61 | Non-completed: cancelled | delivery_status=cancelled; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-08 09:49:00; first_eta_minutes=25; notes=`Customer cancelled after pickup; parcel returned to hub.` | Normal `cancelled` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0075` | 75 | Non-completed: cancelled | delivery_status=cancelled; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-08 16:09:00; first_eta_minutes=19; notes=`Customer cancelled after pickup; parcel returned to hub.` | Normal `cancelled` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |
| `RS-0093` | 93 | Non-completed: cancelled | delivery_status=cancelled; actual_arrival_timestamp=(blank); pickup_timestamp=2026-11-15 06:33:00; first_eta_minutes=10; notes=`Customer cancelled after pickup; parcel returned to hub.` | Normal `cancelled` status. A blank actual arrival is expected, not corruption. Exclude from ETA error math. |

Natural blank `actual_arrival_timestamp` rows on non-completed trips are the same 16 rows listed in the last two sections (8 unfinished, 8 cancelled). They are expected blanks and are not counted again as missing-timestamp errors.

## Prime Customer-Trust Example: `RS-0007`

`RS-0007` (row 7) is a completed Kakkanad bicycle trip. Pickup is `2026-11-08 19:44:00`, `first_eta_minutes = 12`, and expected arrival is `2026-11-08 19:56:00`. The raw message is `SMS 1: ETA 9 min; SMS 2: ETA 28 min.` One message gives two different ETAs. The parcel actually arrived at `2026-11-08 19:58:00`, only 2 minutes after the first promise. The first ETA was close, but the conflicting messages confuse the customer. Use this trip as the main customer-trust example in the video walkthrough.

## Additional Consistency Checks

- First ETA formula check: 120 rows checked, 0 mismatches.
- Expected arrival = pickup + first ETA (where both are present): 0 mismatches.
- Order timestamp before pickup (where both are present): 0 violations.
- Timestamps inside the 2026-11-02 to 2026-11-15 window: 0 violations.
- Extra anomalies found beyond the 6 categories: none.

Note: `RS-0023` has a blank `expected_arrival_timestamp` because pickup is blank; this is the derived blank explained in category 3.
