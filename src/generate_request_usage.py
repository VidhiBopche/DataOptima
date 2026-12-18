
import os
import numpy as np
import pandas as pd
import pymysql

from datetime import date, timedelta
from dotenv import load_dotenv

load_dotenv()

rng = np.random.default_rng(42)

bucket = os.environ["S3_BUCKET"]

# Daily request ranges
patterns = {
    "raw": {
        "get": (10000, 50000),
        "put": (5000, 20000)
    },
    "processed": {
        "get": (20000, 80000),
        "put": (1000, 5000)
    },
    "curated": {
        "get": (50000, 200000),
        "put": (100, 1000)
    },
    "archive": {
        "get": (0, 100),
        "put": (0, 10)
    },
    "temp": {
        "get": (1000, 5000),
        "put": (5000, 15000)
    }
}

records = []

# Generate 30 days of simulated usage
for day in range(1, 31):

    usage_date = date.today() - timedelta(days=day)

    for folder, pattern in patterns.items():

        gets = int(rng.integers(*pattern["get"]))
        puts = int(rng.integers(*pattern["put"]))

        lists = int(rng.integers(10, 500))
        copies = int(puts * 0.05)
        posts = int(puts * 0.02)

        records.append((
            bucket,
            folder,
            usage_date,
            "STANDARD",
            gets,
            puts,
            lists,
            copies,
            posts,
            "SIMULATED"
        ))

# Connect to MySQL
conn = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

query = """
INSERT INTO s3_request_usage (
    bucket_name,
    folder,
    usage_date,
    storage_class,
    get_requests,
    put_requests,
    list_requests,
    copy_requests,
    post_requests,
    data_source
)
VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
ON DUPLICATE KEY UPDATE
    get_requests = %s,
    put_requests = %s,
    list_requests = %s,
    copy_requests = %s,
    post_requests = %s
"""

try:

    with conn.cursor() as cursor:

        for r in records:
            cursor.execute(query, r + r[4:9])

    conn.commit()

    print("Request usage loaded successfully!")

except Exception:

    conn.rollback()
    raise

finally:

    conn.close()

# Analyze generated data
columns = [
    "bucket_name",
    "folder",
    "usage_date",
    "storage_class",
    "get_requests",
    "put_requests",
    "list_requests",
    "copy_requests",
    "post_requests",
    "data_source"
]

df = pd.DataFrame(records, columns=columns)

request_columns = [
    "get_requests",
    "put_requests",
    "list_requests",
    "copy_requests",
    "post_requests"
]

print("\n===== ENTERPRISE USAGE REPORT =====")

print("Records generated:", len(df))
print("Total days:", df["usage_date"].nunique())
print("Total folders:", df["folder"].nunique())

print("\nTotal requests by type:")
print(df[request_columns].sum())

print("\n===== FOLDER-WISE REQUESTS =====")

print(
    df.groupby("folder")[request_columns]
    .sum()
    .to_string()
)

print("\nUsage simulation completed!")
