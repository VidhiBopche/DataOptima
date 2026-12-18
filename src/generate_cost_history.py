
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

print("\n===== DATAOPTIMA COST HISTORY GENERATOR =====")

# Fetch previously collected AWS pricing

connection = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

try:

    storage_pricing = pd.read_sql("""
        SELECT price_per_gb
        FROM s3_pricing
        WHERE region = %s
        AND storage_class = 'STANDARD'
        AND price_source = 'AWS_API'
    """, connection, params=(REGION,))

    glue_pricing = pd.read_sql("""
        SELECT price_per_dpu_hour
        FROM glue_pricing
        WHERE region = %s
        AND execution_class = 'STANDARD'
        AND price_source = 'AWS_API'
    """, connection, params=(REGION,))

finally:

    connection.close()

if len(storage_pricing) != 1:
    raise RuntimeError("Verified S3 pricing unavailable.")

if len(glue_pricing) != 1:
    raise RuntimeError("Verified Glue pricing unavailable.")

s3_price = float(
    storage_pricing["price_per_gb"].iloc[0]
)

glue_price = float(
    glue_pricing["price_per_dpu_hour"].iloc[0]
)

if not np.isfinite([s3_price, glue_price]).all():
    raise RuntimeError("Invalid AWS pricing.")

if s3_price <= 0 or glue_price <= 0:
    raise RuntimeError("AWS pricing must be positive.")

print("Region:", REGION)
print("S3 price per GB/month:", s3_price)
print("Glue price per DPU-hour:", glue_price)

# Simulation configuration

DAYS = 180

INITIAL_STORAGE_GB = 10000

DAILY_STORAGE_GROWTH_GB = 45

INITIAL_DPU_HOURS = 60

DAILY_DPU_GROWTH = 0.25

today = datetime.now(timezone.utc).date()

records = []

# Generate historical cost data

for day in range(DAYS):

    date = today - timedelta(days=DAYS - day)

    storage_gb = max(
        0,
        INITIAL_STORAGE_GB
        + day * DAILY_STORAGE_GROWTH_GB
        + rng.normal(0, 100)
    )

    dpu_hours = max(
        0,
        INITIAL_DPU_HOURS
        + day * DAILY_DPU_GROWTH
        + rng.normal(0, 5)
    )

    # Simulate unusual ETL consumption

    injected_anomaly = day in [45, 95, 150]

    if injected_anomaly:

        dpu_hours *= 2.5

    # Approximate daily storage cost

    storage_cost = (
        storage_gb * s3_price / 30
    )

    # Daily ETL processing cost

    glue_cost = dpu_hours * glue_price

    total_cost = storage_cost + glue_cost

    records.append({
        "date": date,
        "region": REGION,
        "storage_gb": storage_gb,
        "glue_dpu_hours": dpu_hours,
        "s3_daily_cost": storage_cost,
        "glue_daily_cost": glue_cost,
        "total_daily_cost": total_cost,
        "injected_anomaly": injected_anomaly,
        "data_source": "SIMULATED",
        "currency": "USD"
    })

# Create DataFrame

history = pd.DataFrame(records)

# Validate data

assert len(history) == DAYS

assert not history["date"].duplicated().any()

assert not history.isnull().any().any()

assert history["total_daily_cost"].ge(0).all()

assert history["injected_anomaly"].sum() == 3

assert np.allclose(
    history["total_daily_cost"],
    history["s3_daily_cost"]
    + history["glue_daily_cost"]
)

# Export daily historical cost data

BASE = Path("data/processed")

BASE.mkdir(
    parents=True,
    exist_ok=True
)

history.to_csv(
    BASE / "historical_cost_data.csv",
    index=False
)

# Generate monthly summary

history["month"] = pd.to_datetime(
    history["date"]
).dt.to_period("M").astype(str)

monthly = history.groupby("month").agg(
    observed_days=("date", "count"),
    avg_storage_gb=("storage_gb", "mean"),
    total_dpu_hours=("glue_dpu_hours", "sum"),
    s3_cost=("s3_daily_cost", "sum"),
    glue_cost=("glue_daily_cost", "sum"),
    total_cost=("total_daily_cost", "sum")
).reset_index()

monthly["data_source"] = "SIMULATED"

monthly["currency"] = "USD"

monthly.to_csv(
    BASE / "monthly_cost_history.csv",
    index=False
)

# Display summary

print("\n===== MONTHLY COST HISTORY =====")

print(monthly.round(2).to_string(index=False))

print("\n===== STATISTICAL SUMMARY =====")

print(
    history[[
        "storage_gb",
        "glue_dpu_hours",
        "s3_daily_cost",
        "glue_daily_cost",
        "total_daily_cost"
    ]].describe().round(2)
)

print("\n===== DATA GENERATION SUMMARY =====")

print("Total historical records:", len(history))

print("Start date:", history["date"].min())

print("End date:", history["date"].max())

print(
    "Average daily cost:",
    f"${history['total_daily_cost'].mean():.2f}"
)

print(
    "Total simulated historical cost:",
    f"${history['total_daily_cost'].sum():.2f}"
)

print(
    "Injected cost anomalies:",
    history["injected_anomaly"].sum()
)

print("\nData source: SIMULATED")
print("Data validation: PASSED")
print("Historical cost reports exported successfully!")
print("Cost history generation completed!")
