# Raw Field Notes — RouteSense L0

These notes support the raw file `data/raw/deliveries_raw.csv`. They are split
into two separate sections: local observations used to shape the simulation,
and a clear declaration that the trip records are synthetic.

## (a) Real Kochi Observations

These are qualitative local patterns for Edappally and Kakkanad. They are used
to choose realistic areas, speeds, buffers, and delays. They are not measured
from real customer orders.

- **Peak traffic windows:** Traffic is slower around the morning school and
  office peak (about 8:30–10:30 AM) and the evening return peak (about
  5:00–8:00 PM). Delivery times rise in these windows.
- **Edappally:** The junction and nearby signal points (for example Edappally
  Junction and the Palarivattom side) cause stop-and-go traffic. A scooter can
  filter through gaps, but a bicycle is more exposed to delays. A small area
  buffer is reasonable for Edappally.
- **Kakkanad:** The Infopark and Seaport–Airport Road corridors have long
  stretches with fewer stops off peak. Peak-hour queues and campus entry checks
  still add time, but the area has less junction congestion than Edappally.
- **Monsoon and rain slowdowns:** Rain reduces visibility and road grip. Riders
  slow down, waterlogging appears at low points, and parcels need extra care.
  Rain adds a real delay to both scooter and bicycle trips.
- **Scooter vs. bicycle:** A scooter is faster on longer trips and can weave
  through slow traffic. A bicycle is slower, more affected by rain and heat,
  and better suited to short local trips. In the simulation, scooter speed is
  25 km/h and bicycle speed is 12 km/h.
- **Signal bottlenecks:** Signals, U-turns, and junction waits add a roughly
  fixed time cost rather than a distance-based cost. This is why the ETA rule
  uses simple area and peak buffers.

## (b) Simulated Dataset Declaration

**The 120 trip records in `data/raw/deliveries_raw.csv` are synthetic and
simulated. They are not real customer orders, real riders, or real parcels.**

- Every row has `data_origin = "synthetic_simulated"`.
- The data uses a fixed random seed of 42 for reproducibility.
- The window is 14 days, from 2026-11-02 to 2026-11-15, in Indian Standard
  Time (IST, UTC+05:30).
- The file contains 116 unique simulated trips plus 4 exact duplicate rows.
- The records include completed, unfinished, and cancelled trips.
- The file intentionally includes known imperfections for later audit and
  cleaning loops: 4 exact duplicates, 5 conflicting revised ETA messages, 3
  completed trips with an extra missing timestamp (one pickup, one actual
  arrival, and one order time), 3 impossible durations where actual arrival is
  before pickup, and 4 extreme rain/traffic delays. Unfinished and cancelled
  trips also have blank actual arrival times, as expected.
- All timestamps are synthetic. No personal details, phone numbers, addresses,
  or customer names are included.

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
