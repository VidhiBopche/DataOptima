
import os
import hashlib
import pandas as pd
import pymysql

from decimal import Decimal
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

bucket = os.environ["S3_BUCKET"]
region = os.environ["AWS_REGION"]

report_path = "data/processed/duplicate_report.csv"

print("\n===== DATAOPTIMA SAFESAVINGS ENGINE =====")
print("Bucket:", bucket)
print("Region:", region)

if not os.path.exists(report_path):
    raise RuntimeError("Duplicate report not found.")

duplicates = pd.read_csv(report_path)

if duplicates.empty:
    print("No duplicate files available for analysis.")
    raise SystemExit

if not duplicates["bucket_name"].eq(bucket).all():
    raise RuntimeError("Bucket mismatch.")

if not duplicates["region"].eq(region).all():
    raise RuntimeError("Region mismatch.")

if not duplicates["storage_class"].eq("STANDARD").all():
    raise RuntimeError("Only Standard storage is supported.")

if duplicates["object_key"].duplicated().any():
    raise RuntimeError("Duplicate object records found.")

conn = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

records = []

now = datetime.now(timezone.utc).replace(tzinfo=None)

try:

    with conn.cursor(pymysql.cursors.DictCursor) as cursor:

        # Extract verified storage pricing
        cursor.execute("""
            SELECT price_per_gb
            FROM s3_pricing
            WHERE region = %s
            AND storage_class = 'STANDARD'
            AND price_source = 'AWS_API'
        """, (region,))

        price = cursor.fetchone()

        if price is None:
            raise RuntimeError("Verified pricing unavailable.")

        storage_rate = Decimal(str(price["price_per_gb"]))

        # Extract object metadata
        cursor.execute("""
            SELECT object_key, size_bytes,
                   storage_class, last_modified
            FROM s3_objects
            WHERE bucket_name = %s
        """, (bucket,))

        metadata = {
            row["object_key"]: row
            for row in cursor.fetchall()
        }

        # Extract retention policies
        cursor.execute("""
            SELECT *
            FROM s3_retention_policies
            WHERE bucket_name = %s
        """, (bucket,))

        policies = {
            row["folder"]: row
            for row in cursor.fetchall()
        }

        # Extract active dependencies
        cursor.execute("""
            SELECT object_key,
                   COUNT(*) AS active_dependencies
            FROM s3_object_dependencies
            WHERE bucket_name = %s
            AND is_active = TRUE
            GROUP BY object_key
        """, (bucket,))

        dependencies = {
            row["object_key"]: row["active_dependencies"]
            for row in cursor.fetchall()
        }

        # Extract dependency review coverage
        cursor.execute("""
            SELECT object_key
            FROM s3_dependency_coverage
            WHERE bucket_name = %s
            AND review_completed = TRUE
            AND reviewed_at IS NOT NULL
        """, (bucket,))

        reviewed_objects = {
            row["object_key"]
            for row in cursor.fetchall()
        }

        # Evaluate duplicate files
        for row in duplicates.itertuples(index=False):

            key = row.object_key
            folder = key.split("/")[0]

            obj = metadata.get(key)
            policy = policies.get(folder)

            dependency_count = dependencies.get(key, 0)

            age_days = None
            retention_days = None

            potential_savings = (
                Decimal(int(row.size_bytes))
                / Decimal(1024**3)
                * storage_rate
            )

            if obj and obj["last_modified"]:
                age_days = (
                    now - obj["last_modified"]
                ).days

            if policy:
                retention_days = policy["retention_days"]

            # Apply safety rules
            if obj is None:

                decision = "REVIEW_REQUIRED"
                reason = "Object metadata missing."

            elif (
                obj["size_bytes"] != row.size_bytes
                or obj["storage_class"] != row.storage_class
            ):

                decision = "REVIEW_REQUIRED"
                reason = "Object metadata changed. Rescan required."

            elif dependency_count > 0:

                decision = "PROTECTED"
                reason = "Active business dependency detected."

            elif policy is None:

                decision = "REVIEW_REQUIRED"
                reason = "Retention policy unavailable."

            elif policy["business_critical"]:

                decision = "PROTECTED"
                reason = "Business-critical data."

            elif not policy["deletion_allowed"]:

                decision = "PROTECTED"
                reason = "Deletion prohibited by policy."

            elif age_days is None or age_days < 0:

                decision = "REVIEW_REQUIRED"
                reason = "Invalid or missing object age."

            elif age_days < retention_days:

                decision = "RETENTION_LOCKED"
                reason = (
                    f"Minimum retention period of "
                    f"{retention_days} days not completed."
                )

            elif key not in reviewed_objects:

                decision = "REVIEW_REQUIRED"
                reason = "Dependency review not completed."

            else:

                decision = "ELIGIBLE_FOR_APPROVAL"
                reason = "Configured safety checks passed."

            records.append({
                "bucket_name": bucket,
                "region": region,
                "object_key": key,
                "content_hash": row.content_hash,
                "size_bytes": int(row.size_bytes),
                "age_days": age_days,
                "retention_days": retention_days,
                "active_dependencies": dependency_count,
                "decision": decision,
                "reason": reason,
                "potential_monthly_savings": potential_savings,
                "eligible_monthly_savings": Decimal("0"),
                "eligible_annual_savings": Decimal("0")
            })

        report = pd.DataFrame(records)

        # Preserve at least one copy in every duplicate group
        for _, group in report.groupby("content_hash"):

            eligible = group[
                group["decision"] == "ELIGIBLE_FOR_APPROVAL"
            ]

            if len(eligible) == len(group):

                keep_index = group.sort_values(
                    "object_key"
                ).index[0]

                report.at[keep_index, "decision"] = (
                    "KEEP_REFERENCE"
                )

                report.at[keep_index, "reason"] = (
                    "Preserve at least one content copy."
                )

        # Calculate eligible savings
        for index, row in report.iterrows():

            if row["decision"] == "ELIGIBLE_FOR_APPROVAL":

                savings = row["potential_monthly_savings"]

                report.at[
                    index, "eligible_monthly_savings"
                ] = savings

                report.at[
                    index, "eligible_annual_savings"
                ] = savings * 12

        # Store recommendations in MySQL
        query = """
        INSERT INTO s3_safe_recommendations (
            bucket_name,
            region,
            object_key,
            object_hash,
            content_hash,
            size_bytes,
            age_days,
            retention_days,
            active_dependencies,
            decision,
            reason,
            potential_monthly_savings,
            eligible_monthly_savings,
            eligible_annual_savings,
            approval_status
        )
        VALUES (
            %s,%s,%s,%s,%s,
            %s,%s,%s,%s,%s,
            %s,%s,%s,%s,%s
        )
        ON DUPLICATE KEY UPDATE
            region = %s,
            content_hash = %s,
            size_bytes = %s,
            age_days = %s,
            retention_days = %s,
            active_dependencies = %s,
            decision = %s,
            reason = %s,
            potential_monthly_savings = %s,
            eligible_monthly_savings = %s,
            eligible_annual_savings = %s,
            approval_status = 'PENDING',
            updated_at = CURRENT_TIMESTAMP
        """

        for row in report.to_dict("records"):

            object_hash = hashlib.sha256(
                f"{bucket}/{row['object_key']}".encode()
            ).digest()

            age = (
                None if pd.isna(row["age_days"])
                else int(row["age_days"])
            )

            retention = (
                None if pd.isna(row["retention_days"])
                else int(row["retention_days"])
            )

            values = (
                bucket,
                region,
                row["object_key"],
                object_hash,
                row["content_hash"],
                row["size_bytes"],
                age,
                retention,
                row["active_dependencies"],
                row["decision"],
                row["reason"],
                row["potential_monthly_savings"],
                row["eligible_monthly_savings"],
                row["eligible_annual_savings"],
                "PENDING"
            )

            cursor.execute(
                query,
                values + (values[1],) + values[4:14]
            )

    conn.commit()

except Exception:

    conn.rollback()
    raise

finally:

    conn.close()

# Display recommendations
print("\n===== SAFESAVINGS RECOMMENDATIONS =====")

print(report[[
    "object_key",
    "age_days",
    "retention_days",
    "active_dependencies",
    "decision"
]].to_string(index=False))

print("\n===== DECISION SUMMARY =====")
print(report["decision"].value_counts().to_string())

monthly = report["eligible_monthly_savings"].sum()
annual = report["eligible_annual_savings"].sum()

print("\n===== ELIGIBLE SAVINGS =====")
print(f"Monthly savings: ${monthly:.8f}")
print(f"Annual savings: ${annual:.8f}")

os.makedirs("data/processed", exist_ok=True)

report.to_csv(
    "data/processed/safe_savings_report.csv",
    index=False
)

print("\nMySQL update successful!")
print("SafeSavings report exported successfully!")
print("No S3 objects were deleted.")
print("SafeSavings analysis completed!")
