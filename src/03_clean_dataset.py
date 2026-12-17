#!/usr/bin/env python3
"""Task 04 / Loop 4: clean the RouteSense raw dataset and write an audit trail.

Reads data/raw/deliveries_raw.csv (read only) and writes:
  - data/processed/deliveries_clean.csv
  - data/processed/cleaning_log.csv

Only the 4 exact duplicate rows are removed. All other rows stay in the clean
file with explicit flags. Uses only the Python 3 standard library.
"""

import csv
import hashlib
import re
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_CSV = BASE_DIR / "data" / "raw" / "deliveries_raw.csv"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
CLEAN_CSV = PROCESSED_DIR / "deliveries_clean.csv"
LOG_CSV = PROCESSED_DIR / "cleaning_log.csv"

EXPECTED_RAW_SHA256 = "8040b6651230a61bbe97266ff2b45eef0e10f89218641e0d5cdf82d9284721c7"

RAW_COLUMNS = [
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

EXTRA_COLUMNS = [
    "eligible_for_eta_eval",
    "ineligible_reason",
    "missing_order_timestamp",
    "has_conflicting_message",
    "is_outlier",
    "actual_duration_minutes",
    "eta_error_minutes",
    "abs_error_minutes",
    "within_5min_flag",
]

LOG_COLUMNS = [
    "trip_id",
    "raw_row_number",
    "issue_category",
    "action_taken",
    "eligible_for_eta_eval",
    "reason",
]

TS_FORMAT = "%Y-%m-%d %H:%M:%S"

EXPECTED_DUPLICATE_RAW_ROWS = {117: "RS-0010", 118: "RS-0045", 119: "RS-0078", 120: "RS-0109"}
EXPECTED_INELIGIBLE = {
    "non_completed_unfinished": {
        "RS-0012", "RS-0021", "RS-0035", "RS-0050",
        "RS-0067", "RS-0081", "RS-0098", "RS-0110",
    },
    "non_completed_cancelled": {
        "RS-0004", "RS-0019", "RS-0026", "RS-0038",
        "RS-0047", "RS-0061", "RS-0075", "RS-0093",
    },
    "impossible_duration": {"RS-0031", "RS-0064", "RS-0101"},
    "missing_pickup_timestamp": {"RS-0023"},
    "missing_actual_timestamp": {"RS-0056"},
}
EXPECTED_CONFLICTS = {"RS-0007", "RS-0029", "RS-0052", "RS-0083", "RS-0112"}
EXPECTED_OUTLIERS = {"RS-0014", "RS-0041", "RS-0072", "RS-0104"}
EXPECTED_MISSING_ORDER = {"RS-0089"}


def parse_ts(value):
    return datetime.strptime(value, TS_FORMAT)


def bool_text(value):
    return "True" if value else "False"


def format_minutes(value):
    """Write whole minutes as integers; keep two decimals only if needed."""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.2f}"


def load_raw_rows():
    with RAW_CSV.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != RAW_COLUMNS:
            raise SystemExit(f"Unexpected raw columns: {reader.fieldnames}")
        rows = []
        for row_number, row in enumerate(reader, start=1):
            rows.append({"raw_row_number": row_number, "values": row})
    return rows


def is_conflicting_message(message):
    if not message:
        return False
    eta_values = [int(value) for value in re.findall(r"ETA\s+(\d+)\s*min", message)]
    return len(set(eta_values)) > 1


def find_duplicate_rows(rows):
    """Return later exact duplicate rows and keep the first occurrence."""
    first_seen = {}
    duplicates = []
    unique_rows = []
    for item in rows:
        row = item["values"]
        key = tuple(row[column] for column in RAW_COLUMNS)
        if key in first_seen:
            duplicates.append(
                {
                    "raw_row_number": item["raw_row_number"],
                    "trip_id": row["trip_id"],
                    "original_raw_row_number": first_seen[key],
                }
            )
        else:
            first_seen[key] = item["raw_row_number"]
            unique_rows.append(item)
    return unique_rows, duplicates


def get_ineligible_reason(row):
    status = row["delivery_status"]
    if status == "unfinished":
        return "non_completed_unfinished"
    if status == "cancelled":
        return "non_completed_cancelled"

    pickup = row["pickup_timestamp"]
    actual = row["actual_arrival_timestamp"]
    if pickup and actual and parse_ts(actual) < parse_ts(pickup):
        return "impossible_duration"
    if not pickup:
        return "missing_pickup_timestamp"
    if not actual:
        return "missing_actual_timestamp"
    return ""


def is_extreme_outlier(row):
    pickup = row["pickup_timestamp"]
    actual = row["actual_arrival_timestamp"]
    if not pickup or not actual:
        return False
    duration = (parse_ts(actual) - parse_ts(pickup)).total_seconds() / 60.0
    if duration <= 0:
        return False
    return duration - int(row["first_eta_minutes"]) > 25


def build_clean_rows(unique_rows):
    clean_rows = []
    log_rows = []
    eligibility_by_trip = {}

    for item in unique_rows:
        row = item["values"]
        trip_id = row["trip_id"]
        raw_row_number = item["raw_row_number"]

        reason = get_ineligible_reason(row)
        eligible = reason == ""
        missing_order = row["order_timestamp"] == ""
        conflicting = is_conflicting_message(row["revised_eta_message"])
        outlier = is_extreme_outlier(row)

        clean_row = {column: row[column] for column in RAW_COLUMNS}
        clean_row.update(
            {
                "eligible_for_eta_eval": bool_text(eligible),
                "ineligible_reason": reason,
                "missing_order_timestamp": bool_text(missing_order),
                "has_conflicting_message": bool_text(conflicting),
                "is_outlier": bool_text(outlier),
                "actual_duration_minutes": "",
                "eta_error_minutes": "",
                "abs_error_minutes": "",
                "within_5min_flag": "",
            }
        )

        if eligible:
            duration = (
                parse_ts(row["actual_arrival_timestamp"]) - parse_ts(row["pickup_timestamp"])
            ).total_seconds() / 60.0
            eta_error = duration - int(row["first_eta_minutes"])
            abs_error = abs(eta_error)
            clean_row.update(
                {
                    "actual_duration_minutes": format_minutes(duration),
                    "eta_error_minutes": format_minutes(eta_error),
                    "abs_error_minutes": format_minutes(abs_error),
                    "within_5min_flag": bool_text(abs_error <= 5),
                }
            )

        clean_rows.append(clean_row)
        eligibility_by_trip[trip_id] = eligible

        # One audit-log entry per flagged issue category for this retained row.
        if reason:
            if reason == "non_completed_unfinished":
                log_rows.append(
                    {
                        "trip_id": trip_id,
                        "raw_row_number": raw_row_number,
                        "issue_category": "non_completed_unfinished",
                        "action_taken": "kept_in_clean_ineligible",
                        "eligible_for_eta_eval": "False",
                        "reason": "Normal unfinished status with blank actual arrival; exclude from ETA error math.",
                    }
                )
            elif reason == "non_completed_cancelled":
                log_rows.append(
                    {
                        "trip_id": trip_id,
                        "raw_row_number": raw_row_number,
                        "issue_category": "non_completed_cancelled",
                        "action_taken": "kept_in_clean_ineligible",
                        "eligible_for_eta_eval": "False",
                        "reason": "Normal cancelled status with blank actual arrival; exclude from ETA error math.",
                    }
                )
            elif reason == "impossible_duration":
                log_rows.append(
                    {
                        "trip_id": trip_id,
                        "raw_row_number": raw_row_number,
                        "issue_category": "impossible_duration",
                        "action_taken": "kept_in_clean_ineligible",
                        "eligible_for_eta_eval": "False",
                        "reason": "Actual arrival is earlier than pickup; invalid duration. Exclude from ETA error math.",
                    }
                )
            elif reason == "missing_pickup_timestamp":
                log_rows.append(
                    {
                        "trip_id": trip_id,
                        "raw_row_number": raw_row_number,
                        "issue_category": "missing_pickup_timestamp",
                        "action_taken": "kept_in_clean_ineligible",
                        "eligible_for_eta_eval": "False",
                        "reason": "Pickup timestamp is blank; do not invent a time. Exclude from ETA error math.",
                    }
                )
            elif reason == "missing_actual_timestamp":
                log_rows.append(
                    {
                        "trip_id": trip_id,
                        "raw_row_number": raw_row_number,
                        "issue_category": "missing_actual_timestamp",
                        "action_taken": "kept_in_clean_ineligible",
                        "eligible_for_eta_eval": "False",
                        "reason": "Actual arrival is blank on a completed trip; do not invent a time. Exclude from ETA error math.",
                    }
                )

        if missing_order:
            log_rows.append(
                {
                    "trip_id": trip_id,
                    "raw_row_number": raw_row_number,
                    "issue_category": "missing_order_timestamp",
                    "action_taken": "kept_in_clean_eligible" if eligible else "kept_in_clean_ineligible",
                    "eligible_for_eta_eval": bool_text(eligible),
                    "reason": "Order timestamp is blank, but pickup, first ETA, and actual arrival are present; pickup-to-delivery ETA error can be evaluated.",
                }
            )

        if conflicting:
            log_rows.append(
                {
                    "trip_id": trip_id,
                    "raw_row_number": raw_row_number,
                    "issue_category": "conflicting_revised_eta_message",
                    "action_taken": "kept_in_clean_eligible" if eligible else "kept_in_clean_ineligible",
                    "eligible_for_eta_eval": bool_text(eligible),
                    "reason": "Revised ETA message contains more than one ETA value; it is post-pickup and excluded from ETA math. Trip is kept for customer-trust reporting.",
                }
            )

        if outlier:
            log_rows.append(
                {
                    "trip_id": trip_id,
                    "raw_row_number": raw_row_number,
                    "issue_category": "extreme_outlier",
                    "action_taken": "kept_in_clean_eligible" if eligible else "kept_in_clean_ineligible",
                    "eligible_for_eta_eval": bool_text(eligible),
                    "reason": "Genuine extreme delay with excess over 25 minutes; keep the row and report it separately from normal ETA error.",
                }
            )

    return clean_rows, log_rows


def build_duplicate_log_rows(duplicates):
    log_rows = []
    for duplicate in duplicates:
        log_rows.append(
            {
                "trip_id": duplicate["trip_id"],
                "raw_row_number": duplicate["raw_row_number"],
                "issue_category": "exact_duplicate",
                "action_taken": "removed_from_clean",
                "eligible_for_eta_eval": "not_applicable",
                "reason": (
                    f"Exact copy of raw row {duplicate['original_raw_row_number']}; "
                    "kept the first occurrence and removed this duplicate row."
                ),
            }
        )
    return log_rows


def validate(clean_rows, duplicate_log_rows, log_rows):
    if len(clean_rows) != 116:
        raise SystemExit(f"Expected 116 clean rows, found {len(clean_rows)}")
    trip_ids = [row["trip_id"] for row in clean_rows]
    if len(set(trip_ids)) != 116:
        raise SystemExit("Clean file has duplicate trip_id values")

    eligible_ids = {row["trip_id"] for row in clean_rows if row["eligible_for_eta_eval"] == "True"}
    if len(eligible_ids) != 95:
        raise SystemExit(f"Expected 95 eligible trips, found {len(eligible_ids)}")

    for reason, expected_ids in EXPECTED_INELIGIBLE.items():
        actual_ids = {
            row["trip_id"]
            for row in clean_rows
            if row["eligible_for_eta_eval"] == "False" and row["ineligible_reason"] == reason
        }
        if actual_ids != expected_ids:
            raise SystemExit(f"Ineligible reason mismatch for {reason}: {sorted(actual_ids)}")

    if {row["trip_id"] for row in clean_rows if row["has_conflicting_message"] == "True"} != EXPECTED_CONFLICTS:
        raise SystemExit("Conflicting message flags do not match expected trips")
    if {row["trip_id"] for row in clean_rows if row["is_outlier"] == "True"} != EXPECTED_OUTLIERS:
        raise SystemExit("Outlier flags do not match expected trips")
    if {row["trip_id"] for row in clean_rows if row["missing_order_timestamp"] == "True"} != EXPECTED_MISSING_ORDER:
        raise SystemExit("Missing order timestamp flags do not match expected trips")

    if len(duplicate_log_rows) != 4:
        raise SystemExit(f"Expected 4 duplicate log rows, found {len(duplicate_log_rows)}")
    if len(log_rows) != 35:
        raise SystemExit(f"Expected 35 cleaning log rows, found {len(log_rows)}")
    duplicate_raw_rows = {int(row["raw_row_number"]): row["trip_id"] for row in duplicate_log_rows}
    if duplicate_raw_rows != EXPECTED_DUPLICATE_RAW_ROWS:
        raise SystemExit(f"Duplicate raw row mismatch: {duplicate_raw_rows}")


def main():
    raw_sha256 = hashlib.sha256(RAW_CSV.read_bytes()).hexdigest()
    if raw_sha256 != EXPECTED_RAW_SHA256:
        raise SystemExit(
            "Raw SHA-256 mismatch. Refusing to continue.\n"
            f"Expected: {EXPECTED_RAW_SHA256}\nFound:    {raw_sha256}"
        )

    raw_rows = load_raw_rows()
    unique_rows, duplicates = find_duplicate_rows(raw_rows)
    clean_rows, retained_log_rows = build_clean_rows(unique_rows)
    duplicate_log_rows = build_duplicate_log_rows(duplicates)
    log_rows = duplicate_log_rows + retained_log_rows

    validate(clean_rows, duplicate_log_rows, log_rows)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    with CLEAN_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=RAW_COLUMNS + EXTRA_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(clean_rows)

    with LOG_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=LOG_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(log_rows)

    eligible_count = sum(1 for row in clean_rows if row["eligible_for_eta_eval"] == "True")
    not_eligible_count = len(clean_rows) - eligible_count
    print(f"Raw SHA-256: {raw_sha256} (unchanged)")
    print(f"Raw rows: {len(raw_rows)}")
    print(f"Exact duplicate rows removed: {len(duplicates)} (raw rows {sorted(EXPECTED_DUPLICATE_RAW_ROWS)})")
    print(f"Clean rows: {len(clean_rows)}")
    print(f"Eligible for ETA evaluation: {eligible_count}")
    print(f"Not eligible: {not_eligible_count}")
    for reason in EXPECTED_INELIGIBLE:
        count = sum(
            1 for row in clean_rows
            if row["eligible_for_eta_eval"] == "False" and row["ineligible_reason"] == reason
        )
        print(f"  - {reason}: {count}")
    print(f"Cleaning log rows: {len(log_rows)}")
    print(f"Wrote: {CLEAN_CSV}")
    print(f"Wrote: {LOG_CSV}")


if __name__ == "__main__":
    main()
