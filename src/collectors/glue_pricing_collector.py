
import os
import re
import json
import boto3
import pymysql

from decimal import Decimal
from dotenv import load_dotenv

load_dotenv()

REGION = os.getenv("AWS_REGION")
PROFILE = os.getenv("AWS_PROFILE")

print("\n===== AWS GLUE PRICING COLLECTOR =====")
print("Target region:", REGION)

session = boto3.Session(profile_name=PROFILE)

pricing = session.client(
    "pricing",
    region_name="us-east-1"
)

paginator = pricing.get_paginator("get_products")

# Exact identifiers returned by AWS Pricing API

usage_mapping = {
    "ETL-DPU-Hour": "STANDARD",
    "ETL-DPU-Hour-Gen2": "STANDARD_GEN2",
    "ETL-Flex-DPU-Hour": "FLEX",
    "ETL-Flex-DPU-Hour-Gen2": "FLEX_GEN2"
}

records = {}

for page in paginator.paginate(
    ServiceCode="AWSGlue",
    Filters=[
        {
            "Type": "TERM_MATCH",
            "Field": "regionCode",
            "Value": REGION
        }
    ]
):

    for item in page["PriceList"]:

        product = json.loads(item)

        attributes = product["product"]["attributes"]

        usage_type = attributes.get("usagetype", "")

        normalized_usage = re.sub(
            r"^[A-Z0-9]+-",
            "",
            usage_type
        )

        if normalized_usage not in usage_mapping:
            continue

        execution_class = usage_mapping[normalized_usage]

        sku = product["product"]["sku"]

        terms = product.get(
            "terms", {}
        ).get("OnDemand", {})

        for term in terms.values():

            for dimension in term[
                "priceDimensions"
            ].values():

                unit = dimension.get("unit", "")

                if unit != "DPU-Hour":
                    continue

                if dimension.get("beginRange") != "0":
                    continue

                if dimension.get("endRange") != "Inf":
                    continue

                price = Decimal(
                    dimension["pricePerUnit"]["USD"]
                )

                if price <= 0:
                    continue

                if execution_class in records:

                    if records[execution_class][2] != price:

                        raise RuntimeError(
                            f"Conflicting prices for "
                            f"{execution_class}"
                        )

                records[execution_class] = (
                    REGION,
                    execution_class,
                    price,
                    "AWS_API",
                    sku
                )

# Validate all required prices

missing = set(usage_mapping.values()) - set(records)

if missing:

    raise RuntimeError(
        f"Missing Glue pricing categories: {missing}"
    )

print("\n===== VERIFIED GLUE ETL PRICING =====")

for record in records.values():

    print(
        f"{record[1]:20s} "
        f"${record[2]:.6f} per DPU-hour"
    )

# Connect to MySQL

connection = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

try:

    query = """
        INSERT INTO glue_pricing (
            region,
            execution_class,
            price_per_dpu_hour,
            price_source,
            aws_sku
        )
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            price_per_dpu_hour = %s,
            price_source = %s,
            aws_sku = %s
    """

    with connection.cursor() as cursor:

        for record in records.values():

            cursor.execute(
                query,
                record + record[2:]
            )

    connection.commit()

    print("\nPricing records collected:", len(records))
    print("MySQL update successful!")
    print("Glue pricing collection completed!")

except Exception:

    connection.rollback()
    raise

finally:

    connection.close()
