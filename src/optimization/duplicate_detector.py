
import os
import boto3
import hashlib
import pandas as pd
import pymysql

from dotenv import load_dotenv
from src.utils.aws_region import detect_bucket_region

load_dotenv()

bucket = os.environ["S3_BUCKET"]
region = detect_bucket_region(bucket)

session = boto3.Session(
    profile_name=os.getenv("AWS_PROFILE")
)

s3 = session.client("s3", region_name=region)

# Safety limits for our development environment
MAX_FILES = 20
MAX_TOTAL_BYTES = 20 * 1024**2

# Connect to MySQL
conn = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

# Extract potential duplicate candidates
query = """
SELECT
    object_key,
    size_bytes,
    storage_class
FROM s3_objects
WHERE bucket_name = %s
AND size_bytes > 0
AND size_bytes IN (
    SELECT size_bytes
    FROM s3_objects
    WHERE bucket_name = %s
    GROUP BY size_bytes
    HAVING COUNT(*) > 1
)
ORDER BY size_bytes, object_key
"""

try:
    with conn.cursor(pymysql.cursors.DictCursor) as cursor:
        cursor.execute(query, (bucket, bucket))
        candidates = pd.DataFrame(cursor.fetchall())

finally:
    conn.close()

print("\n===== DATAOPTIMA DUPLICATE DETECTOR =====")
print("Bucket:", bucket)
print("Region:", region)

if candidates.empty:
    print("No duplicate candidates found.")
    raise SystemExit

print("Potential duplicate files:", len(candidates))

# Prevent excessive S3 reads
if len(candidates) > MAX_FILES:
    raise RuntimeError("Candidate file limit exceeded.")

if candidates["size_bytes"].sum() > MAX_TOTAL_BYTES:
    raise RuntimeError("Download size limit exceeded.")

if not candidates["storage_class"].eq("STANDARD").all():
    raise RuntimeError(
        "Only Standard storage is supported in this test."
    )

# Generate SHA-256 content hash
def calculate_hash(object_key, expected_size):

    response = s3.get_object(
        Bucket=bucket,
        Key=object_key
    )

    body = response["Body"]
    sha256 = hashlib.sha256()

    try:
        if response["ContentLength"] != expected_size:
            raise RuntimeError(
                f"Object size changed: {object_key}"
            )

        for chunk in body.iter_chunks(
            chunk_size=1024 * 1024
        ):
            sha256.update(chunk)

    finally:
        body.close()

    return sha256.hexdigest()


# Verify candidate content
records = []

for row in candidates.itertuples(index=False):

    print("Analyzing:", row.object_key)

    content_hash = calculate_hash(
        row.object_key,
        row.size_bytes
    )

    records.append({
        "bucket_name": bucket,
        "region": region,
        "object_key": row.object_key,
        "size_bytes": row.size_bytes,
        "storage_class": row.storage_class,
        "content_hash": content_hash
    })

df = pd.DataFrame(records)

# Identify identical content
duplicates = df[
    df.duplicated(
        subset=["size_bytes", "content_hash"],
        keep=False
    )
].copy()

os.makedirs("data/processed", exist_ok=True)

if duplicates.empty:
    print("\nNo content duplicates found.")

    duplicates.to_csv(
        "data/processed/duplicate_report.csv",
        index=False
    )

    raise SystemExit

# Generate duplicate group summary
summary = duplicates.groupby(
    ["size_bytes", "content_hash"],
    as_index=False
).agg(
    total_copies=("object_key", "count")
)

summary["redundant_copies"] = (
    summary["total_copies"] - 1
)

summary["potential_wasted_bytes"] = (
    summary["redundant_copies"] *
    summary["size_bytes"]
)

total_wasted = summary[
    "potential_wasted_bytes"
].sum()

print("\n===== CONFIRMED CONTENT DUPLICATES =====")

for number, (_, group) in enumerate(
    duplicates.groupby(["size_bytes", "content_hash"]),
    start=1
):

    print(f"\nDuplicate Group {number}")

    for key in group["object_key"]:
        print(" -", key)

    print("Identical copies:", len(group))

print("\n===== DUPLICATE SUMMARY =====")

print("Duplicate groups:", len(summary))
print("Files in duplicate groups:", len(duplicates))

print(
    "Potential redundant copies:",
    summary["redundant_copies"].sum()
)

print(
    f"Potential redundant storage: "
    f"{total_wasted / 1024**2:.4f} MiB"
)

# Mark all duplicates for manual review
duplicates["recommendation"] = "REVIEW_REQUIRED"

duplicates.to_csv(
    "data/processed/duplicate_report.csv",
    index=False
)

summary.to_csv(
    "data/processed/duplicate_summary.csv",
    index=False
)

print("\nDuplicate reports exported successfully!")
print("No files were deleted or modified.")
print("Duplicate detection completed!")
