

import os
import boto3
import pymysql
from dotenv import load_dotenv

load_dotenv()

# Test AWS S3 connection
try:
    session = boto3.Session(
        profile_name=os.getenv("AWS_PROFILE"),
        region_name=os.getenv("AWS_REGION")
    )

    s3 = session.client("s3")
    bucket = os.getenv("S3_BUCKET")

    s3.list_objects_v2(Bucket=bucket, MaxKeys=1)

    print("AWS S3 connection successful!")
    print("Bucket:", bucket)

except Exception as e:
    print("AWS connection failed:", e)


# Test MySQL connection
try:
    conn = pymysql.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME")
    )

    print("MySQL connection successful!")
    conn.close()

except Exception as e:
    print("MySQL connection failed:", e)
