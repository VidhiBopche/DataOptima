

import os
import hashlib
import boto3
import pymysql
from dotenv import load_dotenv

load_dotenv()

# EXTRACT: Connect to AWS S3
session = boto3.Session(
    profile_name=os.getenv("AWS_PROFILE"),
    region_name=os.getenv("AWS_REGION")
)

s3 = session.client("s3")
bucket = os.environ["S3_BUCKET"]

# Connect to MySQL
conn = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

cursor = conn.cursor()

query = """
INSERT INTO s3_objects (
    bucket_name,
    object_key,
    object_hash,
    size_bytes,
    storage_class,
    last_modified
)
VALUES (%s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    size_bytes = %s,
    storage_class = %s,
    last_modified = %s,
    collected_at = CURRENT_TIMESTAMP
"""

paginator = s3.get_paginator("list_objects_v2")

count = 0
total_size = 0

try:
    for page in paginator.paginate(Bucket=bucket):

        for obj in page.get("Contents", []):

            key = obj["Key"]
            size = obj["Size"]

            # Ignore S3 folder markers
            if key.endswith("/") and size == 0:
                continue

            # TRANSFORM: Extract metadata
            storage = obj.get("StorageClass", "STANDARD")

            modified = obj["LastModified"].replace(
                tzinfo=None
            )

            # Generate unique object identifier
            object_hash = hashlib.sha256(
                f"{bucket}/{key}".encode()
            ).digest()

            # LOAD: Insert or update MySQL
            cursor.execute(query, (
                bucket,
                key,
                object_hash,
                size,
                storage,
                modified,
                size,
                storage,
                modified
            ))

            count += 1
            total_size += size

            print(f"Collected: {key}")

    conn.commit()

    print("\n--- Collection Summary ---")
    print(f"Total files: {count}")
    print(f"Total storage: {total_size / 1024**2:.2f} MB")
    print("Metadata saved successfully!")

except Exception as e:
    conn.rollback()
    print("Error:", e)

finally:
    cursor.close()
    conn.close()
