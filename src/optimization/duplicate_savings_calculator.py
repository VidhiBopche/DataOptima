
import os
import pandas as pd
import pymysql

from decimal import Decimal
from dotenv import load_dotenv

load_dotenv()

bucket = os.environ["S3_BUCKET"]
region = os.environ["AWS_REGION"]

report_path = "data/processed/duplicate_report.csv"

print("\n===== DATAOPTIMA DUPLICATE SAVINGS ENGINE =====")
print("Bucket:", bucket)
print("Region:", region)

# Read duplicate detection report
if not os.path.exists(report_path):
    raise RuntimeError("Duplicate report not found.")

df = pd.read_csv(report_path)

if df.empty:
    print("No duplicate files found.")
    raise SystemExit

# Validate report
if not df["bucket_name"].eq(bucket).all():
    raise RuntimeError("Bucket mismatch in duplicate report.")

if not df["region"].eq(region).all():
    raise RuntimeError("Region mismatch in duplicate report.")

if not df["storage_class"].eq("STANDARD").all():
    raise RuntimeError("Only Standard storage is supported.")

if df["object_key"].duplicated().any():
    raise RuntimeError("Duplicate object records found.")

# Connect to MySQL
conn = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

pricing_query = """
SELECT price_per_gb
FROM s3_pricing
WHERE region = %s
AND storage_class = 'STANDARD'
AND price_source = 'AWS_API'
"""

insert_query = """
INSERT INTO s3_duplicate_savings (
    bucket_name,
    region,
    content_hash,
    total_copies,
    redundant_copies,
    redundant_bytes,
    monthly_savings,
    annual_savings,
    recommendation_status
)
VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
ON DUPLICATE KEY UPDATE
    region = %s,
    total_copies = %s,
    redundant_copies = %s,
    redundant_bytes = %s,
    monthly_savings = %s,
    annual_savings = %s,
    recommendation_status = 'REVIEW_REQUIRED',
    updated_at = CURRENT_TIMESTAMP
"""

records = []

try:

    with conn.cursor() as cursor:

        # Retrieve verified storage pricing
        cursor.execute(pricing_query, (region,))
        result = cursor.fetchone()

        if result is None:
            raise RuntimeError(
                "Verified storage price not found."
            )

        storage_rate = Decimal(str(result[0]))

        print(
            f"Standard storage rate: "
            f"${storage_rate} per GB/month"
        )

        # Calculate savings for each duplicate group
        for (size, content_hash), group in df.groupby(
            ["size_bytes", "content_hash"]
        ):

            total_copies = len(group)

            if total_copies < 2:
                continue

            redundant_copies = total_copies - 1

            redundant_bytes = (
                redundant_copies * int(size)
            )

            redundant_gb = (
                Decimal(redundant_bytes) /
                Decimal(1024**3)
            )

            monthly_savings = (
                redundant_gb * storage_rate
            )

            annual_savings = monthly_savings * 12

            record = (
                bucket,
                region,
                content_hash,
                total_copies,
                redundant_copies,
                redundant_bytes,
                monthly_savings,
                annual_savings,
                "REVIEW_REQUIRED"
            )

            cursor.execute(
                insert_query,
                record + record[1:2] + record[3:8]
            )

            records.append({
                "bucket_name": bucket,
                "region": region,
                "content_hash": content_hash,
                "total_copies": total_copies,
                "redundant_copies": redundant_copies,
                "redundant_bytes": redundant_bytes,
                "monthly_savings": monthly_savings,
                "annual_savings": annual_savings,
                "recommendation_status": "REVIEW_REQUIRED"
            })

    conn.commit()

except Exception:

    conn.rollback()
    raise

finally:

    conn.close()

if not records:
    print("No valid duplicate groups found.")
    raise SystemExit

# Generate savings report
report = pd.DataFrame(records)

total_bytes = report["redundant_bytes"].sum()

total_monthly = report["monthly_savings"].sum()

total_annual = report["annual_savings"].sum()

print("\n===== DUPLICATE SAVINGS REPORT =====")

print("Duplicate groups:", len(report))

print(
    "Potential redundant copies:",
    report["redundant_copies"].sum()
)

print(
    f"Potential redundant storage: "
    f"{total_bytes / 1024**2:.4f} MiB"
)

print(
    f"Potential monthly savings: "
    f"${total_monthly:.8f}"
)

print(
    f"Potential annual savings: "
    f"${total_annual:.8f}"
)

print("Recommendation status: REVIEW_REQUIRED")

# Export CSV
os.makedirs("data/processed", exist_ok=True)

report.to_csv(
    "data/processed/duplicate_savings_report.csv",
    index=False
)

print("\nMySQL update successful!")
print("Savings report exported successfully!")
print("No S3 objects were deleted.")
print("Duplicate savings analysis completed!")


