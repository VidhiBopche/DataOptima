
import os
import hashlib
import pandas as pd
import pymysql

from pathlib import Path
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv

load_dotenv()

BUCKET = os.getenv("S3_BUCKET")
REGION = os.getenv("AWS_REGION")

connection = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

print("\n===== DATAOPTIMA LIFECYCLE OPTIMIZER =====")

try:

    # 1. Fetch S3 object metadata

    objects = pd.read_sql("""
        SELECT object_key,
               size_bytes,
               storage_class,
               last_modified
        FROM s3_objects
        WHERE bucket_name = %s
    """, connection, params=(BUCKET,))

    # 2. Fetch verified AWS pricing

    pricing = pd.read_sql("""
        SELECT storage_class, price_per_gb
        FROM s3_pricing
        WHERE region = %s
        AND price_source = 'AWS_API'
    """, connection, params=(REGION,))

    prices = dict(zip(
        pricing["storage_class"],
        pricing["price_per_gb"].astype(float)
    ))

    # 3. Fetch retention policies

    policies = pd.read_sql("""
        SELECT folder,
               retention_days,
               business_critical
        FROM s3_retention_policies
        WHERE bucket_name = %s
    """, connection, params=(BUCKET,))

    # 4. Fetch active dependencies

    dependencies = pd.read_sql("""
        SELECT object_key,
               COUNT(*) AS active_dependencies
        FROM s3_object_dependencies
        WHERE bucket_name = %s
        AND is_active = TRUE
        GROUP BY object_key
    """, connection, params=(BUCKET,))

    # 5. Fetch simulated request usage

    end_date = datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=30)

    usage = pd.read_sql("""
        SELECT folder,
               SUM(get_requests) AS folder_gets,
               COUNT(DISTINCT usage_date) AS usage_days
        FROM s3_request_usage
        WHERE bucket_name = %s
        AND data_source = 'SIMULATED'
        AND storage_class = 'STANDARD'
        AND usage_date >= %s
        AND usage_date < %s
        GROUP BY folder
    """, connection, params=(
        BUCKET, start_date, end_date
    ))

    if objects.empty:
        raise RuntimeError("No S3 objects found.")

    # 6. Combine datasets

    objects["folder"] = (
        objects["object_key"]
        .str.split("/")
        .str[0]
    )

    df = objects.merge(
        policies,
        on="folder",
        how="left",
        validate="many_to_one"
    )

    df = df.merge(
        dependencies,
        on="object_key",
        how="left",
        validate="many_to_one"
    )

    df = df.merge(
        usage,
        on="folder",
        how="left",
        validate="many_to_one"
    )

    df["active_dependencies"] = (
        df["active_dependencies"]
        .fillna(0)
        .astype(int)
    )

    now = datetime.now(timezone.utc)

    df["last_modified"] = pd.to_datetime(
        df["last_modified"],
        utc=True
    )

    df["age_days"] = (
        now - df["last_modified"]
    ).dt.days

    results = []

    # 7. Lifecycle recommendation rules

    for _, row in df.iterrows():

        current = row["storage_class"]
        recommended = current

        size = int(row["size_bytes"])

        age = (
            int(row["age_days"])
            if pd.notna(row["age_days"])
            else None
        )

        gets = (
            int(row["folder_gets"])
            if pd.notna(row["folder_gets"])
            else None
        )

        decision = "KEEP_CURRENT"
        reason = "No optimization identified"

        if current != "STANDARD":

            decision = "REVIEW_REQUIRED"
            reason = "Non-Standard class not modeled"

        elif pd.isna(row["business_critical"]):

            decision = "REVIEW_REQUIRED"
            reason = "Missing business policy"

        elif bool(row["business_critical"]):

            reason = "Business-critical data"

        elif row["active_dependencies"] > 0:

            reason = "Active application dependency"

        elif age is None or age < 0:

            decision = "REVIEW_REQUIRED"
            reason = "Invalid object age"

        elif size < 128 * 1024:

            reason = "Object smaller than 128 KiB"

        elif age < 30:

            reason = "Object younger than 30 days"

        elif gets is None or row["usage_days"] != 30:

            decision = "REVIEW_REQUIRED"
            reason = "Incomplete access history"

        elif age >= 90 and gets <= 100:

            recommended = "GLACIER_IR"
            decision = "CANDIDATE_REVIEW"
            reason = "Low simulated folder access"

        elif age >= 30 and gets <= 1000:

            recommended = "STANDARD_IA"
            decision = "CANDIDATE_REVIEW"
            reason = "Infrequent simulated folder access"

        else:

            reason = "High simulated folder access"

        # 8. Calculate gross storage savings

        current_price = prices.get(current)
        target_price = prices.get(recommended)

        current_cost = None
        target_cost = None
        gross_savings = None

        if current == "STANDARD" and current_price is not None:

            current_cost = (
                size / (1024 ** 3)
            ) * current_price

            if target_price is not None:

                billable_size = size

                if recommended in [
                    "STANDARD_IA",
                    "GLACIER_IR"
                ]:
                    billable_size = max(
                        size, 128 * 1024
                    )

                target_cost = (
                    billable_size / (1024 ** 3)
                ) * target_price

                gross_savings = (
                    current_cost - target_cost
                )

                if gross_savings <= 0:
                    recommended = current
                    target_cost = current_cost
                    gross_savings = 0.0

                    if decision == "CANDIDATE_REVIEW":
                        decision = "KEEP_CURRENT"
                        reason = "No gross storage savings"

            else:
                decision = "REVIEW_REQUIRED"
                reason = "Target pricing unavailable"
                recommended = current
                target_cost = current_cost
                gross_savings = 0.0

        else:
            decision = "REVIEW_REQUIRED"
            reason = "Current cost not modeled"

        results.append({
            "bucket_name": BUCKET,
            "object_key": row["object_key"],
            "object_hash": hashlib.sha256(
                f"{BUCKET}/{row['object_key']}".encode()
            ).digest(),
            "region": REGION,
            "size_bytes": size,
            "age_days": age,
            "monthly_get_requests": None,
            "access_data_source": "SIMULATED_FOLDER",
            "current_storage_class": current,
            "recommended_storage_class": recommended,
            "current_monthly_cost": current_cost,
            "recommended_monthly_cost": target_cost,
            "gross_monthly_savings": gross_savings,
            "transition_cost": None,
            "estimated_retrieval_cost": None,
            "estimated_annual_net_savings": None,
            "decision": decision,
            "reason": reason,
            "approval_status": "PENDING"
        })

    # 9. Save recommendations to MySQL

    query = """
    INSERT INTO s3_lifecycle_recommendations (
        bucket_name,
        object_key,
        object_hash,
        region,
        size_bytes,
        age_days,
        monthly_get_requests,
        access_data_source,
        current_storage_class,
        recommended_storage_class,
        current_monthly_cost,
        recommended_monthly_cost,
        gross_monthly_savings,
        transition_cost,
        estimated_retrieval_cost,
        estimated_annual_net_savings,
        decision,
        reason,
        approval_status
    )
    VALUES (
        %s, %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s
    )
    ON DUPLICATE KEY UPDATE
        region = %s,
        size_bytes = %s,
        age_days = %s,
        monthly_get_requests = %s,
        access_data_source = %s,
        current_storage_class = %s,
        recommended_storage_class = %s,
        current_monthly_cost = %s,
        recommended_monthly_cost = %s,
        gross_monthly_savings = %s,
        transition_cost = %s,
        estimated_retrieval_cost = %s,
        estimated_annual_net_savings = %s,
        decision = %s,
        reason = %s,
        approval_status = %s
    """

    with connection.cursor() as cursor:

        for result in results:

            values = tuple(result.values())

            cursor.execute(
                query,
                values + values[3:]
            )

    connection.commit()

    # 10. Export lifecycle report

    report = pd.DataFrame(results)

    report["object_hash"] = (
        report["object_hash"]
        .apply(lambda value: value.hex())
    )

    Path("data/processed").mkdir(
        parents=True,
        exist_ok=True
    )

    report.to_csv(
        "data/processed/lifecycle_report.csv",
        index=False
    )

    print("\nBucket:", BUCKET)
    print("Region:", REGION)
    print("Objects evaluated:", len(report))

    print("\n===== LIFECYCLE RECOMMENDATIONS =====")

    print(report[[
        "object_key",
        "age_days",
        "current_storage_class",
        "recommended_storage_class",
        "decision",
        "reason"
    ]].to_string(index=False))

    print("\n===== DECISION SUMMARY =====")
    print(report["decision"].value_counts())

    print(
        "\nGross monthly potential savings:",
        f"${report['gross_monthly_savings'].sum():.8f}"
    )

    print("\nMySQL update successful!")
    print("Lifecycle report exported!")
    print("No AWS objects modified.")
    print("Lifecycle analysis completed!")

except Exception:

    connection.rollback()
    raise

finally:

    connection.close()
