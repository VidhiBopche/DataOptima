
import os
import json
import re
import boto3
import pymysql

from decimal import Decimal
from datetime import datetime
from dotenv import load_dotenv
from src.utils.aws_region import detect_bucket_region

load_dotenv()

bucket = os.environ["S3_BUCKET"]
region = detect_bucket_region(bucket)

print("Bucket:", bucket)
print("Detected region:", region)

session = boto3.Session(
    profile_name=os.getenv("AWS_PROFILE")
)

pricing = session.client(
    "pricing",
    region_name="us-east-1"
)

# Region-independent request identifiers
usage_types = {
    "Requests-Tier1",
    "Requests-Tier2",
    "Requests-SIA-Tier1",
    "Requests-SIA-Tier2",
    "Requests-ZIA-Tier1",
    "Requests-ZIA-Tier2",
    "Requests-GIR-Tier1",
    "Requests-GIR-Tier2",
    "Requests-INT-Tier1",
    "Requests-INT-Tier2"
}

transition_operations = {
    "S3-SIATransition",
    "S3-ZIATransition",
    "S3-INTTransition",
    "S3-GIRTransition",
    "S3-GlacierTransition",
    "S3-GDATransition"
}

records = {}

paginator = pricing.get_paginator("get_products")

print("\nFetching regional request prices...")

# EXTRACT
for page in paginator.paginate(
    ServiceCode="AmazonS3",
    Filters=[
        {
            "Type": "TERM_MATCH",
            "Field": "regionCode",
            "Value": region
        }
    ]
):

    for item in page["PriceList"]:

        product = json.loads(item)

        attributes = product["product"]["attributes"]

        usage = attributes.get("usagetype", "")
        operation = attributes.get("operation", "")
        group = attributes.get("group", "")

        # Remove only the regional prefix
        normalized_usage = re.sub(
            r"^[A-Z0-9]+-",
            "",
            usage
        )

        # Match supported request categories
        if (
            normalized_usage in usage_types
            and operation == ""
        ):
            logical_key = normalized_usage

        elif operation in transition_operations:
            logical_key = operation

        else:
            continue

        # TRANSFORM
        for term in product["terms"]["OnDemand"].values():

            for rate in term["priceDimensions"].values():

                if rate["unit"] != "Requests":
                    continue

                if rate["beginRange"] != "0":
                    continue

                if rate["endRange"] != "Inf":
                    continue

                price = Decimal(
                    rate["pricePerUnit"]["USD"]
                )

                effective_date = datetime.fromisoformat(
                    term["effectiveDate"].replace(
                        "Z", "+00:00"
                    )
                ).replace(tzinfo=None)

                rate_code = rate["rateCode"]

                record = (
                    region,
                    group,
                    operation,
                    usage,
                    price,
                    price * 1000,
                    product["product"]["sku"],
                    rate_code,
                    effective_date
                )

                # Prevent ambiguous pricing
                if logical_key in records:

                    if records[logical_key] != record:

                        print("Existing:", records[logical_key])
                        print("New:", record)

                        raise RuntimeError(
                            f"Conflicting prices: {logical_key}"
                        )

                records[logical_key] = record

                print(
                    f"{logical_key}: "
                    f"${price * 1000:.6f} per 1000"
                )

# Validate all expected categories
expected = usage_types | transition_operations

missing = expected - set(records)

if missing:
    raise RuntimeError(
        f"Missing request prices: {sorted(missing)}"
    )

# LOAD
conn = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

query = """
INSERT INTO s3_request_pricing (
    region,
    request_group,
    operation,
    usage_type,
    price_per_request,
    price_per_1000,
    aws_sku,
    rate_code,
    effective_date
)
VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
ON DUPLICATE KEY UPDATE
    price_per_request = %s,
    price_per_1000 = %s,
    effective_date = %s,
    updated_at = CURRENT_TIMESTAMP
"""

try:

    with conn.cursor() as cursor:

        for record in records.values():

            cursor.execute(
                query,
                record + (
                    record[4],
                    record[5],
                    record[8]
                )
            )

    conn.commit()

    print("\n===== REQUEST PRICING ETL =====")
    print("Region:", region)
    print("Prices loaded:", len(records))
    print("MySQL update successful!")

except Exception:

    conn.rollback()
    raise

finally:

    conn.close()
