
import os
import re
import pandas as pd
import pymysql

from datetime import date, timedelta
from dotenv import load_dotenv

load_dotenv()

region = os.environ["AWS_REGION"]
bucket = os.environ["S3_BUCKET"]

end_date = date.today()
start_date = end_date - timedelta(days=30)

conn = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

storage_query = """
SELECT
    o.object_key,
    o.size_bytes,
    o.storage_class,
    p.price_per_gb
FROM s3_objects o
LEFT JOIN s3_pricing p
    ON o.storage_class = p.storage_class
    AND p.region = %s
    AND p.price_source = 'AWS_API'
WHERE o.bucket_name = %s
"""

usage_query = """
SELECT
    folder,
    storage_class,
    SUM(get_requests) AS get_requests,
    SUM(put_requests) AS put_requests,
    SUM(list_requests) AS list_requests,
    SUM(copy_requests) AS copy_requests,
    SUM(post_requests) AS post_requests,
    COUNT(DISTINCT usage_date) AS usage_days
FROM s3_request_usage
WHERE bucket_name = %s
AND data_source = 'SIMULATED'
AND usage_date >= %s
AND usage_date < %s
GROUP BY folder, storage_class
"""

pricing_query = """
SELECT usage_type, price_per_request
FROM s3_request_pricing
WHERE region = %s
AND operation = ''
"""

try:
    with conn.cursor(pymysql.cursors.DictCursor) as cursor:

        cursor.execute(storage_query, (region, bucket))
        storage = pd.DataFrame(cursor.fetchall())

        cursor.execute(
            usage_query,
            (bucket, start_date, end_date)
        )
        usage = pd.DataFrame(cursor.fetchall())

        cursor.execute(pricing_query, (region,))
        pricing = pd.DataFrame(cursor.fetchall())

finally:
    conn.close()

# Validate extracted data
if storage.empty or usage.empty or pricing.empty:
    raise RuntimeError("Required data is missing.")

if storage["price_per_gb"].isna().any():
    raise RuntimeError("Unverified storage prices found.")

if not storage["storage_class"].eq("STANDARD").all():
    raise RuntimeError("Non-Standard storage requires additional cost rules.")

if not usage["storage_class"].eq("STANDARD").all():
    raise RuntimeError("Non-Standard request usage is not supported yet.")

# Normalize regional pricing identifiers
pricing["normalized_usage"] = pricing["usage_type"].apply(
    lambda x: re.sub(r"^[A-Z0-9]+-", "", x)
)

if pricing["normalized_usage"].duplicated().any():
    raise RuntimeError("Duplicate request pricing categories found.")

rates = dict(zip(
    pricing["normalized_usage"],
    pricing["price_per_request"].astype(float)
))

get_rate = rates["Requests-Tier2"]
write_rate = rates["Requests-Tier1"]

# Calculate storage costs
storage["size_gb"] = storage["size_bytes"] / 1024**3

storage["price_per_gb"] = (
    storage["price_per_gb"].astype(float)
)

storage["storage_cost"] = (
    storage["size_gb"] * storage["price_per_gb"]
)

storage["folder"] = (
    storage["object_key"].str.split("/").str[0]
)

storage_summary = storage.groupby(
    "folder", as_index=False
).agg(
    total_files=("object_key", "count"),
    storage_gb=("size_gb", "sum"),
    storage_cost=("storage_cost", "sum")
)

# Calculate request costs
request_columns = [
    "get_requests",
    "put_requests",
    "list_requests",
    "copy_requests",
    "post_requests"
]

for column in request_columns:
    usage[column] = usage[column].astype("int64")

usage["get_cost"] = usage["get_requests"] * get_rate
usage["put_cost"] = usage["put_requests"] * write_rate
usage["list_cost"] = usage["list_requests"] * write_rate
usage["copy_cost"] = usage["copy_requests"] * write_rate
usage["post_cost"] = usage["post_requests"] * write_rate

cost_columns = [
    "get_cost",
    "put_cost",
    "list_cost",
    "copy_cost",
    "post_cost"
]

usage["request_cost"] = usage[cost_columns].sum(axis=1)

# Combine storage and request costs
report = storage_summary.merge(
    usage,
    on="folder",
    how="outer",
    validate="one_to_one"
)

if report.isna().any().any():
    raise RuntimeError("Missing folder-level cost data.")

report["total_cost"] = (
    report["storage_cost"] + report["request_cost"]
)

total_storage = report["storage_cost"].sum()
total_requests = report["request_cost"].sum()
total_cost = report["total_cost"].sum()

report["cost_percentage"] = (
    report["total_cost"] / total_cost * 100
    if total_cost > 0 else 0
)

report = report.sort_values(
    "total_cost",
    ascending=False
)

# Display final report
print("\n===== DATAOPTIMA COMBINED COST REPORT =====")

print("Bucket:", bucket)
print("Region:", region)
print("Usage source: SIMULATED")
print("Start date:", start_date)
print("End date (exclusive):", end_date)

print(f"\nGET rate per 1000: ${get_rate * 1000:.6f}")
print(f"Write rate per 1000: ${write_rate * 1000:.6f}")

print(f"\nStorage cost: ${total_storage:.8f}")
print(f"Request cost: ${total_requests:.6f}")
print(f"Combined estimated cost: ${total_cost:.6f}")

if not usage["usage_days"].eq(30).all():
    print("\nWARNING: Some folders have fewer than 30 days of usage.")

print("\n===== FOLDER-WISE COST REPORT =====")

print(report[[
    "folder",
    "total_files",
    "storage_cost",
    "request_cost",
    "total_cost",
    "cost_percentage"
]].to_string(index=False))

# Export report
os.makedirs("data/processed", exist_ok=True)

report["region"] = region
report["bucket_name"] = bucket
report["usage_source"] = "SIMULATED"
report["start_date"] = start_date
report["end_date_exclusive"] = end_date

report.to_csv(
    "data/processed/combined_cost_report.csv",
    index=False
)

print("\nReport exported successfully!")
print("Cost analysis completed!")
