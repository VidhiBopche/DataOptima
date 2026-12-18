
import os
import gzip
import hashlib
import pandas as pd
import pymysql

from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# File paths
source = Path("data/sample/raw/sales.csv")

gzip_path = Path(
    "data/processed/format_optimization/sales.csv.gz"
)

parquet_path = Path(
    "data/processed/format_optimization/sales.parquet"
)

# Validate files
for path in [source, gzip_path, parquet_path]:
    if not path.is_file():
        raise FileNotFoundError(path)

print("\n===== DATAOPTIMA FORMAT SAVINGS ENGINE =====")

# -----------------------------------
# 1. DATA INTEGRITY VALIDATION
# -----------------------------------

print("\nValidating data integrity...")

csv_df = pd.read_csv(
    source,
    parse_dates=["date"]
)

gzip_df = pd.read_csv(
    gzip_path,
    compression="gzip",
    parse_dates=["date"]
)

parquet_df = pd.read_parquet(parquet_path)

# Compare original and decompressed bytes
with open(source, "rb") as f:
    csv_hash = hashlib.sha256(f.read()).hexdigest()

with gzip.open(gzip_path, "rb") as f:
    gzip_hash = hashlib.sha256(f.read()).hexdigest()

if csv_hash != gzip_hash:
    raise RuntimeError("GZIP integrity check failed!")

# Compare all rows and columns
pd.testing.assert_frame_equal(
    csv_df,
    gzip_df,
    check_dtype=False
)

pd.testing.assert_frame_equal(
    csv_df,
    parquet_df,
    check_dtype=False,
    check_exact=True
)

print("CSV records:", len(csv_df))
print("GZIP records:", len(gzip_df))
print("Parquet records:", len(parquet_df))

print("GZIP SHA-256 validation: PASSED")
print("GZIP data validation: PASSED")
print("Parquet data validation: PASSED")

# -----------------------------------
# 2. FETCH AWS PRICING FROM MYSQL
# -----------------------------------

region = os.getenv("AWS_REGION")

connection = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

try:
    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT price_per_gb
            FROM s3_pricing
            WHERE region = %s
            AND storage_class = 'STANDARD'
            AND price_source = 'AWS_API'
        """, (region,))

        result = cursor.fetchone()

        if result is None:
            raise RuntimeError(
                "Verified AWS pricing unavailable."
            )

        price_per_gb = float(result[0])

finally:
    connection.close()

print("\nAWS region:", region)
print("S3 Standard price:", price_per_gb)

# -----------------------------------
# 3. CALCULATE FINANCIAL SAVINGS
# -----------------------------------

csv_size = source.stat().st_size

formats = {
    "CSV": csv_size,
    "GZIP": gzip_path.stat().st_size,
    "PARQUET": parquet_path.stat().st_size
}

records = []

# Hypothetical original dataset sizes
scenarios = {
    "Actual dataset": csv_size / (1024 ** 3),
    "100 GB": 100,
    "1 TB": 1024,
    "10 TB": 10240,
    "100 TB": 102400
}

for scenario, original_gb in scenarios.items():

    original_cost = original_gb * price_per_gb

    for file_format, size in formats.items():

        size_ratio = size / csv_size

        optimized_gb = original_gb * size_ratio

        optimized_cost = (
            optimized_gb * price_per_gb
        )

        monthly_savings = (
            original_cost - optimized_cost
        )

        records.append({
            "scenario": scenario,
            "region": region,
            "format": file_format,
            "original_gb": original_gb,
            "optimized_gb": optimized_gb,
            "storage_reduction_percentage":
                (1 - size_ratio) * 100,
            "price_per_gb": price_per_gb,
            "original_monthly_cost": original_cost,
            "optimized_monthly_cost": optimized_cost,
            "monthly_savings": monthly_savings,
            "annual_savings": monthly_savings * 12,
            "integrity_status": "PASSED",
            "estimate_type": "GROSS_STORAGE_ONLY"
        })

report = pd.DataFrame(records)

print("\n===== FINANCIAL SAVINGS REPORT =====")

print(
    report[[
        "scenario",
        "format",
        "storage_reduction_percentage",
        "monthly_savings",
        "annual_savings"
    ]].round(8).to_string(index=False)
)

report.to_csv(
    "data/processed/format_savings_report.csv",
    index=False
)

print("\nFinancial savings report exported!")
print("Data integrity verified successfully!")
print("No AWS objects modified.")
print("Format savings analysis completed!")
