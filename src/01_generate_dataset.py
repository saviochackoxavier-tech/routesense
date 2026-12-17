#!/usr/bin/env python3
"""Generate the RouteSense L0 raw synthetic delivery dataset.

Task 01 / Loop 1. Uses only the Python 3 standard library.
Fixed random seed: 42.
Raw data is immutable: if data/raw/deliveries_raw.csv already exists, this
script leaves it untouched and exits successfully.
"""

import csv
import hashlib
import math
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
RAW_CSV = RAW_DIR / "deliveries_raw.csv"

SEED = 42
DATA_ORIGIN = "synthetic_simulated"
START_DATE = date(2026, 11, 2)
WINDOW_DAYS = 14
N_UNIQUE_TRIPS = 116

# Forces include one local Indian Standard Time clock. Timestamps are stored
# without a timezone suffix and are understood to be IST (UTC+05:30).
COLUMNS = [
    "trip_id",
    "data_origin",
    "area",
    "delivery_method",
    "order_timestamp",
    "pickup_timestamp",
    "distance_km",
    "time_bucket",
    "weather_condition",
    "first_eta_minutes",
    "expected_arrival_timestamp",
    "revised_eta_message",
    "actual_arrival_timestamp",
    "delivery_status",
    "notes",
]

# Mandatory paper-calculable formula inputs (known at pickup only).
BASE_SPEED_KMH = {"scooter": 25.0, "bicycle": 12.0}
AREA_BUFFER = {"Edappally": 3, "Kakkanad": 0}
PEAK_BUFFER = {"peak": 5, "off_peak": 0}
WEATHER_BUFFER = {"rain": 4, "clear": 0}

# Disjoint intentional anomaly sets. Every set contains completed trips only
# unless noted, so each anomaly is easy to audit in Loops 3 and 4.
DUPLICATE_IDS = ["RS-0010", "RS-0045", "RS-0078", "RS-0109"]
MISSING_PICKUP_ID = "RS-0023"
MISSING_ACTUAL_ID = "RS-0056"
MISSING_ORDER_ID = "RS-0089"
IMPOSSIBLE_IDS = ["RS-0031", "RS-0064", "RS-0101"]
OUTLIER_IDS = ["RS-0014", "RS-0041", "RS-0072", "RS-0104"]
CONFLICT_IDS = ["RS-0007", "RS-0029", "RS-0052", "RS-0083", "RS-0112"]

CANCELLED_IDS = {
    "RS-0004",
    "RS-0019",
    "RS-0026",
    "RS-0038",
    "RS-0047",
    "RS-0061",
    "RS-0075",
    "RS-0093",
}
UNFINISHED_IDS = {
    "RS-0012",
    "RS-0021",
    "RS-0035",
    "RS-0050",
    "RS-0067",
    "RS-0081",
    "RS-0098",
    "RS-0110",
}

# Peak windows: 08:30 <= clock < 10:30 and 17:00 <= clock < 20:00 IST.
MORNING_PEAK = (8 * 60 + 30, 10 * 60 + 30)
EVENING_PEAK = (17 * 60, 20 * 60)
OFF_PEAK_RANGES = [
    (6 * 60, 8 * 60 + 30),
    (10 * 60 + 30, 17 * 60),
    (20 * 60, 22 * 60 + 1),
]


def round_half_up(value: float) -> int:
    """Round to the nearest whole number, with exact halves rounded up."""
    return int(math.floor(value + 0.5))


def eta_formula(distance_km: float, delivery_method: str, area: str,
                time_bucket: str, weather_condition: str) -> tuple[int, float]:
    """Return (first_eta_minutes, unrounded value).

    Exact required form:
      round((distance_km / base_speed_kmh) * 60
            + area_buffer + peak_buffer + weather_buffer)
    """
    raw = (
        (distance_km / BASE_SPEED_KMH[delivery_method]) * 60
        + AREA_BUFFER[area]
        + PEAK_BUFFER[time_bucket]
        + WEATHER_BUFFER[weather_condition]
    )
    return round_half_up(raw), raw


def is_peak_clock(minute_of_day: int) -> bool:
    """True when the pickup clock is inside a peak window (IST)."""
    return (
        MORNING_PEAK[0] <= minute_of_day < MORNING_PEAK[1]
        or EVENING_PEAK[0] <= minute_of_day < EVENING_PEAK[1]
    )


def draw_pickup_minute(rng: random.Random, time_bucket: str) -> int:
    """Draw a pickup minute-of-day that matches time_bucket exactly."""
    if time_bucket == "peak":
        if rng.random() < 0.5:
            return rng.randrange(MORNING_PEAK[0], MORNING_PEAK[1])
        return rng.randrange(EVENING_PEAK[0], EVENING_PEAK[1])
    ranges = OFF_PEAK_RANGES
    start, end = ranges[rng.randrange(len(ranges))]
    return rng.randrange(start, end)


def draw_distance(rng: random.Random, delivery_method: str) -> float:
    if delivery_method == "scooter":
        return round(rng.uniform(1.5, 9.0), 1)
    return round(rng.uniform(0.8, 5.0), 1)


def pick_non_tie_distance(rng: random.Random, delivery_method: str, area: str,
                          time_bucket: str, weather_condition: str) -> tuple[float, int]:
    """Draw a distance whose raw ETA is not an exact half-minute tie.

    This keeps Python round() and ordinary paper rounding identical for every
    generated row.
    """
    for _ in range(100):
        distance = draw_distance(rng, delivery_method)
        eta, raw = eta_formula(distance, delivery_method, area, time_bucket, weather_condition)
        fractional = raw - math.floor(raw)
        if abs(fractional - 0.5) > 1e-9:
            return distance, eta
    raise RuntimeError("Could not draw a non-tied distance")


def fmt_ts(value: datetime | None) -> str:
    if value is None:
        return ""
    return value.strftime("%Y-%m-%d %H:%M:%S")


def parse_ts(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")


def build_rows(rng: random.Random) -> list[dict]:
    rows: list[dict] = []
    normal_notes = [
        "Rider left pickup point on time.",
        "Customer requested gate delivery.",
        "Rider followed the standard route.",
        "Parcel handed over at the front desk.",
    ]

    for number in range(1, N_UNIQUE_TRIPS + 1):
        trip_id = f"RS-{number:04d}"
        is_outlier = trip_id in OUTLIER_IDS
        is_conflict = trip_id in CONFLICT_IDS
        is_impossible = trip_id in IMPOSSIBLE_IDS

        if trip_id in CANCELLED_IDS:
            status = "cancelled"
        elif trip_id in UNFINISHED_IDS:
            status = "unfinished"
        else:
            status = "completed"

        area = rng.choices(["Edappally", "Kakkanad"], weights=[0.55, 0.45], k=1)[0]
        method = rng.choices(["scooter", "bicycle"], weights=[0.65, 0.35], k=1)[0]

        if is_outlier:
            time_bucket = "peak"
            weather = "rain"
        else:
            time_bucket = rng.choices(["peak", "off_peak"], weights=[0.45, 0.55], k=1)[0]
            weather = rng.choices(["clear", "rain"], weights=[0.70, 0.30], k=1)[0]

        day_offset = rng.randrange(WINDOW_DAYS)
        pickup_minute = draw_pickup_minute(rng, time_bucket)
        assert is_peak_clock(pickup_minute) == (time_bucket == "peak")
        pickup_dt = datetime.combine(START_DATE + timedelta(days=day_offset), time(0, 0)) + timedelta(
            minutes=pickup_minute
        )
        order_dt = pickup_dt - timedelta(minutes=rng.randint(5, 20))

        distance_km, first_eta = pick_non_tie_distance(
            rng, method, area, time_bucket, weather
        )
        expected_dt = pickup_dt + timedelta(minutes=first_eta)

        revised_message = ""
        actual_dt: datetime | None = None
        notes = rng.choice(normal_notes)

        if status in {"unfinished", "cancelled"}:
            actual_dt = None
            if status == "cancelled":
                notes = "Customer cancelled after pickup; parcel returned to hub."
            else:
                notes = "Still in transit at the end of the 14-day observation window."
        elif is_outlier:
            delay = rng.randint(35, 55)
            actual_dt = pickup_dt + timedelta(minutes=first_eta + delay)
            notes = "Extreme rain and traffic delay after pickup."
        elif is_impossible:
            actual_dt = pickup_dt - timedelta(minutes=rng.randint(5, 15))
            notes = "Drop-off scan appears earlier than pickup scan; likely scan error."
        else:
            bias = 1.5
            if area == "Edappally":
                bias += 1.5
            if method == "bicycle":
                bias += 2.0
            if time_bucket == "peak":
                bias += 1.0
            if weather == "rain":
                bias += 1.5
            noise = max(-8.0, min(8.0, rng.gauss(0.0, 3.0)))
            actual_duration = max(2, round_half_up(first_eta + bias + noise))
            actual_dt = pickup_dt + timedelta(minutes=actual_duration)

        if status == "completed":
            if is_conflict:
                first_value = max(5, first_eta - rng.randint(2, 6))
                second_value = first_eta + rng.randint(8, 16)
                revised_message = (
                    f"SMS 1: ETA {first_value} min; SMS 2: ETA {second_value} min."
                )
                notes = "Two different ETA SMS messages sent from the dispatch desk."
            elif rng.random() < 0.30:
                revised_value = max(5, first_eta + rng.randint(-4, 10))
                revised_message = f"SMS update: revised ETA {revised_value} min."

        order_ts = fmt_ts(order_dt)
        pickup_ts = fmt_ts(pickup_dt)
        expected_ts = fmt_ts(expected_dt)
        actual_ts = fmt_ts(actual_dt)

        if trip_id == MISSING_PICKUP_ID:
            pickup_ts = ""
            expected_ts = ""
            notes = "Pickup scan missing in the app."
        elif trip_id == MISSING_ACTUAL_ID:
            actual_ts = ""
            notes = "Drop-off scan missing in the app."
        elif trip_id == MISSING_ORDER_ID:
            order_ts = ""
            notes = "Order timestamp not recorded at intake."

        rows.append(
            {
                "trip_id": trip_id,
                "data_origin": DATA_ORIGIN,
                "area": area,
                "delivery_method": method,
                "order_timestamp": order_ts,
                "pickup_timestamp": pickup_ts,
                "distance_km": f"{distance_km:.1f}",
                "time_bucket": time_bucket,
                "weather_condition": weather,
                "first_eta_minutes": str(first_eta),
                "expected_arrival_timestamp": expected_ts,
                "revised_eta_message": revised_message,
                "actual_arrival_timestamp": actual_ts,
                "delivery_status": status,
                "notes": notes,
            }
        )

    # Append exact duplicate rows at the end so the earlier row is clearly the
    # original and the later row is the duplicate to remove during cleaning.
    by_id = {row["trip_id"]: row for row in rows}
    for duplicate_id in DUPLICATE_IDS:
        rows.append(dict(by_id[duplicate_id]))

    return rows


def main() -> None:
    if RAW_CSV.exists():
        print(f"Raw dataset already exists and is locked: {RAW_CSV}")
        print("No changes were made to data/raw/.")
        return

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    rows = build_rows(rng)

    with RAW_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    digest = hashlib.sha256(RAW_CSV.read_bytes()).hexdigest()
    print(f"Wrote {len(rows)} rows to {RAW_CSV}")
    print(f"Seed: {SEED}")
    print(f"SHA-256: {digest}")

    statuses: dict[str, int] = {}
    areas: dict[str, int] = {}
    methods: dict[str, int] = {}
    for row in rows:
        statuses[row["delivery_status"]] = statuses.get(row["delivery_status"], 0) + 1
        areas[row["area"]] = areas.get(row["area"], 0) + 1
        methods[row["delivery_method"]] = methods.get(row["delivery_method"], 0) + 1
    print(f"Statuses: {statuses}")
    print(f"Areas: {areas}")
    print(f"Methods: {methods}")


if __name__ == "__main__":
    main()
