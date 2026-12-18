
import os
import numpy as np
import pandas as pd
import pymysql

from pathlib import Path
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv

load_dotenv()

REGION = os.getenv("AWS_REGION")

rng = np.random.default_rng(42)

print("\n===== DATAOPTIMA GLUE WORKLOAD GENERATOR =====")

# Enterprise ETL job configurations

jobs = [
    ("Sales_ETL", "G.1X", 10, 40),
    ("Customer_ETL", "G.1X", 8, 25),
    ("Application_Logs_ETL", "G.2X", 20, 60),
    ("Inventory_ETL", "G.1X", 6, 20),
    ("Daily_Reporting_ETL", "G.1X", 12, 45)
]

worker_dpus = {
    "G.1X": 1,
    "G.2X": 2
}

records = []

today = datetime.now(timezone.utc).replace(
    hour=0,
    minute=0,
    second=0,
    microsecond=0,
    tzinfo=None
)

# Generate 30 days of job execution history

for job_name, worker_type, workers, avg_minutes in jobs:

    for day in range(1, 31):

        run_date = today - timedelta(days=day)

        started_at = run_date + timedelta(
            hours=int(rng.integers(1, 6))
        )

        execution_seconds = max(
            60,
            int(
                rng.normal(
                    avg_minutes * 60,
                    avg_minutes * 60 * 0.15
                )
            )
        )

        status = str(rng.choice(
            ["SUCCEEDED", "FAILED"],
            p=[0.94, 0.06]
        ))

        total_dpus = workers * worker_dpus[worker_type]

        dpu_seconds = total_dpus * execution_seconds

        completed_at = started_at + timedelta(
            seconds=execution_seconds
        )

        run_id = (
            f"SIM-{job_name}-"
            f"{run_date.strftime('%Y%m%d')}"
        )

        records.append({
            "aws_run_id": run_id,
            "job_name": job_name,
            "region": REGION,
            "worker_type": worker_type,
            "number_of_workers": workers,
            "total_dpus": total_dpus,
            "execution_time_seconds": execution_seconds,
            "dpu_seconds": dpu_seconds,
            "job_status": status,
            "started_at": started_at,
            "completed_at": completed_at,
            "data_source": "SIMULATED"
        })

# Validate generated data

assert len(records) == 150

report = pd.DataFrame(records)

assert not report["aws_run_id"].duplicated().any()

assert report["execution_time_seconds"].gt(0).all()

# Connect to MySQL

connection = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

try:

    query = """
        INSERT INTO glue_job_runs (
            aws_run_id,
            job_name,
            region,
            worker_type,
            number_of_workers,
            total_dpus,
            execution_time_seconds,
            dpu_seconds,
            job_status,
            started_at,
            completed_at,
            data_source
        )
        VALUES (
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s
        )
        ON DUPLICATE KEY UPDATE
            worker_type = %s,
            number_of_workers = %s,
            total_dpus = %s,
            execution_time_seconds = %s,
            dpu_seconds = %s,
            job_status = %s,
            started_at = %s,
            completed_at = %s
    """

    with connection.cursor() as cursor:

        for record in records:

            values = tuple(record.values())

            cursor.execute(
                query,
                values + values[3:11]
            )

    connection.commit()

    print("\nMySQL insertion successful!")

except Exception:

    connection.rollback()
    raise

finally:

    connection.close()

# Export simulated execution history

Path("data/processed").mkdir(
    parents=True,
    exist_ok=True
)

report.to_csv(
    "data/processed/glue_simulated_history.csv",
    index=False
)

# Generate job summary

summary = report.groupby("job_name").agg(
    total_runs=("aws_run_id", "count"),
    workers=("number_of_workers", "first"),
    total_dpus=("total_dpus", "first"),
    avg_duration_seconds=(
        "execution_time_seconds", "mean"
    ),
    total_dpu_seconds=("dpu_seconds", "sum"),
    failed_runs=(
        "job_status",
        lambda x: (x == "FAILED").sum()
    )
).reset_index()

summary["avg_duration_minutes"] = (
    summary["avg_duration_seconds"] / 60
).round(2)

summary["total_dpu_hours"] = (
    summary["total_dpu_seconds"] / 3600
).round(2)

print("\n===== SIMULATED GLUE JOB SUMMARY =====")

print(summary[[
    "job_name",
    "total_runs",
    "workers",
    "total_dpus",
    "avg_duration_minutes",
    "total_dpu_hours",
    "failed_runs"
]].to_string(index=False))

print("\nTotal job runs:", len(report))
print("Unique ETL jobs:", report["job_name"].nunique())

print("\n===== JOB STATUS SUMMARY =====")
print(report["job_status"].value_counts())

print("\nData source: SIMULATED")
print("CSV report exported successfully!")
print("No actual AWS Glue jobs executed.")
print("Workload generation completed!")
