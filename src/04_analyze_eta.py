#!/usr/bin/env python3
"""Task 05 / Loop 5: measure accuracy of Asha's first pickup ETA.

Reads data/processed/deliveries_clean.csv and uses only rows with
eligible_for_eta_eval == True (n = 95). Writes:
  - outputs/metrics_summary.json
  - outputs/figures/01_error_distribution.png
  - outputs/figures/02_actual_vs_first_eta.png
  - outputs/figures/03_mae_by_area_and_method.png
  - outputs/figures/04_bias_by_time_and_weather.png
  - docs/TASK_05_ACCURACY_REPORT.md

The report is generated from the same metrics dictionary that is written to
metrics_summary.json, so the two files cannot drift apart.
"""

import csv
import hashlib
import json
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_CSV = BASE_DIR / "data" / "raw" / "deliveries_raw.csv"
CLEAN_CSV = BASE_DIR / "data" / "processed" / "deliveries_clean.csv"
OUTPUTS_DIR = BASE_DIR / "outputs"
FIGURES_DIR = OUTPUTS_DIR / "figures"
METRICS_JSON = OUTPUTS_DIR / "metrics_summary.json"
REPORT_MD = BASE_DIR / "docs" / "TASK_05_ACCURACY_REPORT.md"
STRESS_REPORT_MD = BASE_DIR / "docs" / "TASK_06_STRESS_TEST.md"
BUFFER_FIGURE = FIGURES_DIR / "05_buffer_comparison.png"

EXPECTED_RAW_SHA256 = "8040b6651230a61bbe97266ff2b45eef0e10f89218641e0d5cdf82d9284721c7"
EXPECTED_ELIGIBLE = 95
EXPECTED_OUTLIERS = 4

SEGMENT_ORDER = {
    "area": ["Edappally", "Kakkanad"],
    "delivery_method": ["scooter", "bicycle"],
    "time_bucket": ["off_peak", "peak"],
    "weather_condition": ["clear", "rain"],
}

SEGMENT_TITLES = {
    "area": "By Area",
    "delivery_method": "By Delivery Method",
    "time_bucket": "By Pickup Time Bucket",
    "weather_condition": "By Weather Condition",
}

SEGMENT_LABELS = {
    "area": "Area",
    "delivery_method": "Delivery method",
    "time_bucket": "Time bucket",
    "weather_condition": "Weather condition",
}

COLORS = {
    "navy": "#1b263b",
    "blue": "#2a6f97",
    "teal": "#1f6f8b",
    "gold": "#e9a23b",
    "green": "#4c956c",
    "red": "#bc4749",
    "amber": "#d97706",
    "grey": "#5c677d",
}


def round2(value):
    return round(float(value), 2)


def load_eligible_rows():
    with CLEAN_CSV.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    eligible = [row for row in rows if row["eligible_for_eta_eval"] == "True"]
    if len(eligible) != EXPECTED_ELIGIBLE:
        raise SystemExit(
            f"Expected {EXPECTED_ELIGIBLE} eligible trips, found {len(eligible)}"
        )

    for row in eligible:
        for column in (
            "first_eta_minutes",
            "actual_duration_minutes",
            "eta_error_minutes",
            "abs_error_minutes",
        ):
            if row[column] == "":
                raise SystemExit(
                    f"Eligible row {row['trip_id']} has blank {column}"
                )
    return eligible


def error_values(rows):
    return [float(row["eta_error_minutes"]) for row in rows]


def distribution_stats(errors):
    n = len(errors)
    if n == 0:
        raise SystemExit("Cannot compute statistics for an empty group")
    abs_errors = [abs(value) for value in errors]
    count_within = sum(1 for value in errors if abs(value) <= 5)
    count_late = sum(1 for value in errors if value > 5)
    count_early = sum(1 for value in errors if value < -5)
    if count_within + count_late + count_early != n:
        raise SystemExit("Within/late/early counts do not sum to n")
    return {
        "n": n,
        "mean_error_bias": round2(sum(errors) / n),
        "median_error": round2(statistics.median(errors)),
        "mae": round2(sum(abs_errors) / n),
        "median_absolute_error": round2(statistics.median(abs_errors)),
        "count_within_5min": count_within,
        "pct_within_5min": round2(100.0 * count_within / n),
        "count_late_gt_5min": count_late,
        "pct_late_gt_5min": round2(100.0 * count_late / n),
        "count_early_lt_minus_5min": count_early,
        "pct_early_lt_minus_5min": round2(100.0 * count_early / n),
    }


def segment_stats(errors):
    n = len(errors)
    abs_errors = [abs(value) for value in errors]
    count_within = sum(1 for value in errors if abs(value) <= 5)
    return {
        "n": n,
        "mean_error_bias": round2(sum(errors) / n),
        "median_error": round2(statistics.median(errors)),
        "mae": round2(sum(abs_errors) / n),
        "pct_within_5min": round2(100.0 * count_within / n),
        "small_sample_warning": n < 10,
    }


def build_metrics(eligible):
    overall = distribution_stats(error_values(eligible))
    outlier_count = sum(1 for row in eligible if row["is_outlier"] == "True")
    if outlier_count != EXPECTED_OUTLIERS:
        raise SystemExit(
            f"Expected {EXPECTED_OUTLIERS} extreme outliers, found {outlier_count}"
        )

    breakdowns = {}
    for column, expected_values in SEGMENT_ORDER.items():
        observed_values = {row[column] for row in eligible}
        if observed_values != set(expected_values):
            raise SystemExit(
                f"Unexpected {column} values: {sorted(observed_values)}"
            )
        breakdowns[column] = {}
        for value in expected_values:
            group = [row for row in eligible if row[column] == value]
            breakdowns[column][value] = segment_stats(error_values(group))

    metrics = {
        "n_eligible": overall["n"],
        "mean_error_bias": overall["mean_error_bias"],
        "median_error": overall["median_error"],
        "mae": overall["mae"],
        "median_absolute_error": overall["median_absolute_error"],
        "count_within_5min": overall["count_within_5min"],
        "pct_within_5min": overall["pct_within_5min"],
        "count_late_gt_5min": overall["count_late_gt_5min"],
        "pct_late_gt_5min": overall["pct_late_gt_5min"],
        "count_early_lt_minus_5min": overall["count_early_lt_minus_5min"],
        "pct_early_lt_minus_5min": overall["pct_early_lt_minus_5min"],
        "outlier_count": outlier_count,
        "segment_breakdowns": breakdowns,
    }

    if metrics["count_within_5min"] + metrics["count_late_gt_5min"] + metrics["count_early_lt_minus_5min"] != EXPECTED_ELIGIBLE:
        raise SystemExit("Counts do not add up to 95")
    pct_sum = (
        metrics["pct_within_5min"]
        + metrics["pct_late_gt_5min"]
        + metrics["pct_early_lt_minus_5min"]
    )
    if abs(pct_sum - 100.0) > 0.02:
        raise SystemExit(f"Percentages do not add to 100: {pct_sum}")

    return metrics


def style_axes(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color="#d9dde3", linewidth=0.8, alpha=0.9)
    ax.set_axisbelow(True)


def save_figure(fig, path):
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def make_error_distribution(eligible):
    errors = error_values(eligible)
    fig, ax = plt.subplots(figsize=(9.2, 5.4))
    bins = list(range(-10, 61, 5))
    ax.hist(
        errors,
        bins=bins,
        color=COLORS["blue"],
        edgecolor="white",
        linewidth=1.0,
    )
    ax.axvline(0, color=COLORS["navy"], linewidth=2.0, label="Exact ETA (0 min)")
    ax.axvline(
        -5,
        color=COLORS["amber"],
        linewidth=1.8,
        linestyle="--",
        label="±5 minute tolerance",
    )
    ax.axvline(5, color=COLORS["amber"], linewidth=1.8, linestyle="--")
    ax.set_title(
        f"Distribution of ETA Error — Eligible Trips (n = {len(eligible)})",
        fontsize=14,
        fontweight="bold",
    )
    ax.set_xlabel("ETA error: actual duration minus first ETA (minutes)", fontsize=11)
    ax.set_ylabel("Number of trips", fontsize=11)
    ax.xaxis.set_major_locator(MultipleLocator(5))
    ax.set_xlim(-10, 60)
    style_axes(ax)
    ax.legend(frameon=False, loc="upper right")
    save_figure(fig, FIGURES_DIR / "01_error_distribution.png")


def make_actual_vs_first_eta(eligible):
    first = [float(row["first_eta_minutes"]) for row in eligible]
    actual = [float(row["actual_duration_minutes"]) for row in eligible]
    normal = [row for row in eligible if row["is_outlier"] != "True"]
    outliers = [row for row in eligible if row["is_outlier"] == "True"]

    fig, ax = plt.subplots(figsize=(8.6, 6.2))
    max_plot = max(max(first), max(actual)) + 5
    ax.plot(
        [0, max_plot],
        [0, max_plot],
        linestyle="--",
        color=COLORS["navy"],
        linewidth=1.5,
        label="Perfect prediction (y = x)",
    )
    ax.scatter(
        [float(row["first_eta_minutes"]) for row in normal],
        [float(row["actual_duration_minutes"]) for row in normal],
        s=46,
        color=COLORS["blue"],
        alpha=0.78,
        edgecolors="white",
        linewidths=0.7,
        label="Eligible trip (not outlier)",
    )
    ax.scatter(
        [float(row["first_eta_minutes"]) for row in outliers],
        [float(row["actual_duration_minutes"]) for row in outliers],
        s=100,
        marker="X",
        color=COLORS["red"],
        edgecolors="white",
        linewidths=0.7,
        label="Extreme outlier",
        zorder=4,
    )
    for row in outliers:
        ax.annotate(
            row["trip_id"],
            (float(row["first_eta_minutes"]), float(row["actual_duration_minutes"])),
            xytext=(5, 4),
            textcoords="offset points",
            fontsize=8.5,
            color="#8e1b10",
        )
    ax.set_title(
        f"Actual Duration vs. First ETA — Eligible Trips (n = {len(eligible)})",
        fontsize=14,
        fontweight="bold",
    )
    ax.set_xlabel("First ETA at pickup (minutes)", fontsize=11)
    ax.set_ylabel("Actual delivery duration (minutes)", fontsize=11)
    ax.set_xlim(0, max(first) + 9)
    ax.set_ylim(0, max(actual) + 7)
    ax.grid(color="#d9dde3", linewidth=0.8, alpha=0.9)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, loc="upper left")
    save_figure(fig, FIGURES_DIR / "02_actual_vs_first_eta.png")


def grouped_mae_by_area_and_method(eligible):
    fig, ax = plt.subplots(figsize=(9.2, 5.6))
    areas = SEGMENT_ORDER["area"]
    methods = SEGMENT_ORDER["delivery_method"]
    positions = list(range(len(areas)))
    width = 0.34
    method_colors = {"scooter": COLORS["teal"], "bicycle": COLORS["gold"]}
    all_values = []

    for index, method in enumerate(methods):
        offset = -width / 2 if index == 0 else width / 2
        values = []
        for area in areas:
            group = [
                row
                for row in eligible
                if row["area"] == area and row["delivery_method"] == method
            ]
            errors = error_values(group)
            values.append(round2(sum(abs(value) for value in errors) / len(errors)))
        all_values.extend(values)
        bars = ax.bar(
            [position + offset for position in positions],
            values,
            width=width,
            color=method_colors[method],
            edgecolor="white",
            linewidth=0.8,
            label=method,
        )
        for bar, value in zip(bars, values):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.08,
                f"{value:.2f}",
                ha="center",
                va="bottom",
                fontsize=9,
                color=COLORS["navy"],
            )

    ax.set_title(
        f"MAE by Area and Delivery Method — Eligible Trips (n = {len(eligible)})",
        fontsize=14,
        fontweight="bold",
    )
    ax.set_xlabel("Area", fontsize=11)
    ax.set_ylabel("Mean absolute error (minutes)", fontsize=11)
    ax.set_xticks(positions)
    ax.set_xticklabels(areas)
    ax.set_ylim(0, max(all_values) + 1.3)
    style_axes(ax)
    ax.legend(title="Delivery method", frameon=False)
    save_figure(fig, FIGURES_DIR / "03_mae_by_area_and_method.png")


def grouped_bias_by_time_and_weather(eligible):
    fig, ax = plt.subplots(figsize=(9.2, 5.6))
    buckets = SEGMENT_ORDER["time_bucket"]
    weathers = SEGMENT_ORDER["weather_condition"]
    positions = list(range(len(buckets)))
    width = 0.34
    weather_colors = {"clear": COLORS["green"], "rain": COLORS["red"]}
    all_values = []

    for index, weather in enumerate(weathers):
        offset = -width / 2 if index == 0 else width / 2
        values = []
        for bucket in buckets:
            group = [
                row
                for row in eligible
                if row["time_bucket"] == bucket
                and row["weather_condition"] == weather
            ]
            errors = error_values(group)
            values.append(round2(sum(errors) / len(errors)))
        all_values.extend(values)
        bars = ax.bar(
            [position + offset for position in positions],
            values,
            width=width,
            color=weather_colors[weather],
            edgecolor="white",
            linewidth=0.8,
            label=weather,
        )
        for bar, value in zip(bars, values):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.2,
                f"{value:.2f}",
                ha="center",
                va="bottom",
                fontsize=9,
                color=COLORS["navy"],
            )

    ax.set_title(
        f"Mean ETA Error (Bias) by Time Bucket and Weather — Eligible Trips (n = {len(eligible)})",
        fontsize=13.5,
        fontweight="bold",
    )
    ax.set_xlabel("Pickup time bucket", fontsize=11)
    ax.set_ylabel("Mean error: actual minus first ETA (minutes)", fontsize=11)
    ax.set_xticks(positions)
    ax.set_xticklabels(["off_peak" if bucket == "off_peak" else "peak" for bucket in buckets])
    ax.set_ylim(0, max(all_values) + 3.0)
    style_axes(ax)
    ax.text(
        0.01,
        0.97,
        "Positive value = late (actual duration > first ETA)",
        transform=ax.transAxes,
        va="top",
        fontsize=9,
        color=COLORS["grey"],
    )
    ax.legend(title="Weather condition", frameon=False, loc="upper left", bbox_to_anchor=(0.0, 0.9))
    save_figure(fig, FIGURES_DIR / "04_bias_by_time_and_weather.png")


def stress_record(rows, buffer_for_row):
    errors = []
    for row in rows:
        adjusted_eta = float(row["first_eta_minutes"]) + float(buffer_for_row(row))
        actual_duration = float(row["actual_duration_minutes"])
        errors.append(actual_duration - adjusted_eta)
    return distribution_stats(errors)


def build_stress_test(eligible, metrics):
    with_outliers = stress_record(eligible, lambda row: 0.0)
    for key in (
        "mean_error_bias",
        "median_error",
        "mae",
        "median_absolute_error",
        "count_within_5min",
        "pct_within_5min",
        "count_late_gt_5min",
        "pct_late_gt_5min",
        "count_early_lt_minus_5min",
        "pct_early_lt_minus_5min",
    ):
        if with_outliers[key] != metrics[key]:
            raise SystemExit(f"Stress baseline does not match Loop 5 metric: {key}")

    without_rows = [row for row in eligible if row["is_outlier"] != "True"]
    if len(without_rows) != 91:
        raise SystemExit(
            f"Expected 91 eligible trips without outliers, found {len(without_rows)}"
        )
    without_outliers = stress_record(without_rows, lambda row: 0.0)

    optimism_survives = (
        without_outliers["mean_error_bias"] > 0
        and without_outliers["median_error"] > 0
        and without_outliers["count_late_gt_5min"]
        > without_outliers["count_early_lt_minus_5min"]
    )

    outlier_order = ["RS-0014", "RS-0041", "RS-0072", "RS-0104"]
    outlier_rows = [row for row in eligible if row["is_outlier"] == "True"]
    outlier_rows.sort(key=lambda row: outlier_order.index(row["trip_id"]))
    if [row["trip_id"] for row in outlier_rows] != outlier_order:
        raise SystemExit("Outlier trips do not match the expected four trip IDs")

    outlier_trips = []
    for row in outlier_rows:
        outlier_trips.append(
            {
                "trip_id": row["trip_id"],
                "area": row["area"],
                "delivery_method": row["delivery_method"],
                "time_bucket": row["time_bucket"],
                "weather_condition": row["weather_condition"],
                "first_eta_minutes": int(row["first_eta_minutes"]),
                "actual_duration_minutes": int(round(float(row["actual_duration_minutes"]))),
                "eta_error_minutes": int(round(float(row["eta_error_minutes"]))),
            }
        )

    gap_with_outliers = round2(
        with_outliers["mean_error_bias"] - with_outliers["median_error"]
    )
    gap_without_outliers = round2(
        without_outliers["mean_error_bias"] - without_outliers["median_error"]
    )
    gap_increase = round2(gap_with_outliers - gap_without_outliers)

    def compare_segment(column, value):
        values = metrics["segment_breakdowns"][column][value]
        return {
            key: values[key]
            for key in ("n", "mean_error_bias", "mae", "pct_within_5min")
        }

    comparisons = {
        "weather_condition": {
            "rain": compare_segment("weather_condition", "rain"),
            "clear": compare_segment("weather_condition", "clear"),
        },
        "time_bucket": {
            "peak": compare_segment("time_bucket", "peak"),
            "off_peak": compare_segment("time_bucket", "off_peak"),
        },
        "delivery_method": {
            "bicycle": compare_segment("delivery_method", "bicycle"),
            "scooter": compare_segment("delivery_method", "scooter"),
        },
        "area": {
            "Edappally": compare_segment("area", "Edappally"),
            "Kakkanad": compare_segment("area", "Kakkanad"),
        },
    }

    rain_rows = [row for row in eligible if row["weather_condition"] == "rain"]
    rain_errors = error_values(rain_rows)
    rain_segment = metrics["segment_breakdowns"]["weather_condition"]["rain"]
    min_rain_error = min(rain_errors)
    min_rain_error_trips = sorted(
        row["trip_id"]
        for row in rain_rows
        if float(row["eta_error_minutes"]) == min_rain_error
    )
    rain_check = {
        "n": len(rain_rows),
        "mean_error_bias": rain_segment["mean_error_bias"],
        "mae": rain_segment["mae"],
        "bias_equals_mae": rain_segment["mean_error_bias"] == rain_segment["mae"],
        "count_early_lt_0": sum(1 for value in rain_errors if value < 0),
        "min_eta_error_minutes": round2(min_rain_error),
        "min_error_trip_ids": min_rain_error_trips,
    }

    outlier_concentration = {
        "outlier_total": len(outlier_rows),
        "area": {
            value: sum(1 for row in outlier_rows if row["area"] == value)
            for value in SEGMENT_ORDER["area"]
        },
        "delivery_method": {
            value: sum(1 for row in outlier_rows if row["delivery_method"] == value)
            for value in SEGMENT_ORDER["delivery_method"]
        },
        "time_bucket": {
            value: sum(1 for row in outlier_rows if row["time_bucket"] == value)
            for value in SEGMENT_ORDER["time_bucket"]
        },
        "weather_condition": {
            value: sum(1 for row in outlier_rows if row["weather_condition"] == value)
            for value in SEGMENT_ORDER["weather_condition"]
        },
    }

    baseline = stress_record(eligible, lambda row: 0.0)
    universal_plus_3 = stress_record(eligible, lambda row: 3.0)
    universal_plus_5 = stress_record(eligible, lambda row: 5.0)

    def targeted_buffer(row):
        if (
            row["time_bucket"] == "peak"
            or row["weather_condition"] == "rain"
            or row["delivery_method"] == "bicycle"
        ):
            return 3.0
        return 0.0

    targeted_plus_3 = stress_record(eligible, targeted_buffer)
    buffer_options = {
        "universal_plus_3": universal_plus_3,
        "universal_plus_5": universal_plus_5,
        "targeted_plus_3": targeted_plus_3,
    }
    best_option = max(
        buffer_options,
        key=lambda key: (
            buffer_options[key]["pct_within_5min"],
            -buffer_options[key]["mae"],
        ),
    )
    option_labels = {
        "baseline": "Baseline (no buffer)",
        "universal_plus_3": "Universal +3 min",
        "universal_plus_5": "Universal +5 min",
        "targeted_plus_3": "Targeted +3 min",
    }

    return {
        "test_1_outliers": {
            "with_outliers": with_outliers,
            "without_outliers": without_outliers,
            "eta_systematically_optimistic_survives": optimism_survives,
            "verdict": "Yes" if optimism_survives else "No",
        },
        "test_2_mean_vs_median_outlier_effect": {
            "outlier_count": len(outlier_rows),
            "outlier_trips": outlier_trips,
            "mean_minus_median_gap_with_outliers": gap_with_outliers,
            "mean_minus_median_gap_without_outliers": gap_without_outliers,
            "gap_increase_from_outliers": gap_increase,
        },
        "test_3_subgroups": {
            "comparisons": comparisons,
            "rain_check": rain_check,
            "outlier_concentration": outlier_concentration,
        },
        "test_4_buffer": {
            "baseline": baseline,
            "universal_plus_3": universal_plus_3,
            "universal_plus_5": universal_plus_5,
            "targeted_plus_3": targeted_plus_3,
            "best_option": best_option,
            "best_option_label": option_labels[best_option],
            "best_option_basis": "Highest pct_within_5min, then lowest mae",
            "simulation_caveat": (
                "This buffer test is evaluated on simulated L0 data—it is not proven "
                "on real customer deliveries."
            ),
        },
    }


def make_buffer_comparison(stress_test, n_eligible):
    test_4 = stress_test["test_4_buffer"]
    options = [
        ("Baseline", "baseline"),
        ("+3 Universal", "universal_plus_3"),
        ("+5 Universal", "universal_plus_5"),
        ("+3 Targeted", "targeted_plus_3"),
    ]
    outcomes = [
        ("Within ±5 min", "pct_within_5min", COLORS["green"]),
        ("Late > +5 min", "pct_late_gt_5min", COLORS["red"]),
        ("Early < −5 min", "pct_early_lt_minus_5min", COLORS["amber"]),
    ]
    positions = list(range(len(options)))
    width = 0.24

    fig, ax = plt.subplots(figsize=(10.0, 5.8))
    for index, (outcome_label, field, color) in enumerate(outcomes):
        offset = (index - (len(outcomes) - 1) / 2) * width
        values = [test_4[key][field] for _, key in options]
        bars = ax.bar(
            [position + offset for position in positions],
            values,
            width=width,
            color=color,
            edgecolor="white",
            linewidth=0.8,
            label=outcome_label,
        )
        for bar, value in zip(bars, values):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.8,
                f"{value}%",
                ha="center",
                va="bottom",
                fontsize=8.5,
                color=COLORS["navy"],
            )

    ax.set_title(
        f"Buffer Comparison — ETA Outcome Shares (n = {n_eligible})",
        fontsize=14,
        fontweight="bold",
    )
    ax.set_xlabel("Buffer option", fontsize=11)
    ax.set_ylabel("Share of eligible trips (%)", fontsize=11)
    ax.set_xticks(positions)
    ax.set_xticklabels([label for label, _ in options])
    ax.set_ylim(0, 108)
    style_axes(ax)
    ax.legend(title="Outcome", frameon=False, loc="upper right")
    save_figure(fig, BUFFER_FIGURE)


def build_stress_report(metrics):
    stress = metrics["stress_test"]
    test_1 = stress["test_1_outliers"]
    with_outliers = test_1["with_outliers"]
    without_outliers = test_1["without_outliers"]
    test_2 = stress["test_2_mean_vs_median_outlier_effect"]
    test_3 = stress["test_3_subgroups"]
    test_4 = stress["test_4_buffer"]
    verdict = test_1["verdict"]

    test_1_fields = [
        "n",
        "mean_error_bias",
        "median_error",
        "mae",
        "median_absolute_error",
        "count_within_5min",
        "pct_within_5min",
        "count_late_gt_5min",
        "pct_late_gt_5min",
        "count_early_lt_minus_5min",
        "pct_early_lt_minus_5min",
    ]
    test_1_table = "\n".join(
        [
            f"| Metric | With outliers (`n = {with_outliers['n']}`) | Without outliers (`n = {without_outliers['n']}`) |",
            "|---|---:|---:|",
        ]
        + [
            f"| `{field}` | {with_outliers[field]} | {without_outliers[field]} |"
            for field in test_1_fields
        ]
    )

    outlier_fields = [
        "trip_id",
        "area",
        "delivery_method",
        "time_bucket",
        "weather_condition",
        "first_eta_minutes",
        "actual_duration_minutes",
        "eta_error_minutes",
    ]
    test_2_table = "\n".join(
        [
            "| trip_id | area | delivery_method | time_bucket | weather_condition | first_eta_minutes | actual_duration_minutes | eta_error_minutes |",
            "|---|---|---|---|---|---:|---:|---:|",
        ]
        + [
            "| "
            + " | ".join(str(trip[field]) for field in outlier_fields)
            + " |"
            for trip in test_2["outlier_trips"]
        ]
    )

    pair_order = [
        ("weather_condition", "rain", "clear"),
        ("time_bucket", "peak", "off_peak"),
        ("delivery_method", "bicycle", "scooter"),
        ("area", "Edappally", "Kakkanad"),
    ]
    comparison_rows = []
    for column, first, second in pair_order:
        for segment in (first, second):
            values = test_3["comparisons"][column][segment]
            comparison_rows.append(
                f"| `{column}` | {segment} | {values['n']} | {values['mean_error_bias']} | {values['mae']} | {values['pct_within_5min']} |"
            )
    test_3_table = "\n".join(
        [
            "| Segment group | Segment | n | mean_error_bias | mae | pct_within_5min |",
            "|---|---|---:|---:|---:|---:|",
        ]
        + comparison_rows
    )

    rain_check = test_3["rain_check"]
    rain_trip_ids = ", ".join(rain_check["min_error_trip_ids"])
    concentration = test_3["outlier_concentration"]
    concentration_rows = []
    for column in ("area", "delivery_method", "time_bucket", "weather_condition"):
        for segment in SEGMENT_ORDER[column]:
            concentration_rows.append(
                f"| `{column}` | {segment} | {concentration[column][segment]} |"
            )
    concentration_table = "\n".join(
        [
            "| Segment group | Segment | Extreme outliers |",
            "|---|---|---:|",
        ]
        + concentration_rows
    )

    buffer_options = [
        ("Baseline", "baseline"),
        ("+3 Universal", "universal_plus_3"),
        ("+5 Universal", "universal_plus_5"),
        ("+3 Targeted", "targeted_plus_3"),
    ]
    buffer_fields = [
        "n",
        "mean_error_bias",
        "median_error",
        "mae",
        "count_within_5min",
        "pct_within_5min",
        "count_late_gt_5min",
        "pct_late_gt_5min",
        "count_early_lt_minus_5min",
        "pct_early_lt_minus_5min",
    ]
    test_4_table = "\n".join(
        [
            "| Option | n | mean_error_bias | median_error | mae | count_within_5min | pct_within_5min | count_late_gt_5min | pct_late_gt_5min | count_early_lt_minus_5min | pct_early_lt_minus_5min |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        + [
            f"| {label} | "
            + " | ".join(str(test_4[key][field]) for field in buffer_fields)
            + " |"
            for label, key in buffer_options
        ]
    )

    baseline = test_4["baseline"]
    best_key = test_4["best_option"]
    best = test_4[best_key]
    best_label = test_4["best_option_label"]
    plus_5 = test_4["universal_plus_5"]
    targeted = test_4["targeted_plus_3"]

    report = f"""# Task 06 — Stress Test: Does the ETA Conclusion Hold?

**Input:** `data/processed/deliveries_clean.csv`, filtered to `eligible_for_eta_eval == True`
**Authoritative metrics:** `outputs/metrics_summary.json` → `stress_test`
**Analysis script:** `src/04_analyze_eta.py`
**Buffer chart:** `outputs/figures/05_buffer_comparison.png`

**Synthetic data notice:** All rows use `data_origin = "synthetic_simulated"`. These stress tests check the Loop 5 conclusion under the documented simulation assumptions, not real customer logs.

## Verdict Up Front

**Does "ETA is systematically optimistic" survive without the outliers? {verdict}.**

- With outliers (`n = {with_outliers['n']}`): `mean_error_bias = {with_outliers['mean_error_bias']}`, `median_error = {with_outliers['median_error']}`, `mae = {with_outliers['mae']}`, `count_late_gt_5min = {with_outliers['count_late_gt_5min']}` (`{with_outliers['pct_late_gt_5min']}%`), and `count_early_lt_minus_5min = {with_outliers['count_early_lt_minus_5min']}` (`{with_outliers['pct_early_lt_minus_5min']}%`).
- Without outliers (`n = {without_outliers['n']}`): `mean_error_bias = {without_outliers['mean_error_bias']}`, `median_error = {without_outliers['median_error']}`, `mae = {without_outliers['mae']}`, `count_late_gt_5min = {without_outliers['count_late_gt_5min']}` (`{without_outliers['pct_late_gt_5min']}%`), and `count_early_lt_minus_5min = {without_outliers['count_early_lt_minus_5min']}` (`{without_outliers['pct_early_lt_minus_5min']}%`).

The outliers make the bias larger, but they do not create its direction. Even without the outliers, the mean error and median error stay positive. More trips arrive later than promised than earlier than promised. The first ETA still tends to be optimistic.

## Test 1 — With Outliers vs. Without Outliers

{test_1_table}

## Test 2 — Mean vs. Median and Outlier Effect

Exact flagged outlier trips from `data/processed/deliveries_clean.csv`:

{test_2_table}

**Mean vs. median effect:** the `{test_2['outlier_count']}` flagged outlier trips are included here. With them, the mean-minus-median gap is `{test_2['mean_minus_median_gap_with_outliers']}` minutes (`{with_outliers['mean_error_bias']} - {with_outliers['median_error']}`). Without the outliers, the gap falls to `{test_2['mean_minus_median_gap_without_outliers']}` minutes (`{without_outliers['mean_error_bias']} - {without_outliers['median_error']}`). The outliers increase the mean-minus-median gap by `{test_2['gap_increase_from_outliers']}` minutes. This is why the with-outlier mean sits above the median, while the without-outlier mean is closer to the median.

## Test 3 — Worst vs. Best Subgroup + Rain `bias == MAE` Check

{test_3_table}

### Rain `bias == MAE` check

- `mean_error_bias` for rain: `{rain_check['mean_error_bias']}` minutes.
- `mae` for rain: `{rain_check['mae']}` minutes.
- `bias_equals_mae`: `{str(rain_check['bias_equals_mae'])}`.
- Rain trips with `eta_error_minutes < 0`: `{rain_check['count_early_lt_0']}` out of `{rain_check['n']}`.
- Minimum `eta_error_minutes` among rain trips: `{rain_check['min_eta_error_minutes']}` minutes ({rain_trip_ids}).

**Why bias equals MAE for rain:** MAE is the mean of absolute errors. No rain trip has a negative error. Therefore every absolute error equals the error itself, and the mean error equals the MAE exactly.

### Outlier concentration across subgroups

{concentration_table}

Total extreme outliers: `{concentration['outlier_total']}`. The `rain` subgroup contains `{concentration['weather_condition']['rain']}` of `{concentration['outlier_total']}` outliers, and the `peak` subgroup contains `{concentration['time_bucket']['peak']}` of `{concentration['outlier_total']}`. The outliers cluster in `rain` and `peak`, while they split across areas and delivery methods.

## Test 4 — What-If Buffer Test

Applied to all `n = {with_outliers['n']}` eligible trips. The targeted option adds `+3` minutes only when `time_bucket == "peak"` OR `weather_condition == "rain"` OR `delivery_method == "bicycle"`; it does not stack.

{test_4_table}

**Best option on this simulated dataset: {best_label}.** It has the highest share within ±5 minutes (`{best['pct_within_5min']}%`) and the lowest MAE (`{best['mae']}` minutes) among the buffer options.

**Trade-off:** against Baseline, late trips fall from `{baseline['count_late_gt_5min']}` (`{baseline['pct_late_gt_5min']}%`) to `{best['count_late_gt_5min']}` (`{best['pct_late_gt_5min']}%`). But trips more than 5 minutes early rise from `{baseline['count_early_lt_minus_5min']}` (`{baseline['pct_early_lt_minus_5min']}%`) to `{best['count_early_lt_minus_5min']}` (`{best['pct_early_lt_minus_5min']}%`). The promise becomes better centered, but some customers get an ETA longer than needed.

Universal `+5 min` lowers late trips further to `{plus_5['count_late_gt_5min']}` (`{plus_5['pct_late_gt_5min']}%`), but raises early trips to `{plus_5['count_early_lt_minus_5min']}` (`{plus_5['pct_early_lt_minus_5min']}%`), with a higher MAE (`{plus_5['mae']}` minutes) and a lower within share (`{plus_5['pct_within_5min']}%`). Targeted `+3 min` gives `{targeted['pct_within_5min']}%` within ±5 minutes, `{targeted['pct_late_gt_5min']}%` late, and `{targeted['pct_early_lt_minus_5min']}%` early.

*{test_4['simulation_caveat']}*

![Figure 5 — Buffer comparison](../outputs/figures/05_buffer_comparison.png)

**Figure 5 — Buffer comparison.** What to look for: compare the green, red, and amber bars across the four options. The best option has the tallest green bar and a low red bar, but its amber bar is not zero.

## Limitations

These findings use `n = {metrics['n_eligible']}` simulated Kochi trips with `data_origin = "synthetic_simulated"`. The actual durations follow the documented unmodeled-delay assumption in `docs/DATA_DICTIONARY.md`. The stress tests show how the formula behaves under that assumption. They do not prove real-world performance. The buffer test is not proven on real customer deliveries.
"""
    return report


def segment_table(metrics, column):
    lines = [
        f"### {SEGMENT_TITLES[column]}",
        "",
        "| Segment | n | Small-sample warning (`n < 10`) | Mean error / bias (min) | Median error (min) | MAE (min) | Within ±5 min (%) |",
        "|---|---:|---|---:|---:|---:|---:|",
    ]
    for name in SEGMENT_ORDER[column]:
        values = metrics["segment_breakdowns"][column][name]
        lines.append(
            "| {name} | {n} | {warning} | {bias} | {median} | {mae} | {pct}% |".format(
                name=name,
                n=values["n"],
                warning=str(values["small_sample_warning"]),
                bias=values["mean_error_bias"],
                median=values["median_error"],
                mae=values["mae"],
                pct=values["pct_within_5min"],
            )
        )
    lines.append("")
    return "\n".join(lines)


def build_report(metrics):
    n = metrics["n_eligible"]
    within_count = metrics["count_within_5min"]
    late_count = metrics["count_late_gt_5min"]
    early_count = metrics["count_early_lt_minus_5min"]
    small_samples = [
        f"{column}: {name}"
        for column, groups in metrics["segment_breakdowns"].items()
        for name, values in groups.items()
        if values["small_sample_warning"]
    ]
    warning_sentence = (
        "No segment has `n < 10`, so no small-sample warning is raised in any table."
        if not small_samples
        else "Small-sample warning (`n < 10`) applies to: " + ", ".join(small_samples) + "."
    )

    headline_rows = [
        ("Eligible trips (`n`)", str(n)),
        ("Mean error / bias (minutes)", str(metrics["mean_error_bias"])),
        ("Median error (minutes)", str(metrics["median_error"])),
        ("Mean absolute error / MAE (minutes)", str(metrics["mae"])),
        ("Median absolute error (minutes)", str(metrics["median_absolute_error"])),
        ("Within ±5 minutes — count", str(within_count)),
        ("Within ±5 minutes — share", f"{metrics['pct_within_5min']}%"),
        ("Late (> +5 minutes) — count", str(late_count)),
        ("Late (> +5 minutes) — share", f"{metrics['pct_late_gt_5min']}%"),
        ("Early (< −5 minutes) — count", str(early_count)),
        ("Early (< −5 minutes) — share", f"{metrics['pct_early_lt_minus_5min']}%"),
    ]
    headline_table = "\n".join(
        ["| Metric | Value |", "|---|---:|"] + [f"| {name} | {value} |" for name, value in headline_rows]
    )

    breakdown_tables = "\n".join(
        segment_table(metrics, column) for column in SEGMENT_ORDER
    )

    report = f"""# Task 05 — Accuracy of Asha's First Pickup ETA

**Input:** `data/processed/deliveries_clean.csv`, filtered to `eligible_for_eta_eval == True` (n = {n})
**Authoritative metrics:** `outputs/metrics_summary.json`
**Analysis script:** `src/04_analyze_eta.py`
**Charts:** `outputs/figures/`
**Raw SHA-256:** `{EXPECTED_RAW_SHA256}` (unchanged)

**Synthetic data notice:** All rows use `data_origin = "synthetic_simulated"`. These results test Asha's pickup ETA formula against the documented simulation assumptions, not real customer logs.

## Plain-English Answer First

**Can customers rely on that first estimate? Partly.**

For **{within_count} of {n}** eligible trips (**{metrics['pct_within_5min']}%**), the parcel arrived within ±5 minutes of the first ETA. For **{late_count} of {n}** trips (**{metrics['pct_late_gt_5min']}%**), the parcel arrived more than 5 minutes late. For **{early_count} of {n}** trips (**{metrics['pct_early_lt_minus_5min']}%**), the parcel arrived more than 5 minutes early.

The median trip arrived **{metrics['median_error']} minutes late**, and the mean error was **{metrics['mean_error_bias']} minutes late**. The mean absolute error (MAE) was **{metrics['mae']} minutes**, with a median absolute error of **{metrics['median_absolute_error']} minutes**.

**What this means for customers:** the first ETA is a useful guide. Most trips arrive close to it. But {metrics['pct_late_gt_5min']}% of trips arrive more than 5 minutes late, so customers should not treat the first ETA as a firm promise.

## Headline Metrics

| Metric | Value |
|---|---:|
{chr(10).join(f"| {name} | {value} |" for name, value in headline_rows)}

**Why the mean is higher than the median:** the mean error ({metrics['mean_error_bias']} minutes) is above the median error ({metrics['median_error']} minutes) because **{metrics['outlier_count']}** flagged extreme outliers have very large positive errors. The median shows the typical trip. The mean is pulled upward by this extreme late tail.

**Count check:** `{within_count} + {late_count} + {early_count} = {n}`. The shares add to 100% within rounding.

## Segment Breakdowns

All segment metrics use the same {n} eligible trips. A positive bias means the parcel arrived later than the first ETA.

{breakdown_tables}
**Small-sample check:** {warning_sentence}

## Charts and What to Look For

![Figure 1 — Distribution of ETA error](../outputs/figures/01_error_distribution.png)

**Figure 1 — Distribution of ETA error.** What to look for: most trips cluster near zero, while a small tail of extreme late trips stretches far to the right. The vertical lines mark exact prediction and the ±5 minute tolerance.

![Figure 2 — Actual duration vs. first ETA](../outputs/figures/02_actual_vs_first_eta.png)

**Figure 2 — Actual duration vs. first ETA.** What to look for: points on the dashed line match the first ETA exactly; points above it arrived late. Red X marks show the extreme outliers.

![Figure 3 — MAE by area and delivery method](../outputs/figures/03_mae_by_area_and_method.png)

**Figure 3 — MAE by area and delivery method.** What to look for: higher bars mean larger typical error. Compare scooter and bicycle within each area.

![Figure 4 — Bias by time bucket and weather](../outputs/figures/04_bias_by_time_and_weather.png)

**Figure 4 — Bias by time bucket and weather.** What to look for: bars above zero mean parcels arrived later than promised. Compare clear and rain within each pickup time bucket.

## Honesty Note

These metrics evaluate Asha's pickup ETA formula against our documented simulation assumptions. They do **not** come from real customer logs. As described in `docs/DATA_DICTIONARY.md`, the simulated actual duration adds unmodeled delays and noise to the first ETA, and extreme outliers add a large delay. The results are therefore a controlled L0 check of the formula, not proof of real-world performance.
"""
    return report


def main():
    raw_sha256 = hashlib.sha256(RAW_CSV.read_bytes()).hexdigest()
    if raw_sha256 != EXPECTED_RAW_SHA256:
        raise SystemExit(
            "Raw SHA-256 mismatch. Refusing to continue.\n"
            f"Expected: {EXPECTED_RAW_SHA256}\nFound:    {raw_sha256}"
        )

    eligible = load_eligible_rows()
    metrics = build_metrics(eligible)
    metrics["stress_test"] = build_stress_test(eligible, metrics)

    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    with METRICS_JSON.open("w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2, ensure_ascii=False)
        handle.write("\n")

    make_error_distribution(eligible)
    make_actual_vs_first_eta(eligible)
    grouped_mae_by_area_and_method(eligible)
    grouped_bias_by_time_and_weather(eligible)
    make_buffer_comparison(metrics["stress_test"], metrics["n_eligible"])

    REPORT_MD.write_text(build_report(metrics), encoding="utf-8")
    STRESS_REPORT_MD.write_text(build_stress_report(metrics), encoding="utf-8")

    print(f"Raw SHA-256: {raw_sha256} (unchanged)")
    print(f"Eligible trips used: {metrics['n_eligible']}")
    print(
        "Headline: "
        f"mean={metrics['mean_error_bias']} min, "
        f"median={metrics['median_error']} min, "
        f"MAE={metrics['mae']} min, "
        f"within_5min={metrics['count_within_5min']} ({metrics['pct_within_5min']}%), "
        f"late={metrics['count_late_gt_5min']} ({metrics['pct_late_gt_5min']}%), "
        f"early={metrics['count_early_lt_minus_5min']} ({metrics['pct_early_lt_minus_5min']}%)"
    )
    print(f"Wrote: {METRICS_JSON}")
    print(f"Wrote: {FIGURES_DIR / '01_error_distribution.png'}")
    print(f"Wrote: {FIGURES_DIR / '02_actual_vs_first_eta.png'}")
    print(f"Wrote: {FIGURES_DIR / '03_mae_by_area_and_method.png'}")
    print(f"Wrote: {FIGURES_DIR / '04_bias_by_time_and_weather.png'}")
    print(f"Wrote: {REPORT_MD}")
    print(f"Wrote: {BUFFER_FIGURE}")
    print(f"Wrote: {STRESS_REPORT_MD}")


if __name__ == "__main__":
    main()
