
import os
import pandas as pd
import pymysql

from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

report_path = Path(
    "data/processed/format_savings_report.csv"
)

if not report_path.is_file():
    raise FileNotFoundError(report_path)

df = pd.read_csv(report_path)

if df.empty:
    raise RuntimeError("Savings report is empty.")

if not df["integrity_status"].eq("PASSED").all():
    raise RuntimeError("Data integrity validation failed.")

if df.duplicated(
    ["scenario", "region", "format"]
).any():
    raise RuntimeError("Duplicate report records.")

connection = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

query = """
INSERT INTO format_optimization_savings (
    scenario,
    region,
    file_format,
    original_gb,
    optimized_gb,
    reduction_percentage,
    price_per_gb,
    original_monthly_cost,
    optimized_monthly_cost,
    monthly_savings,
    annual_savings,
    integrity_status,
    estimate_type
)
VALUES (
    %s, %s, %s, %s, %s, %s, %s,
    %s, %s, %s, %s, %s, %s
)
ON DUPLICATE KEY UPDATE
    original_gb = %s,
    optimized_gb = %s,
    reduction_percentage = %s,
    price_per_gb = %s,
    original_monthly_cost = %s,
    optimized_monthly_cost = %s,
    monthly_savings = %s,
    annual_savings = %s,
    integrity_status = %s,
    estimate_type = %s
"""

columns = [
    "scenario",
    "region",
    "format",
    "original_gb",
    "optimized_gb",
    "storage_reduction_percentage",
    "price_per_gb",
    "original_monthly_cost",
    "optimized_monthly_cost",
    "monthly_savings",
    "annual_savings",
    "integrity_status",
    "estimate_type"
]

try:

    with connection.cursor() as cursor:

        for record in df[columns].itertuples(
            index=False,
            name=None
        ):
            cursor.execute(
                query,
                record + record[3:]
            )

    connection.commit()

    print("\n===== DATAOPTIMA MYSQL INTEGRATION =====")
    print("Records processed:", len(df))
    print("MySQL update successful!")
    print("Format savings integration completed!")

except Exception:

    connection.rollback()
    raise

finally:

    connection.close()
