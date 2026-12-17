# Data Dictionary — RouteSense L0 Raw Dataset

**File:** `data/raw/deliveries_raw.csv`
**Rows:** 120 data rows (116 unique simulated trips plus 4 exact duplicate rows)
**Window:** 2026-11-02 to 2026-11-15, Indian Standard Time (IST, UTC+05:30)
**Random seed:** 42

**Synthetic data notice:** Every row has `data_origin = "synthetic_simulated"`.
These records are simulated from local Kochi patterns. They are not real
customer orders, riders, or parcels.

## Column Definitions

| Column | Type | Allowed values / format | Definition |
|---|---|---|---|
| `trip_id` | string | `RS-0001` to `RS-0116` | Trip identifier. Four IDs repeat because the raw file includes 4 exact duplicate rows: `RS-0010`, `RS-0045`, `RS-0078`, `RS-0109`. |
| `data_origin` | string | `synthetic_simulated` | Source label for every simulated row. |
| `area` | string | `Edappally`, `Kakkanad` | Delivery area in Kochi. |
| `delivery_method` | string | `scooter`, `bicycle` | Vehicle used for the trip. |
| `order_timestamp` | string | `YYYY-MM-DD HH:MM:SS` IST, or blank | Time the customer order was recorded. Blank for `RS-0089` (missing intake timestamp). |
| `pickup_timestamp` | string | `YYYY-MM-DD HH:MM:SS` IST, or blank | Time the rider picked up the parcel. The ETA clock starts here. Blank for `RS-0023` (missing pickup scan). |
| `distance_km` | number | One decimal place, kilometres | Estimated pickup-to-drop distance known at pickup. |
| `time_bucket` | string | `peak`, `off_peak` | Pickup-time traffic bucket from the pickup clock in IST. `peak` means `08:30 <= clock < 10:30` or `17:00 <= clock < 20:00`; all other pickup times are `off_peak`. |
| `weather_condition` | string | `clear`, `rain` | Weather condition known at pickup. |
| `first_eta_minutes` | integer | Whole minutes | First ETA given at pickup, in minutes from pickup. Uses the formula below and only pickup-time facts. |
| `expected_arrival_timestamp` | string | `YYYY-MM-DD HH:MM:SS` IST, or blank | Expected arrival from pickup: `pickup_timestamp + first_eta_minutes`. Blank when pickup is blank. This is a derived field, not an input to the ETA formula. |
| `revised_eta_message` | string | Free text, or blank | Later SMS or app ETA update text. Five rows contain two different ETA minute values in one message (conflicting messages). This is a post-pickup field and is never used in the formula. |
| `actual_arrival_timestamp` | string | `YYYY-MM-DD HH:MM:SS` IST, or blank | Actual drop-off time. Blank for unfinished and cancelled trips. Also blank for `RS-0056` (missing drop-off scan) and may be earlier than pickup in 3 impossible-duration rows. |
| `delivery_status` | string | `completed`, `unfinished`, `cancelled` | Final outcome recorded for the trip. |
| `notes` | string | Free text | Short synthetic operator note. Notes are not formula inputs. |

**Note on `trip_id`:** `trip_id` values (`RS-0001`, `RS-0002`, ...) are unique
system identifiers, not chronological sequence numbers. All time-series
analysis sorts by `pickup_timestamp`.

## Pickup-Only First ETA Formula

This is the exact required formula:

```text
first_eta_minutes = round((distance_km / base_speed_kmh) * 60
                          + area_buffer + peak_buffer + weather_buffer)
```

| Input | Value | Source known at pickup? |
|---|---|---|
| `base_speed_kmh` | `scooter = 25 km/h`, `bicycle = 12 km/h` | Yes: delivery method is known at pickup. |
| `area_buffer` | `Edappally = +3 min`, `Kakkanad = +0 min` | Yes: area is known at pickup. |
| `peak_buffer` | `peak = +5 min`, `off_peak = +0 min` | Yes: pickup clock is known at pickup. |
| `weather_buffer` | `rain = +4 min`, `clear = +0 min` | Yes: weather at pickup is known at pickup. |

Rounding: round to the nearest whole minute, with exact halves rounded up. The
generator avoids exact half-minute ties, so ordinary paper rounding and Python
`round()` give the same integer for every row.

### No-Leakage Rule

`first_eta_minutes` uses only these pickup-time fields: `distance_km`,
`delivery_method`, `area`, `time_bucket`, and `weather_condition`. It never
uses `actual_arrival_timestamp`, `revised_eta_message`, `delivery_status`,
`notes`, or any post-pickup event.

## Worked Manual Example (Trip `RS-0002`)

Raw values for `RS-0002`:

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

1. Base travel time: `(7.6 / 25) * 60 = 0.304 * 60 = 18.24 minutes`
2. Area buffer for Edappally: `+3 minutes`
3. Peak buffer for off_peak: `+0 minutes`
4. Weather buffer for clear: `+0 minutes`
5. Total before rounding: `18.24 + 3 + 0 + 0 = 21.24 minutes`
6. Round to nearest whole minute: `21 minutes`

Result: `first_eta_minutes = 21`. Pickup at `15:31` plus 21 minutes gives
`expected_arrival_timestamp = 15:52`. Both match the raw row.

## Known Raw Imperfections (For Later Loops)

| Imperfection | Count | Trip IDs / raw rows |
|---|---|---|
| Exact duplicate rows | 4 | Raw rows 117–120 duplicate `RS-0010`, `RS-0045`, `RS-0078`, `RS-0109` |
| Conflicting revised ETA messages | 5 | `RS-0007`, `RS-0029`, `RS-0052`, `RS-0083`, `RS-0112` |
| Extra missing timestamp on a completed trip | 3 | `RS-0023` (pickup), `RS-0056` (actual arrival), `RS-0089` (order) |
| Impossible duration (`actual_arrival < pickup`) | 3 | `RS-0031`, `RS-0064`, `RS-0101` |
| Extreme rain/traffic delay outlier | 4 | `RS-0014`, `RS-0041`, `RS-0072`, `RS-0104` |

## Actual Duration Simulation Assumption

Transparent note: the raw `actual_arrival_timestamp` was not simulated from an
independent speed model. For normal completed trips, it starts from the
pickup-time ETA and adds delay and noise.

- **Formula:** `actual_duration = max(2, round_half_up(first_eta_minutes + unmodeled_delay_bias + noise))`
- **Unmodeled delay bias values (minutes):**
  - Base (every trip): **+1.5 min**
  - `Edappally`: **+1.5 min**
  - `bicycle`: **+2.0 min**
  - `peak`: **+1.0 min**
  - `rain`: **+1.5 min**
  - *(Maximum stacked bias before noise = +7.5 min for Edappally + bicycle + peak + rain)*
- **Noise:** `gauss(0.0, 3.0)` clipped to `[-8.0, +8.0]` minutes
- **Outliers / Impossible rows:** Outlier trips add `randint(35, 55)` min; impossible trips place actual arrival `randint(5, 15)` min *before* pickup; unfinished and cancelled trips leave actual arrival blank.
- **Plain-English Meaning:** The bias represents real-world delays that Asha's simple pickup ETA formula does **not** include: signal waiting, building/gate entry, customer handover, and parking.
- **Honest Limitation Statement:** *"Because these delays are built into the simulation, L0 findings test Asha's simple formula against these stated operational assumptions—not against real customer data. This is a documented limitation of the synthetic L0 dataset."*
