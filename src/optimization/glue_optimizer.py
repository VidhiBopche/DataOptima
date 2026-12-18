
import os
import math
import pandas as pd
import pymysql

from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

REGION = os.getenv("AWS_REGION")

print("\n===== DATAOPTIMA GLUE OPTIMIZER =====")

connection = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

try:

    pricing = pd.read_sql("""
        SELECT execution_class,
               price_per_dpu_hour
        FROM glue_pricing
        WHERE region = %s
        AND price_source = 'AWS_API'
    """, connection, params=(REGION,))

    prices = dict(zip(
        pricing["execution_class"],
        pricing["price_per_dpu_hour"].astype(float)
    ))

    required = [
        "STANDARD",
        "STANDARD_GEN2",
        "FLEX",
        "FLEX_GEN2"
    ]

    for key in required:

        if key not in prices or prices[key] <= 0:
            raise RuntimeError(
                f"Missing or invalid pricing: {key}"
            )

    jobs = pd.read_csv(
        "data/processed/glue_execution_costs.csv"
    )

    if jobs.empty:
        raise RuntimeError("No execution history found.")

    if not jobs["data_source"].eq("SIMULATED").all():
        raise RuntimeError(
            "This optimizer supports simulated data only."
        )

    if not jobs["region"].eq(REGION).all():
        raise RuntimeError("Region mismatch.")

    # Worker capacity mapping

    worker_dpus = {
        "G.1X": 1,
        "G.2X": 2
    }

    # Illustrative workload compatibility

    flex_eligible = {
        "Sales_ETL": False,
        "Customer_ETL": True,
        "Application_Logs_ETL": True,
        "Inventory_ETL": False,
        "Daily_Reporting_ETL": False
    }

    results = []
    recommendations = []

    for job_name, group in jobs.groupby("job_name"):

        if (
            group["number_of_workers"].nunique() != 1
            or group["worker_type"].nunique() != 1
        ):
            raise RuntimeError(
                f"Mixed worker configurations: {job_name}"
            )

        if len(group) != 30:
            raise RuntimeError(
                f"Incomplete monthly history: {job_name}"
            )

        workers = int(
            group["number_of_workers"].iloc[0]
        )

        worker_type = group["worker_type"].iloc[0]

        dpu_per_worker = worker_dpus[worker_type]

        total_seconds = float(
            group["execution_time_seconds"].sum()
        )

        current_cost = (
            workers
            * dpu_per_worker
            * total_seconds
            / 3600
            * prices["STANDARD"]
        )

        # Hypothetical 25% worker reduction

        reduced_workers = max(
            2,
            math.ceil(workers * 0.75)
        )

        scenarios = [
            (
                "CURRENT_CONFIGURATION",
                workers,
                "STANDARD",
                1.0
            ),
            (
                "WORKER_OPTIMIZATION",
                reduced_workers,
                "STANDARD",
                1.15
            ),
            (
                "VERSION_UPGRADE",
                workers,
                "STANDARD_GEN2",
                1.0
            ),
            (
                "WORKER_AND_VERSION",
                reduced_workers,
                "STANDARD_GEN2",
                1.15
            )
        ]

        if flex_eligible.get(job_name, False):

            scenarios.extend([
                (
                    "FLEX_EXECUTION",
                    workers,
                    "FLEX",
                    1.25
                ),
                (
                    "FLEX_GEN2",
                    workers,
                    "FLEX_GEN2",
                    1.25
                ),
                (
                    "COMBINED_OPTIMIZATION",
                    reduced_workers,
                    "FLEX_GEN2",
                    1.15 * 1.25
                )
            ])

        job_results = []

        for strategy, target_workers, execution_class, multiplier in scenarios:

            estimated_seconds = (
                total_seconds * multiplier
            )

            estimated_cost = (
                target_workers
                * dpu_per_worker
                * estimated_seconds
                / 3600
                * prices[execution_class]
            )

            monthly_savings = (
                current_cost - estimated_cost
            )

            savings_percentage = (
                monthly_savings / current_cost * 100
                if current_cost > 0 else 0
            )

            record = {
                "job_name": job_name,
                "region": REGION,
                "strategy": strategy,
                "worker_type": worker_type,
                "current_workers": workers,
                "recommended_workers": target_workers,
                "execution_class": execution_class,
                "duration_multiplier": multiplier,
                "current_monthly_cost": current_cost,
                "estimated_monthly_cost": estimated_cost,
                "potential_monthly_savings": monthly_savings,
                "potential_annual_savings":
                    monthly_savings * 12,
                "savings_percentage": savings_percentage,
                "data_source": "SIMULATED",
                "approval_status": "PENDING"
            }

            results.append(record)
            job_results.append(record)

        # Select lowest-cost modeled scenario

        best = min(
            job_results,
            key=lambda x: x["estimated_monthly_cost"]
        )

        recommendation = (
            f"Evaluate {best['strategy']} with "
            f"{best['recommended_workers']} workers "
            f"and {best['execution_class']} pricing. "
            "Performance and compatibility testing required."
        )

        recommendations.append({
            **best,
            "recommendation": recommendation
        })

    # Save recommendations to MySQL

    query = """
        INSERT INTO glue_cost_recommendations (
            job_name,
            region,
            current_workers,
            recommended_workers,
            current_monthly_cost,
            estimated_monthly_cost,
            potential_monthly_savings,
            potential_annual_savings,
            recommendation,
            data_source,
            approval_status
        )
        VALUES (
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s
        )
        ON DUPLICATE KEY UPDATE
            current_workers = %s,
            recommended_workers = %s,
            current_monthly_cost = %s,
            estimated_monthly_cost = %s,
            potential_monthly_savings = %s,
            potential_annual_savings = %s,
            recommendation = %s,
            approval_status = %s
    """

    with connection.cursor() as cursor:

        for row in recommendations:

            values = (
                row["job_name"],
                row["region"],
                row["current_workers"],
                row["recommended_workers"],
                row["current_monthly_cost"],
                row["estimated_monthly_cost"],
                row["potential_monthly_savings"],
                row["potential_annual_savings"],
                row["recommendation"],
                row["data_source"],
                row["approval_status"]
            )

            cursor.execute(
                query,
                values + values[2:9] + values[10:11]
            )

    connection.commit()

    print("\nMySQL update successful!")

except Exception:

    connection.rollback()
    raise

finally:

    connection.close()

# Export optimization reports

report = pd.DataFrame(results)
best_report = pd.DataFrame(recommendations)

Path("data/processed").mkdir(
    parents=True,
    exist_ok=True
)

report.to_csv(
    "data/processed/glue_optimization_scenarios.csv",
    index=False
)

best_report.to_csv(
    "data/processed/glue_optimization_report.csv",
    index=False
)

print("\n===== BEST OPTIMIZATION SCENARIOS =====")

print(best_report[[
    "job_name",
    "strategy",
    "current_workers",
    "recommended_workers",
    "current_monthly_cost",
    "estimated_monthly_cost",
    "savings_percentage"
]].round(2).to_string(index=False))

current = best_report["current_monthly_cost"].sum()

optimized = best_report["estimated_monthly_cost"].sum()

savings = current - optimized

print("\n===== FINANCIAL SUMMARY =====")

print(f"Current monthly cost: ${current:.2f}")
print(f"Optimized monthly cost: ${optimized:.2f}")
print(f"Potential monthly savings: ${savings:.2f}")
print(f"Potential annual savings: ${savings * 12:.2f}")

if current > 0:
    print(
        f"Potential cost reduction: "
        f"{savings / current * 100:.2f}%"
    )

print("\nData source: SIMULATED")
print("All recommendations require validation.")
print("No AWS Glue jobs modified.")
print("Optimization reports exported!")
print("Glue optimization completed!")
