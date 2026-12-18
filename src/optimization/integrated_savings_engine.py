
import pandas as pd
import numpy as np

from pathlib import Path
from datetime import datetime, timezone

BASE = Path("data/processed")

print("\n===== DATAOPTIMA INTEGRATED SAVINGS ENGINE =====")

records = []


def load_report(filename, required_columns):

    path = BASE / filename

    if not path.exists():
        raise FileNotFoundError(
            f"Required report missing: {path}"
        )

    df = pd.read_csv(path)

    df.columns = df.columns.str.strip()

    if df.empty:
        raise RuntimeError(
            f"Report is empty: {filename}"
        )

    missing = set(required_columns) - set(df.columns)

    if missing:
        raise RuntimeError(
            f"{filename}: Missing columns {missing}"
        )

    return df


def add_record(
    service,
    strategy,
    scenario,
    monthly,
    annual,
    source,
    status,
    notes
):

    if not np.isfinite([monthly, annual]).all():
        raise ValueError("Invalid savings amount.")

    records.append({
        "service": service,
        "optimization_strategy": strategy,
        "scenario": scenario,
        "potential_monthly_savings": monthly,
        "potential_annual_savings": annual,
        "data_source": source,
        "status": status,
        "notes": notes
    })


# ======================================
# 1. SAFE DUPLICATE OPTIMIZATION
# ======================================

safe = load_report(
    "safe_savings_report.csv",
    [
        "eligible_monthly_savings",
        "eligible_annual_savings"
    ]
)

safe_monthly = float(
    safe["eligible_monthly_savings"].sum()
)

safe_annual = float(
    safe["eligible_annual_savings"].sum()
)

add_record(
    "AWS S3",
    "Safe Duplicate Optimization",
    "Collected S3 objects",
    safe_monthly,
    safe_annual,
    "AWS_METADATA_AND_LOCAL_POLICIES",
    "APPROVAL_REQUIRED",
    "Only eligible duplicate objects included."
)

print("Safe duplicate report integrated.")


# ======================================
# 2. FORMAT OPTIMIZATION
# ======================================

formats = load_report(
    "format_savings_report.csv",
    [
        "scenario",
        "format",
        "monthly_savings",
        "annual_savings",
        "integrity_status"
    ]
)

# Corrected column name: format

formats = formats[
    formats["format"].str.strip().str.upper().isin(
        ["GZIP", "PARQUET"]
    )
].copy()

if formats.empty:
    raise RuntimeError(
        "No GZIP or Parquet scenarios found."
    )

if not formats["integrity_status"].eq("PASSED").all():
    raise RuntimeError(
        "Format integrity validation failed."
    )

for _, row in formats.iterrows():

    add_record(
        "AWS S3",
        "Format Optimization",
        f"{row['scenario']} - {row['format']}",
        float(row["monthly_savings"]),
        float(row["annual_savings"]),
        "LOCAL_BENCHMARK_EXTRAPOLATION",
        "SCENARIO_ONLY",
        "Gross storage savings. Conversion costs excluded."
    )

print("Format optimization report integrated.")


# ======================================
# 3. LIFECYCLE OPTIMIZATION
# ======================================

lifecycle = load_report(
    "net_savings_report.csv",
    [
        "scenario",
        "annual_net_savings",
        "data_source",
        "retrieval_price_source",
        "decision"
    ]
)

for _, row in lifecycle.iterrows():

    annual = float(row["annual_net_savings"])

    add_record(
        "AWS S3",
        "Lifecycle Optimization",
        str(row["scenario"]),
        annual / 12,
        annual,
        str(row["data_source"]),
        "SCENARIO_ONLY",
        (
            f"Decision: {row['decision']}. "
            f"Retrieval pricing: "
            f"{row['retrieval_price_source']}. "
            "Monthly figure is annual net savings / 12."
        )
    )

print("Lifecycle optimization report integrated.")


# ======================================
# 4. GLUE ETL OPTIMIZATION
# ======================================

glue = load_report(
    "glue_optimization_report.csv",
    [
        "job_name",
        "current_monthly_cost",
        "estimated_monthly_cost",
        "potential_monthly_savings",
        "potential_annual_savings",
        "data_source",
        "recommendation"
    ]
)

if not glue["data_source"].eq("SIMULATED").all():
    raise RuntimeError(
        "Unexpected Glue data source."
    )

if glue["job_name"].duplicated().any():
    raise RuntimeError(
        "Duplicate Glue recommendations found."
    )

for _, row in glue.iterrows():

    add_record(
        "AWS Glue",
        "ETL Cost Optimization",
        str(row["job_name"]),
        float(row["potential_monthly_savings"]),
        float(row["potential_annual_savings"]),
        "SIMULATED",
        "VALIDATION_REQUIRED",
        str(row["recommendation"])
    )

print("Glue optimization report integrated.")


# ======================================
# 5. CENTRALIZED REPORT
# ======================================

report = pd.DataFrame(records)

report["currency"] = "USD"

report["generated_at"] = datetime.now(
    timezone.utc
).isoformat()

report = report.sort_values(
    ["service", "potential_annual_savings"],
    ascending=[True, False]
)

report.to_csv(
    BASE / "integrated_savings_report.csv",
    index=False
)

print("\n===== CENTRALIZED SAVINGS REPORT =====")

print(report[[
    "service",
    "optimization_strategy",
    "scenario",
    "potential_monthly_savings",
    "potential_annual_savings",
    "status"
]].round(6).to_string(index=False))


# ======================================
# 6. GLUE FINANCIAL SUMMARY
# ======================================

glue_current = float(
    glue["current_monthly_cost"].sum()
)

glue_optimized = float(
    glue["estimated_monthly_cost"].sum()
)

glue_savings = glue_current - glue_optimized

print("\n===== GLUE SIMULATED FINANCIAL SUMMARY =====")

print(f"Current monthly cost: ${glue_current:.2f}")

print(f"Optimized monthly cost: ${glue_optimized:.2f}")

print(f"Potential monthly savings: ${glue_savings:.2f}")

print(
    f"Potential annual savings: "
    f"${glue_savings * 12:.2f}"
)

if glue_current > 0:

    print(
        f"Potential reduction: "
        f"{glue_savings / glue_current * 100:.2f}%"
    )


# ======================================
# 7. SAFE S3 SAVINGS SUMMARY
# ======================================

print("\n===== SAFE S3 SAVINGS =====")

print(
    f"Eligible monthly savings: "
    f"${safe_monthly:.8f}"
)

print(
    f"Eligible annual savings: "
    f"${safe_annual:.8f}"
)


# ======================================
# 8. FINAL REPORT SUMMARY
# ======================================

print("\n===== REPORT SUMMARY =====")

print("Optimization records:", len(report))

print(
    "Optimization strategies:",
    report["optimization_strategy"].nunique()
)

print(
    "AWS services:",
    report["service"].nunique()
)

print("\nS3 scenarios are not added together.")
print("Simulated savings are not actual AWS savings.")
print("No AWS resources modified.")

print("\nIntegrated report exported successfully!")

print("Integrated savings engine completed!")
