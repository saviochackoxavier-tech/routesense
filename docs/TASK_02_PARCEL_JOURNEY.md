# Task 02 — Follow a Parcel Through Its Journey

**Source file:** `data/raw/deliveries_raw.csv` (raw, unchanged)
**Trips traced:** `RS-0007` (completed, conflicting ETA message), `RS-0012` (unfinished), `RS-0004` (cancelled after pickup)
**All values below are verbatim from the raw CSV.** Timestamps are local IST.

## Why These Three Trips

| Trip | Status | Purpose |
|---|---|---|
| `RS-0007` | `completed` | Shows a completed trip where two different SMS ETA values conflict with each other and with the first promise. |
| `RS-0012` | `unfinished` | Shows a trip still in transit at the end of the window. It has no actual arrival, so it cannot enter ETA error averages. |
| `RS-0004` | `cancelled` | Shows a trip cancelled after pickup. Asha gave a first ETA, but the trip never completed, so it cannot enter ETA error averages. |

---

## Trip 1 — `RS-0007` (Completed, Conflicting ETA Message)

### Raw CSV Snapshot (Verbatim Row)

```csv
trip_id,data_origin,area,delivery_method,order_timestamp,pickup_timestamp,distance_km,time_bucket,weather_condition,first_eta_minutes,expected_arrival_timestamp,revised_eta_message,actual_arrival_timestamp,delivery_status,notes
RS-0007,synthetic_simulated,Kakkanad,bicycle,2026-11-08 19:25:00,2026-11-08 19:44:00,1.4,peak,clear,12,2026-11-08 19:56:00,SMS 1: ETA 9 min; SMS 2: ETA 28 min.,2026-11-08 19:58:00,completed,Two different ETA SMS messages sent from the dispatch desk.
```

| Field | Raw value |
|---|---|
| `trip_id` | `RS-0007` |
| `area` | `Kakkanad` |
| `delivery_method` | `bicycle` |
| `order_timestamp` | `2026-11-08 19:25:00` |
| `pickup_timestamp` | `2026-11-08 19:44:00` |
| `distance_km` | `1.4` |
| `time_bucket` | `peak` (19:44 is inside the 17:00–20:00 peak window) |
| `weather_condition` | `clear` |
| `first_eta_minutes` | `12` |
| `expected_arrival_timestamp` | `2026-11-08 19:56:00` |
| `revised_eta_message` | `SMS 1: ETA 9 min; SMS 2: ETA 28 min.` |
| `actual_arrival_timestamp` | `2026-11-08 19:58:00` |
| `delivery_status` | `completed` |
| `notes` | `Two different ETA SMS messages sent from the dispatch desk.` |

### Step-by-Step Timeline

| Stage | Timestamp / Value | Known at Pickup? (Yes/No) | Plain-English Note |
|---|---|---|---|
| 1. Order placed | `2026-11-08 19:25:00` | Yes | Customer placed the order. The ETA clock has not started. Order time is not an input to the ETA formula. |
| 2. Pickup | `2026-11-08 19:44:00` | Yes | Rider collected the parcel. The 19-minute wait from order to pickup is not part of the delivery ETA. |
| 3. First ETA given | `first_eta_minutes = 12`, expected arrival `2026-11-08 19:56:00` | Yes | Asha promised 12 minutes at pickup, using only pickup-time facts. |
| 4. Revised message | `SMS 1: ETA 9 min; SMS 2: ETA 28 min.` | No | One message gives two different ETAs. The customer cannot tell which one is true. |
| 5. Actual arrival | `2026-11-08 19:58:00` (14 minutes after pickup) | No | Parcel arrived 2 minutes after the first promise. |
| 6. Final status | `completed` | No | Final outcome after the trip. |

### Manual Pickup-ETA Verification

```text
first_eta_minutes = round((distance_km / base_speed_kmh) * 60
                          + area_buffer + peak_buffer + weather_buffer)
```

1. Base travel time: `(1.4 / 12) * 60 = 0.116666... * 60 = 7.00 minutes`
2. Area buffer for Kakkanad: `+0 minutes`
3. Peak buffer for `peak`: `+5 minutes`
4. Weather buffer for `clear`: `+0 minutes`
5. Total before rounding: `7.00 + 0 + 5 + 0 = 12.00 minutes`
6. Round: `12 minutes`

Result: `first_eta_minutes = 12`. Pickup `19:44` plus 12 minutes gives `expected_arrival_timestamp = 19:56`. Both match the raw row.

### What Happened & Customer Experience Takeaway

- At pickup (`19:44`), the customer was told 12 minutes, so the expected arrival was `19:56`.
- Then two SMS messages arrived: one said 9 minutes and the other said 28 minutes.
- If the customer trusted 9 minutes, the parcel looked 5 minutes late (`19:53` vs `19:58`).
- If the customer trusted 28 minutes, the parcel looked 14 minutes early (`20:12` vs `19:58`).
- The parcel actually arrived at `19:58`, 2 minutes after the first promise. The first ETA was close. The revised messages created the confusion.
- For analysis: the conflicting message is post-pickup data. It must not be used to change `first_eta_minutes`, and it must not be averaged as if it were a valid second ETA.

---

## Trip 2 — `RS-0012` (Unfinished / In Transit)

### Raw CSV Snapshot (Verbatim Row)

```csv
trip_id,data_origin,area,delivery_method,order_timestamp,pickup_timestamp,distance_km,time_bucket,weather_condition,first_eta_minutes,expected_arrival_timestamp,revised_eta_message,actual_arrival_timestamp,delivery_status,notes
RS-0012,synthetic_simulated,Edappally,scooter,2026-11-14 08:25:00,2026-11-14 08:37:00,8.1,peak,rain,31,2026-11-14 09:08:00,,,unfinished,Still in transit at the end of the 14-day observation window.
```

| Field | Raw value |
|---|---|
| `trip_id` | `RS-0012` |
| `area` | `Edappally` |
| `delivery_method` | `scooter` |
| `order_timestamp` | `2026-11-14 08:25:00` |
| `pickup_timestamp` | `2026-11-14 08:37:00` |
| `distance_km` | `8.1` |
| `time_bucket` | `peak` (08:37 is inside the 08:30–10:30 peak window) |
| `weather_condition` | `rain` |
| `first_eta_minutes` | `31` |
| `expected_arrival_timestamp` | `2026-11-14 09:08:00` |
| `revised_eta_message` | (blank) |
| `actual_arrival_timestamp` | (blank) |
| `delivery_status` | `unfinished` |
| `notes` | `Still in transit at the end of the 14-day observation window.` |

### Step-by-Step Timeline

| Stage | Timestamp / Value | Known at Pickup? (Yes/No) | Plain-English Note |
|---|---|---|---|
| 1. Order placed | `2026-11-14 08:25:00` | Yes | Customer placed the order. The ETA clock has not started. Order time is not an input to the ETA formula. |
| 2. Pickup | `2026-11-14 08:37:00` | Yes | Rider collected the parcel. The 12-minute wait from order to pickup is not part of the delivery ETA. |
| 3. First ETA given | `first_eta_minutes = 31`, expected arrival `2026-11-14 09:08:00` | Yes | Asha promised 31 minutes at pickup, using only pickup-time facts. |
| 4. Revised message | (blank, no message recorded) | No | No ETA update was recorded in the raw data. |
| 5. Actual arrival | (blank, not recorded) | No | The trip was still in transit at the end of the window. There is no actual arrival to compare with the promise. |
| 6. Final status | `unfinished` | No | Final outcome after the trip. |

### Manual Pickup-ETA Verification

```text
first_eta_minutes = round((distance_km / base_speed_kmh) * 60
                          + area_buffer + peak_buffer + weather_buffer)
```

1. Base travel time: `(8.1 / 25) * 60 = 0.324 * 60 = 19.44 minutes`
2. Area buffer for Edappally: `+3 minutes`
3. Peak buffer for `peak`: `+5 minutes`
4. Weather buffer for `rain`: `+4 minutes`
5. Total before rounding: `19.44 + 3 + 5 + 4 = 31.44 minutes`
6. Round: `31 minutes`

Result: `first_eta_minutes = 31`. Pickup `08:37` plus 31 minutes gives `expected_arrival_timestamp = 09:08`. Both match the raw row.

### What Happened & Customer Experience Takeaway

- At pickup, the customer was promised 31 minutes, with an expected arrival of `09:08`.
- The raw file has no actual arrival and no revised message for this trip. The note says the parcel was still in transit at the end of the 14-day window.
- The customer never got a recorded delivery outcome. Asha cannot tell from this row whether the 31-minute promise was met.
- For analysis: this trip has no actual arrival. Do not treat the blank as an error and do not put it into ETA error averages. Report it as unfinished and keep it out of completed-trip error statistics. The blank `actual_arrival_timestamp` is expected for an unfinished trip.

---

## Trip 3 — `RS-0004` (Cancelled After Pickup)

### Raw CSV Snapshot (Verbatim Row)

```csv
trip_id,data_origin,area,delivery_method,order_timestamp,pickup_timestamp,distance_km,time_bucket,weather_condition,first_eta_minutes,expected_arrival_timestamp,revised_eta_message,actual_arrival_timestamp,delivery_status,notes
RS-0004,synthetic_simulated,Edappally,bicycle,2026-11-15 18:21:00,2026-11-15 18:32:00,3.8,peak,clear,27,2026-11-15 18:59:00,,,cancelled,Customer cancelled after pickup; parcel returned to hub.
```

| Field | Raw value |
|---|---|
| `trip_id` | `RS-0004` |
| `area` | `Edappally` |
| `delivery_method` | `bicycle` |
| `order_timestamp` | `2026-11-15 18:21:00` |
| `pickup_timestamp` | `2026-11-15 18:32:00` |
| `distance_km` | `3.8` |
| `time_bucket` | `peak` (18:32 is inside the 17:00–20:00 peak window) |
| `weather_condition` | `clear` |
| `first_eta_minutes` | `27` |
| `expected_arrival_timestamp` | `2026-11-15 18:59:00` |
| `revised_eta_message` | (blank) |
| `actual_arrival_timestamp` | (blank) |
| `delivery_status` | `cancelled` |
| `notes` | `Customer cancelled after pickup; parcel returned to hub.` |

### Step-by-Step Timeline

| Stage | Timestamp / Value | Known at Pickup? (Yes/No) | Plain-English Note |
|---|---|---|---|
| 1. Order placed | `2026-11-15 18:21:00` | Yes | Customer placed the order. The ETA clock has not started. Order time is not an input to the ETA formula. |
| 2. Pickup | `2026-11-15 18:32:00` | Yes | Rider collected the parcel. The 11-minute wait from order to pickup is not part of the delivery ETA. |
| 3. First ETA given | `first_eta_minutes = 27`, expected arrival `2026-11-15 18:59:00` | Yes | Asha promised 27 minutes at pickup, using only pickup-time facts. |
| 4. Revised message | (blank, no message recorded) | No | No ETA update was recorded in the raw data. |
| 5. Actual arrival | (blank, not recorded) | No | The customer cancelled after pickup and the parcel returned to the hub. No delivery happened. |
| 6. Final status | `cancelled` | No | Final outcome after the trip. |

### Manual Pickup-ETA Verification

```text
first_eta_minutes = round((distance_km / base_speed_kmh) * 60
                          + area_buffer + peak_buffer + weather_buffer)
```

1. Base travel time: `(3.8 / 12) * 60 = 0.316666... * 60 = 19.00 minutes`
2. Area buffer for Edappally: `+3 minutes`
3. Peak buffer for `peak`: `+5 minutes`
4. Weather buffer for `clear`: `+0 minutes`
5. Total before rounding: `19.00 + 3 + 5 + 0 = 27.00 minutes`
6. Round: `27 minutes`

Result: `first_eta_minutes = 27`. Pickup `18:32` plus 27 minutes gives `expected_arrival_timestamp = 18:59`. Both match the raw row.

### What Happened & Customer Experience Takeaway

- At pickup (`18:32`), the customer was told 27 minutes, with an expected arrival of `18:59`.
- The customer then cancelled after pickup. The parcel returned to the hub, and no delivery happened.
- The customer did receive a first ETA that was valid at pickup time. The trip outcome is a cancellation, not a late delivery.
- For analysis: this trip has no actual arrival. Do not treat the blank as an error and do not put it into ETA error averages. Report it as cancelled and keep it out of completed-trip error statistics. The blank `actual_arrival_timestamp` is expected for a cancelled trip.
