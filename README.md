# RouteSense L0 — Delivery Intelligence AI

**AI Super 20 — Quasar | Route Sense - Delivery Intelligence AI (Level L0: Foundation & Dataset Preparation)**
**Author:** Savio Chacko Xavier

RouteSense L0 checks one question from Asha, a delivery dispatcher in Kochi:

> "At pickup, Asha gives customers a first ETA in minutes from pickup. Can customers rely on that first estimate? What, if anything, should Asha change on the 1. Pickup or 2. First ETA?"

**Short answer:** Customers can partly rely on the first ETA, but it is systematically optimistic. On `n = 95` eligible simulated trips, `70.53%` arrive within ±5 minutes, `29.47%` arrive more than 5 minutes late, and `0.0%` arrive more than 5 minutes early. The mean error is `+5.62` minutes, the median error is `+3.0` minutes, and MAE is `6.04` minutes. **Recommendation: add a Universal +3 min buffer** (within ±5 minutes improves to `80.0%`, MAE falls to `4.71`), but validate it on real Kochi data in L1 first.

**Synthetic data notice:** Every row has `data_origin = "synthetic_simulated"`. L0 tests Asha's pickup ETA formula against documented simulation assumptions. It does not use real customer orders.

## Submission Links

- **Live repository:** https://github.com/saviochackoxavier-tech/routesense
- **Demo link:** Not applicable at L0. There is no deployed app yet. The L1 live demo link goes here.

## Quick Start

Install the three libraries in `requirements.txt` (Python 3 standard library plus `pandas`, `numpy`, `matplotlib`), then run from the project root:

```bash
python src/run_all.py
```

`src/run_all.py` protects the raw file: if `data/raw/deliveries_raw.csv` exists, it is **never regenerated**; its SHA-256 must equal `8040b6651230a61bbe97266ff2b45eef0e10f89218641e0d5cdf82d9284721c7` or the run aborts. It then runs `02_audit_records.py`, `03_clean_dataset.py`, and `04_analyze_eta.py` in order, and checks the hash again at the end.

## Prompts and Scripts Used

- **Task brief:** the RouteSense L0 brief (Tasks 01–07) guides every step. The task documents in `docs/` answer each task in order.
- **Pipeline scripts:** `src/01_generate_dataset.py` (raw data, runs only if the raw file is missing), `src/02_audit_records.py` (anomaly audit), `src/03_clean_dataset.py` (cleaning and flags), `src/04_analyze_eta.py` (metrics, stress tests, figures), and `src/run_all.py` (safe end-to-end runner).
- **No AI prompt is part of the pipeline.** All metrics are computed by the scripts above from the raw CSV, and `outputs/metrics_summary.json` is their single source of truth.

## Key Findings

All values below are verbatim from `outputs/metrics_summary.json`.

| Metric | Value |
|---|---:|
| Eligible trips (`n`) | 95 |
| Mean error / bias (minutes) | 5.62 |
| Median error (minutes) | 3.0 |
| Mean absolute error / MAE (minutes) | 6.04 |
| Median absolute error (minutes) | 3.0 |
| Within ±5 minutes | 67 (`70.53%`) |
| Late (> +5 minutes) | 28 (`29.47%`) |
| Early (< −5 minutes) | 0 (`0.0%`) |
| Extreme outliers flagged | 4 |

**Stress test (`stress_test`):** without the `4` outliers (`n = 91`), bias is `3.85`, median error is `3.0`, MAE is `4.29`, `73.63%` (`67/91`) are within ±5 minutes, `26.37%` (`24/91`) are late, and `0.0%` (`0/91`) are early. Verdict: **Yes**, "ETA is systematically optimistic" survives.

**Buffer comparison (`n = 95`):**

| Option | Within ±5 min | Late > +5 min | Early < −5 min | MAE (min) |
|---|---:|---:|---:|---:|
| Baseline | 67 (`70.53%`) | 28 (`29.47%`) | 0 (`0.0%`) | 6.04 |
| +3 Universal | 76 (`80.0%`) | 16 (`16.84%`) | 3 (`3.16%`) | 4.71 |
| +5 Universal | 74 (`77.89%`) | 12 (`12.63%`) | 9 (`9.47%`) | 4.96 |
| +3 Targeted | 73 (`76.84%`) | 20 (`21.05%`) | 2 (`2.11%`) | 5.15 |

Best option: **Universal +3 min**. *This buffer test is evaluated on simulated L0 data—it is not proven on real customer deliveries.*

## Charts

![Figure 1 — Distribution of ETA error](outputs/figures/01_error_distribution.png)

![Figure 2 — Actual duration vs. first ETA](outputs/figures/02_actual_vs_first_eta.png)

![Figure 3 — MAE by area and delivery method](outputs/figures/03_mae_by_area_and_method.png)

![Figure 4 — Bias by time bucket and weather](outputs/figures/04_bias_by_time_and_weather.png)

![Figure 5 — Buffer comparison](outputs/figures/05_buffer_comparison.png)

## Repository Structure

```text
routesense-l0/
├── README.md
├── LICENSE
├── SECURITY.md
├── PRIVACY_POLICY.md
├── requirements.txt
├── .gitignore
├── data/
│   ├── raw/
│   │   ├── deliveries_raw.csv          # 120 rows, locked SHA-256, never edited
│   │   └── field_notes_raw.md          # Kochi observations + synthetic declaration
│   └── processed/
│       ├── deliveries_clean.csv        # 116 unique trips, 95 eligible
│       └── cleaning_log.csv            # 35 audit-log rows
├── docs/
│   ├── DATA_DICTIONARY.md
│   ├── TASK_02_PARCEL_JOURNEY.md
│   ├── TASK_03_ANOMALY_AUDIT.md
│   ├── TASK_04_CLEANING_DECISIONS.md
│   ├── TASK_05_ACCURACY_REPORT.md
│   ├── TASK_06_STRESS_TEST.md
│   ├── TASK_07_RECOMMENDATION.md
│   ├── TECHNICAL_DOCUMENT.md
│   ├── VIDEO_WALKTHROUGH_SCRIPT.md
│   └── INTERVIEW_QA.md
├── outputs/
│   ├── metrics_summary.json            # single source of truth for all metrics
│   └── figures/
│       ├── 01_error_distribution.png
│       ├── 02_actual_vs_first_eta.png
│       ├── 03_mae_by_area_and_method.png
│       ├── 04_bias_by_time_and_weather.png
│       └── 05_buffer_comparison.png
└── src/
    ├── 01_generate_dataset.py          # only runs if raw CSV is missing
    ├── 02_audit_records.py
    ├── 03_clean_dataset.py
    ├── 04_analyze_eta.py
    └── run_all.py                      # safe end-to-end runner
```

## Deliverables by Task

| Task | Deliverable | Document | Status |
|---|---|---|---|
| 01 | Raw dataset, field notes, data dictionary | [Raw CSV](data/raw/deliveries_raw.csv), [field notes](data/raw/field_notes_raw.md), [data dictionary](docs/DATA_DICTIONARY.md) | Complete |
| 02 | Parcel journey trace (`RS-0007`, `RS-0012`, `RS-0004`) | [Task 02](docs/TASK_02_PARCEL_JOURNEY.md) | Complete |
| 03 | Anomaly audit report | [Task 03](docs/TASK_03_ANOMALY_AUDIT.md) | Complete |
| 04 | Clean dataset, cleaning log, reconciliation | [Task 04](docs/TASK_04_CLEANING_DECISIONS.md), [clean CSV](data/processed/deliveries_clean.csv), [cleaning log](data/processed/cleaning_log.csv) | Complete |
| 05 | Accuracy report, metrics JSON, charts 01–04 | [Task 05](docs/TASK_05_ACCURACY_REPORT.md), [metrics JSON](outputs/metrics_summary.json) | Complete |
| 06 | Stress test report, buffer chart 05 | [Task 06](docs/TASK_06_STRESS_TEST.md) | Complete |
| 07 | Recommendations, technical document, video script, Q&A, packaging | [Task 07](docs/TASK_07_RECOMMENDATION.md), [technical document](docs/TECHNICAL_DOCUMENT.md), [video script](docs/VIDEO_WALKTHROUGH_SCRIPT.md), [Q&A](docs/INTERVIEW_QA.md) | Complete |

## L0 Submission Status

- All tasks 01–07 are complete, and `python src/run_all.py` exits with code 0.
- Raw SHA-256 is locked at `8040b6651230a61bbe97266ff2b45eef0e10f89218641e0d5cdf82d9284721c7`.
- Metrics are single-source from `outputs/metrics_summary.json`.
- L0 package complete; pushed to GitHub for review.
- Next level (L1) starts with real Kochi delivery data collection and validation of the `+3` minute buffer.
