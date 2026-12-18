
import os
import pandas as pd
import pymysql
from dotenv import load_dotenv

load_dotenv()

# Connect to MySQL
conn = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

# Extract metadata and verified pricing
query = """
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

try:
    with conn.cursor(pymysql.cursors.DictCursor) as cursor:
        cursor.execute(query, (
            os.environ["AWS_REGION"],
            os.environ["S3_BUCKET"]
        ))
        df = pd.DataFrame(cursor.fetchall())
finally:
    conn.close()

if df.empty:
    print("No S3 objects found.")
    raise SystemExit

# Data transformation
df["price_per_gb"] = pd.to_numeric(df["price_per_gb"])
df["size_mb"] = df["size_bytes"] / 1024**2
df["size_gb"] = df["size_bytes"] / 1024**3

df["folder"] = df["object_key"].str.split("/").str[0]

# Minimum billable size for applicable classes
minimum_size_classes = [
    "STANDARD_IA",
    "ONEZONE_IA",
    "GLACIER_IR"
]

df["billable_bytes"] = df["size_bytes"]

mask = df["storage_class"].isin(minimum_size_classes)

df.loc[mask, "billable_bytes"] = (
    df.loc[mask, "size_bytes"].clip(lower=128 * 1024)
)

# Calculate costs
df["monthly_cost"] = (
    df["billable_bytes"] / 1024**3
    * df["price_per_gb"]
)

df["annual_cost"] = df["monthly_cost"] * 12

# Overall summary
print("\n===== DATAOPTIMA COST REPORT =====")

print(f"Total files: {len(df)}")
print(f"Total storage: {df['size_mb'].sum():.2f} MB")

print(
    f"Estimated monthly cost: "
    f"${df['monthly_cost'].sum(min_count=1):.8f}"
)

print(
    f"Estimated annual cost: "
    f"${df['annual_cost'].sum(min_count=1):.8f}"
)

# Check missing prices
missing = df[df["price_per_gb"].isna()]

print(f"Objects without verified prices: {len(missing)}")

if not missing.empty:
    print("Warning: Cost totals exclude unpriced objects.")

# Folder-wise analysis
folder_summary = df.groupby("folder").agg(
    total_files=("object_key", "count"),
    storage_mb=("size_mb", "sum"),
    monthly_cost=("monthly_cost", lambda x: x.sum(min_count=1))
)

print("\n===== FOLDER-WISE COST =====")
print(folder_summary.to_string())

# Most expensive files
print("\n===== TOP 5 EXPENSIVE FILES =====")

print(
    df.dropna(subset=["monthly_cost"])
    .nlargest(5, "monthly_cost")[
        ["object_key", "size_mb", "monthly_cost"]
    ].to_string(index=False)
)

print("\nCost analysis completed successfully!")
