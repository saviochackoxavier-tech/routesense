#!/usr/bin/env python3
"""Run the RouteSense L0 pipeline end to end with raw-data protection.

Safety rule:
  - If data/raw/deliveries_raw.csv already exists, NEVER regenerate it.
    Verify its SHA-256 equals the locked checksum and abort on mismatch.
  - Only if the raw file is missing, run src/01_generate_dataset.py first.
  - Then run 02_audit_records.py, 03_clean_dataset.py and 04_analyze_eta.py
    in order, and re-verify the raw SHA-256 at the very end.
"""

import hashlib
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_CSV = BASE_DIR / "data" / "raw" / "deliveries_raw.csv"
EXPECTED_RAW_SHA256 = (
    "8040b6651230a61bbe97266ff2b45eef0e10f89218641e0d5cdf82d9284721c7"
)

STAGES = [
    ("Task 03: Audit raw records", "02_audit_records.py"),
    ("Task 04: Clean dataset", "03_clean_dataset.py"),
    ("Task 05/06: Analyze ETA and stress test", "04_analyze_eta.py"),
]


def sha256_of(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fail(message):
    print(f"FAIL: {message}")
    raise SystemExit(1)


def verify_raw_checksum(label):
    if not RAW_CSV.exists():
        fail(f"Raw dataset is missing: {RAW_CSV}")
    digest = sha256_of(RAW_CSV)
    print(f"[{label}] Raw SHA-256: {digest}")
    if digest != EXPECTED_RAW_SHA256:
        fail(
            "Raw dataset SHA-256 mismatch. Refusing to continue.\n"
            f"  Expected: {EXPECTED_RAW_SHA256}\n"
            f"  Found:    {digest}"
        )
    print(f"[{label}] PASS: raw SHA-256 matches the locked checksum.")
    return digest


def run_stage(label, script_name):
    script = BASE_DIR / "src" / script_name
    if not script.exists():
        fail(f"Missing script: {script}")
    print("")
    print(f"=== {label} ({script_name}) ===")
    result = subprocess.run([sys.executable, str(script)], cwd=BASE_DIR)
    if result.returncode != 0:
        fail(f"{label} failed with exit code {result.returncode}")
    print(f"PASS: {label}")


def main():
    print("RouteSense L0: full pipeline run")
    print(f"Project folder: {BASE_DIR}")
    print(f"Python: {sys.version.split()[0]}")

    if RAW_CSV.exists():
        print("")
        print("Raw dataset found. It will NOT be regenerated.")
        verify_raw_checksum("pre-run")
    else:
        print("")
        print("Raw dataset is missing. Generating it with 01_generate_dataset.py.")
        run_stage("Task 01: Generate raw dataset", "01_generate_dataset.py")
        verify_raw_checksum("post-generation")

    for label, script_name in STAGES:
        run_stage(label, script_name)

    print("")
    verify_raw_checksum("final")
    print("")
    print("All stages PASSED. RouteSense L0 pipeline is complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
