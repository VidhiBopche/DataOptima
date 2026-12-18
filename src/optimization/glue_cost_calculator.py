
import os
import pandas as pd
import pymysql

from pathlib import Path
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

load_dotenv()

REGION = os.getenv("AWS_REGION")

print("\n===== DATAOPTIMA GLUE COST CALCULATOR =====")

end_date = datetime.now(timezone.utc).replace(
    hour=0,
    minute=0,
    second=0,
    microsecond=0,
    tzinfo=None
)

start_date = end_date - timedelta(days=30)

connection = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

try:

    # Fetch simulated execution history

    jobs = pd.read_sql("""
        SELECT
            aws_run_id,
            job_name,
            worker_type,
            number_of_workers,
            total_dpus,
            execution_time_seconds,
            dpu_seconds,
            job_status,
            started_at
        FROM glue_job_runs
        WHERE region = %s
        AND data_source = 'SIMULATED'
        AND started_at >= %s
        AND started_at < %s
    """, connection, params=(
        REGION, start_date, end_date
    ))

    # Fetch verified AWS pricing

    pricing = pd.read_sql("""
        SELECT price_per_dpu_hour
        FROM glue_pricing
        WHERE region = %s
        AND execution_class = 'STANDARD'
        AND price_source = 'AWS_API'
    """, connection, params=(REGION,))

finally:

    connection.close()

# Validate input

if jobs.empty:
    raise RuntimeError("No simulated Glue runs found.")

if len(pricing) != 1:
    raise RuntimeError("Verified Glue pricing unavailable.")

price = float(
    pricing["price_per_dpu_hour"].iloc[0]
)

if price <= 0:
    raise RuntimeError("Invalid Glue price.")

jobs["dpu_seconds"] = pd.to_numeric(
    jobs["dpu_seconds"],
    errors="raise"
)

if (
    jobs["dpu_seconds"].isna().any()
    or jobs["dpu_seconds"].lt(0).any()
):
    raise RuntimeError("Invalid DPU consumption.")

# Calculate individual job execution costs

jobs["dpu_hours"] = (
    jobs["dpu_seconds"] / 3600
)

jobs["execution_cost"] = (
    jobs["dpu_hours"] * price
)

jobs["failed_execution_cost"] = (
    jobs["execution_cost"].where(
        jobs["job_status"] == "FAILED",
        0
    )
)

jobs["failed_run"] = (
    jobs["job_status"] == "FAILED"
).astype(int)

# Generate job-wise cost summary

summary = jobs.groupby("job_name").agg(
    total_runs=("aws_run_id", "count"),
    failed_runs=("failed_run", "sum"),
    total_dpu_hours=("dpu_hours", "sum"),
    avg_duration_seconds=(
        "execution_time_seconds", "mean"
    ),
    monthly_cost=("execution_cost", "sum"),
    failed_job_cost=("failed_execution_cost", "sum"),
    avg_cost_per_run=("execution_cost", "mean")
).reset_index()

summary["avg_duration_minutes"] = (
    summary["avg_duration_seconds"] / 60
)

summary["annual_cost"] = (
    summary["monthly_cost"] * 12
)

summary["failure_percentage"] = (
    summary["failed_runs"]
    / summary["total_runs"] * 100
)

total_cost = summary["monthly_cost"].sum()

summary["cost_percentage"] = (
    summary["monthly_cost"] / total_cost * 100
    if total_cost > 0 else 0
)

summary["region"] = REGION
summary["price_per_dpu_hour"] = price
summary["execution_class"] = "STANDARD"
summary["data_source"] = "SIMULATED"
summary["period_start"] = start_date.date()
summary["period_end_exclusive"] = end_date.date()

summary = summary.sort_values(
    "monthly_cost",
    ascending=False
)

# Display financial report

print("\nRegion:", REGION)
print("Data source: SIMULATED")
print("Price per DPU-hour:", price)
print("Total job runs:", len(jobs))

print("\n===== JOB-WISE COST ANALYSIS =====")

print(summary[[
    "job_name",
    "total_runs",
    "total_dpu_hours",
    "monthly_cost",
    "annual_cost",
    "failed_job_cost",
    "cost_percentage"
]].round(4).to_string(index=False))

print("\n===== FINANCIAL SUMMARY =====")

print(
    "Estimated monthly cost:",
    f"${total_cost:.2f}"
)

print(
    "Projected annual cost:",
    f"${total_cost * 12:.2f}"
)

print(
    "Failed execution cost:",
    f"${summary['failed_job_cost'].sum():.2f}"
)

print(
    "Most expensive ETL job:",
    summary.iloc[0]["job_name"]
)

if not summary["total_runs"].eq(30).all():
    print(
        "WARNING: Some jobs do not have "
        "30 runs in the analysis window."
    )

# Export reports for dashboard

Path("data/processed").mkdir(
    parents=True,
    exist_ok=True
)

jobs["region"] = REGION
jobs["data_source"] = "SIMULATED"

jobs.to_csv(
    "data/processed/glue_execution_costs.csv",
    index=False
)

summary.to_csv(
    "data/processed/glue_cost_report.csv",
    index=False
)

print("\nCost reports exported successfully!")
print("No actual AWS Glue jobs executed.")
print("Glue cost analysis completed!")
