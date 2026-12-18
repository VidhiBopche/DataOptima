
import os
import boto3
import pymysql
import pandas as pd

from pathlib import Path
from datetime import timezone
from dotenv import load_dotenv

load_dotenv()

REGION = os.getenv("AWS_REGION")
PROFILE = os.getenv("AWS_PROFILE")

print("\n===== DATAOPTIMA GLUE JOB COLLECTOR =====")
print("Region:", REGION)

session = boto3.Session(profile_name=PROFILE)

glue = session.client(
    "glue",
    region_name=REGION
)

worker_dpus = {
    "G.1X": 1,
    "G.2X": 2,
    "G.4X": 4,
    "G.8X": 8,
    "G.12X": 12,
    "G.16X": 16
}

# Limit collection for our prototype

MAX_JOBS = 20
MAX_RUNS_PER_JOB = 30

jobs = []

paginator = glue.get_paginator("list_jobs")

for page in paginator.paginate(
    PaginationConfig={"MaxItems": MAX_JOBS}
):

    jobs.extend(page.get("JobNames", []))

print("Glue jobs found:", len(jobs))

records = []

def mysql_datetime(value):

    if value is None:
        return None

    return value.astimezone(
        timezone.utc
    ).replace(tzinfo=None)


# Collect execution history

for job_name in jobs:

    print("\nCollecting job:", job_name)

    run_paginator = glue.get_paginator(
        "get_job_runs"
    )

    for page in run_paginator.paginate(
        JobName=job_name,
        PaginationConfig={
            "MaxItems": MAX_RUNS_PER_JOB
        }
    ):

        for run in page.get("JobRuns", []):

            worker_type = run.get("WorkerType")
            workers = run.get("NumberOfWorkers")

            total_dpus = None

            if (
                worker_type in worker_dpus
                and workers is not None
            ):

                total_dpus = (
                    workers * worker_dpus[worker_type]
                )

            records.append({
                "aws_run_id": run["Id"],
                "job_name": job_name,
                "region": REGION,
                "worker_type": worker_type,
                "number_of_workers": workers,
                "total_dpus": total_dpus,
                "execution_time_seconds":
                    run.get("ExecutionTime"),
                "dpu_seconds":
                    run.get("DPUSeconds"),
                "job_status":
                    run.get("JobRunState"),
                "started_at":
                    mysql_datetime(run.get("StartedOn")),
                "completed_at":
                    mysql_datetime(run.get("CompletedOn")),
                "data_source": "AWS_API"
            })

print("\nJob runs collected:", len(records))

Path("data/processed").mkdir(
    parents=True,
    exist_ok=True
)

columns = [
    "aws_run_id",
    "job_name",
    "region",
    "worker_type",
    "number_of_workers",
    "total_dpus",
    "execution_time_seconds",
    "dpu_seconds",
    "job_status",
    "started_at",
    "completed_at",
    "data_source"
]

report = pd.DataFrame(
    records,
    columns=columns
)

report.to_csv(
    "data/processed/glue_job_history.csv",
    index=False
)

if not records:

    print("\nNo Glue execution history available.")
    print("Empty history report exported.")
    print("Simulated workloads will be used next.")
    print("No Glue jobs were executed.")

else:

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

                values = tuple(
                    record[column]
                    for column in columns
                )

                cursor.execute(
                    query,
                    values + values[3:11]
                )

        connection.commit()

        print("\n===== GLUE JOB HISTORY =====")

        print(report[[
            "job_name",
            "worker_type",
            "number_of_workers",
            "execution_time_seconds",
            "job_status"
        ]].to_string(index=False))

        print("\nMySQL update successful!")
        print("Glue history report exported!")

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()

print("\nGlue collection completed!")
