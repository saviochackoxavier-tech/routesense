#!/usr/bin/env python3
"""Task 03 / Loop 3: audit the raw RouteSense dataset for anomalies.

Reads data/raw/deliveries_raw.csv and writes docs/TASK_03_ANOMALY_AUDIT.md.
Never modifies raw data. Uses only the Python 3 standard library.
"""

import csv
import hashlib
import math
import re
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_CSV = BASE_DIR / "data" / "raw" / "deliveries_raw.csv"
REPORT_PATH = BASE_DIR / "docs" / "TASK_03_ANOMALY_AUDIT.md"

TS_COLUMNS = [
    "order_timestamp",
    "pickup_timestamp",
    "expected_arrival_timestamp",
    "actual_arrival_timestamp",
]
TS_FORMAT = "%Y-%m-%d %H:%M:%S"

BASE_SPEED_KMH = {"scooter": 25.0, "bicycle": 12.0}
AREA_BUFFER = {"Edappally": 3, "Kakkanad": 0}
PEAK_BUFFER = {"peak": 5, "off_peak": 0}
WEATHER_BUFFER = {"rain": 4, "clear": 0}


def parse_ts(value):
    return datetime.strptime(value, TS_FORMAT)


def round_half_up(value):
    return int(math.floor(value + 0.5))


def load_rows():
    with RAW_CSV.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        columns = reader.fieldnames
        rows = []
        for index, row in enumerate(reader, start=1):
            rows.append({"row_no": index, "values": row})
    return columns, rows


def find_duplicates(columns, rows):
    first_seen = {}
    flagged = []
    for item in rows:
        row = item["values"]
        key = tuple(row[col] for col in columns)
        if key in first_seen:
            original = first_seen[key]
            flagged.append(
                {
                    "trip_id": row["trip_id"],
                    "row_no": item["row_no"],
                    "detail": (
                        f"Exact copy of raw row {original['row_no']} "
                        f"(`{row['trip_id']}`); pickup={row['pickup_timestamp']}, "
                        f"distance={row['distance_km']}, "
                        f"actual={row['actual_arrival_timestamp'] or '(blank)'}"
                    ),
                    "why": "All 15 fields match an earlier row. Keeping it inflates counts and averages.",
                }
            )
        else:
            first_seen[key] = item
    return flagged


def find_conflicting_messages(rows):
    flagged = []
    for item in rows:
        row = item["values"]
        message = row["revised_eta_message"]
        if not message:
            continue
        values = [int(v) for v in re.findall(r"ETA\s+(\d+)\s*min", message)]
        if len(set(values)) > 1:
            flagged.append(
                {
                    "trip_id": row["trip_id"],
                    "row_no": item["row_no"],
                    "detail": (
                        f"first_eta_minutes={row['first_eta_minutes']}; "
                        f"revised_eta_message=`{message}`; "
                        f"ETA values found={sorted(set(values))}"
                    ),
                    "why": (
                        "One message gives two different ETA values. The customer cannot tell "
                        "which estimate to trust. The message is post-pickup and is not a formula input."
                    ),
                }
            )
    return flagged


def find_missing_timestamps(rows):
    extra = []
    natural = []
    for item in rows:
        row = item["values"]
        status = row["delivery_status"]
        blank_fields = [col for col in TS_COLUMNS if row[col] == ""]
        if not blank_fields:
            continue

        extra_fields = []
        for col in blank_fields:
            if status in {"unfinished", "cancelled"} and col == "actual_arrival_timestamp":
                continue
            extra_fields.append(col)

        if extra_fields:
            detail = "; ".join(f"{col}=(blank)" for col in extra_fields)
            if "expected_arrival_timestamp" in extra_fields and "pickup_timestamp" in extra_fields:
                detail += "; expected_arrival_timestamp is derived from the missing pickup"
            extra.append(
                {
                    "trip_id": row["trip_id"],
                    "row_no": item["row_no"],
                    "detail": f"{detail}; delivery_status={status}; notes=`{row['notes']}`",
                    "why": (
                        "Completed trip with a missing timestamp. Do not invent a time. "
                        "A missing actual time blocks error math; a missing order time does not change the ETA formula."
                    ),
                }
            )

        if status in {"unfinished", "cancelled"} and "actual_arrival_timestamp" in blank_fields:
            natural.append(item)

    return extra, natural


def find_impossible_durations(rows):
    flagged = []
    for item in rows:
        row = item["values"]
        pickup = row["pickup_timestamp"]
        actual = row["actual_arrival_timestamp"]
        if not pickup or not actual:
            continue
        pickup_dt = parse_ts(pickup)
        actual_dt = parse_ts(actual)
        if actual_dt < pickup_dt:
            minutes = (actual_dt - pickup_dt).total_seconds() / 60
            flagged.append(
                {
                    "trip_id": row["trip_id"],
                    "row_no": item["row_no"],
                    "detail": (
                        f"pickup_timestamp={pickup}; actual_arrival_timestamp={actual}; "
                        f"actual minus pickup={minutes:.0f} min; first_eta_minutes={row['first_eta_minutes']}"
                    ),
                    "why": (
                        "Drop-off is recorded before pickup, which is physically impossible. "
                        "Likely a scan error; the actual time cannot be used in ETA error math."
                    ),
                }
            )
    return flagged


def find_extreme_outliers(rows):
    flagged = []
    for item in rows:
        row = item["values"]
        pickup = row["pickup_timestamp"]
        actual = row["actual_arrival_timestamp"]
        if not pickup or not actual:
            continue
        pickup_dt = parse_ts(pickup)
        actual_dt = parse_ts(actual)
        duration = (actual_dt - pickup_dt).total_seconds() / 60
        if duration <= 0:
            continue
        first_eta = int(row["first_eta_minutes"])
        excess = duration - first_eta
        if excess > 25:
            flagged.append(
                {
                    "trip_id": row["trip_id"],
                    "row_no": item["row_no"],
                    "detail": (
                        f"pickup_timestamp={pickup}; actual_arrival_timestamp={actual}; "
                        f"actual_duration={duration:.0f} min; first_eta_minutes={first_eta}; "
                        f"excess={excess:.0f} min; notes=`{row['notes']}`"
                    ),
                    "why": (
                        "Genuine extreme delay far past the first ETA (over 25 min excess). "
                        "This is an operational event, not a data-entry error. Keep it and report it separately."
                    ),
                }
            )
    return flagged


def find_non_completed(rows):
    flagged = []
    for item in rows:
        row = item["values"]
        status = row["delivery_status"]
        if status in {"unfinished", "cancelled"}:
            flagged.append(
                {
                    "trip_id": row["trip_id"],
                    "row_no": item["row_no"],
                    "detail": (
                        f"delivery_status={status}; actual_arrival_timestamp=(blank); "
                        f"pickup_timestamp={row['pickup_timestamp'] or '(blank)'}; "
                        f"first_eta_minutes={row['first_eta_minutes']}; notes=`{row['notes']}`"
                    ),
                    "why": (
                        f"Normal `{status}` status. A blank actual arrival is expected, not corruption. "
                        "Exclude from ETA error math."
                    ),
                }
            )
    return flagged


def consistency_checks(rows):
    formula_mismatch = []
    expected_mismatch = []
    order_mismatch = []
    window_mismatch = []
    start_date = "2026-11-02"
    end_date = "2026-11-15"

    for item in rows:
        row = item["values"]
        raw = (
            (float(row["distance_km"]) / BASE_SPEED_KMH[row["delivery_method"]]) * 60
            + AREA_BUFFER[row["area"]]
            + PEAK_BUFFER[row["time_bucket"]]
            + WEATHER_BUFFER[row["weather_condition"]]
        )
        if round_half_up(raw) != int(row["first_eta_minutes"]):
            formula_mismatch.append((item["row_no"], row["trip_id"]))

        pickup = row["pickup_timestamp"]
        expected = row["expected_arrival_timestamp"]
        if pickup and expected:
            delta = (parse_ts(expected) - parse_ts(pickup)).total_seconds() / 60
            if delta != int(row["first_eta_minutes"]):
                expected_mismatch.append((item["row_no"], row["trip_id"]))

        order = row["order_timestamp"]
        if order and pickup:
            if parse_ts(order) >= parse_ts(pickup):
                order_mismatch.append((item["row_no"], row["trip_id"]))

        for col in TS_COLUMNS:
            value = row[col]
            if not value:
                continue
            day = value[:10]
            if not (start_date <= day <= end_date):
                window_mismatch.append((item["row_no"], row["trip_id"], col, value))

    return {
        "formula_checked": len(rows),
        "formula_mismatch": formula_mismatch,
        "expected_mismatch": expected_mismatch,
        "order_mismatch": order_mismatch,
        "window_mismatch": window_mismatch,
    }


def build_report(columns, rows, sha256):
    duplicates = find_duplicates(columns, rows)
    conflicts = find_conflicting_messages(rows)
    extra_missing, natural_blank = find_missing_timestamps(rows)
    impossible = find_impossible_durations(rows)
    outliers = find_extreme_outliers(rows)
    non_completed = find_non_completed(rows)
    checks = consistency_checks(rows)

    unfinished = [x for x in non_completed if x["detail"].startswith("delivery_status=unfinished")]
    cancelled = [x for x in non_completed if x["detail"].startswith("delivery_status=cancelled")]

    lines = []
    lines.append("# Task 03 — Anomaly Audit Report")
    lines.append("")
    lines.append("**Source file:** `data/raw/deliveries_raw.csv` (read only; never modified)")
    lines.append(f"**Rows scanned:** {len(rows)} data rows (header excluded)")
    lines.append(f"**Raw SHA-256:** `{sha256}`")
    lines.append("**Script:** `src/02_audit_records.py`")
    lines.append("")
    lines.append(
        "Raw row numbers below count data rows only. Data row 1 is `RS-0001`; "
        "the header is not counted."
    )
    lines.append("")
    lines.append("## Summary Count Table")
    lines.append("")
    lines.append("| Category | Count | Data Error vs. Operational vs. Status | Recommended Handling in Loop 4 |")
    lines.append("|---|---|---|---|")
    lines.append(
        f"| 1. Exact duplicate rows | {len(duplicates)} rows | Data error | "
        "Remove the later duplicate rows (rows 117–120). Keep the original rows 10, 45, 78, 109. |"
    )
    lines.append(
        f"| 2. Conflicting `revised_eta_message` entries | {len(conflicts)} trips | Data / communication error (post-pickup) | "
        "Keep the trip row. Do not use the message in ETA math. Report the message conflict separately. |"
    )
    lines.append(
        f"| 3. Extra missing timestamps on completed trips | {len(extra_missing)} trips | Data error (missing scan) | "
        "Do not invent timestamps. `RS-0023`: pickup missing, so timing from pickup is blocked. "
        "`RS-0056`: actual missing, so exclude from error math. `RS-0089`: order missing; ETA formula is not affected. |"
    )
    lines.append(
        f"| 3b. Natural blank actual arrival on non-completed trips | {len(natural_blank)} trips | Normal status (expected blank) | "
        "Keep as non-completed. Do not count these blanks as extra missing-timestamp errors. Exclude from ETA error averages. |"
    )
    lines.append(
        f"| 4. Impossible duration (`actual_arrival < pickup`) | {len(impossible)} trips | Data error | "
        "Mark the actual arrival invalid. Exclude from ETA error math. Do not delete the row. |"
    )
    lines.append(
        f"| 5. Extreme outliers (`actual_duration - first_eta_minutes > 25`) | {len(outliers)} trips | Operational (genuine extreme delay) | "
        "Keep the rows. Report them separately from normal ETA error. Do not delete or cap them. |"
    )
    lines.append(
        f"| 6. Non-completed trips (`unfinished` {len(unfinished)}, `cancelled` {len(cancelled)}) | {len(non_completed)} trips | Normal status | "
        "Keep as non-completed outcomes. Exclude from ETA error averages. Do not treat as data corruption. |"
    )
    lines.append("")
    lines.append("## Detailed Flagged Records Table")
    lines.append("")
    lines.append("| Trip ID | Raw Row | Issue Category | Exact Raw Value(s) | Why It Deserves a Closer Look |")
    lines.append("|---|---|---|---|---|")

    def add_rows(items, category):
        for item in items:
            lines.append(
                f"| `{item['trip_id']}` | {item['row_no']} | {category} | "
                f"{item['detail']} | {item['why']} |"
            )

    add_rows(duplicates, "Exact duplicate row")
    add_rows(conflicts, "Conflicting revised ETA message")
    add_rows(extra_missing, "Extra missing timestamp")
    add_rows(impossible, "Impossible duration")
    add_rows(outliers, "Extreme outlier")
    add_rows(unfinished, "Non-completed: unfinished")
    add_rows(cancelled, "Non-completed: cancelled")
    lines.append("")
    lines.append(
        "Natural blank `actual_arrival_timestamp` rows on non-completed trips are the same "
        f"{len(non_completed)} rows listed in the last two sections (8 unfinished, 8 cancelled). "
        "They are expected blanks and are not counted again as missing-timestamp errors."
    )
    lines.append("")
    lines.append("## Prime Customer-Trust Example: `RS-0007`")
    lines.append("")
    lines.append(
        "`RS-0007` (row 7) is a completed Kakkanad bicycle trip. Pickup is `2026-11-08 19:44:00`, "
        "`first_eta_minutes = 12`, and expected arrival is `2026-11-08 19:56:00`. The raw message is "
        "`SMS 1: ETA 9 min; SMS 2: ETA 28 min.` One message gives two different ETAs. The parcel "
        "actually arrived at `2026-11-08 19:58:00`, only 2 minutes after the first promise. "
        "The first ETA was close, but the conflicting messages confuse the customer. "
        "Use this trip as the main customer-trust example in the video walkthrough."
    )
    lines.append("")
    lines.append("## Additional Consistency Checks")
    lines.append("")
    lines.append(f"- First ETA formula check: {checks['formula_checked']} rows checked, "
                 f"{len(checks['formula_mismatch'])} mismatches.")
    lines.append(f"- Expected arrival = pickup + first ETA (where both are present): "
                 f"{len(checks['expected_mismatch'])} mismatches.")
    lines.append(f"- Order timestamp before pickup (where both are present): "
                 f"{len(checks['order_mismatch'])} violations.")
    lines.append(f"- Timestamps inside the 2026-11-02 to 2026-11-15 window: "
                 f"{len(checks['window_mismatch'])} violations.")
    extra_found = any(checks[k] for k in ("formula_mismatch", "expected_mismatch", "order_mismatch", "window_mismatch"))
    lines.append(
        f"- Extra anomalies found beyond the 6 categories: {'YES - see counts above' if extra_found else 'none'}."
    )
    lines.append("")
    lines.append(
        "Note: `RS-0023` has a blank `expected_arrival_timestamp` because pickup is blank; "
        "this is the derived blank explained in category 3."
    )
    lines.append("")

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")

    print(f"Rows scanned: {len(rows)}")
    print(f"Raw SHA-256: {sha256}")
    print("1. Exact duplicate rows:", len(duplicates), [x["trip_id"] for x in duplicates])
    print("2. Conflicting messages:", len(conflicts), [x["trip_id"] for x in conflicts])
    print("3. Extra missing timestamps:", len(extra_missing), [x["trip_id"] for x in extra_missing])
    print("3b. Natural blank actuals:", len(natural_blank))
    print("4. Impossible durations:", len(impossible), [x["trip_id"] for x in impossible])
    print("5. Extreme outliers:", len(outliers), [x["trip_id"] for x in outliers])
    print("6. Non-completed:", len(non_completed),
          f"(unfinished={len(unfinished)}, cancelled={len(cancelled)})")
    print("Consistency:", {
        "formula_mismatch": checks["formula_mismatch"],
        "expected_mismatch": checks["expected_mismatch"],
        "order_mismatch": checks["order_mismatch"],
        "window_mismatch": checks["window_mismatch"],
    })
    print(f"Wrote report: {REPORT_PATH}")


def main():
    sha256 = hashlib.sha256(RAW_CSV.read_bytes()).hexdigest()
    columns, rows = load_rows()
    build_report(columns, rows, sha256)


if __name__ == "__main__":
    main()
