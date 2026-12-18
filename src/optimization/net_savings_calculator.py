
import os
import re
import pandas as pd
import pymysql

from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

REGION = os.getenv("AWS_REGION")

source = Path(
    "data/processed/lifecycle_scenario_report.csv"
)

if not source.is_file():
    raise FileNotFoundError(source)

df = pd.read_csv(source)

if not df["test_status"].eq("PASSED").all():
    raise RuntimeError("Scenario validation failed.")

print("\n===== DATAOPTIMA NET SAVINGS CALCULATOR =====")

# 1. Fetch verified request pricing

connection = pymysql.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT", "3306")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database=os.getenv("DB_NAME")
)

try:

    with connection.cursor() as cursor:

        cursor.execute("""
            SELECT usage_type,
                   operation,
                   price_per_request
            FROM s3_request_pricing
            WHERE region = %s
        """, (REGION,))

        pricing = cursor.fetchall()

finally:

    connection.close()

request_rates = {}
transition_rates = {}

for usage, operation, price in pricing:

    normalized = re.sub(
        r"^[A-Z0-9]+-", "", usage
    )

    if operation == "":
        request_rates[normalized] = float(price)

    elif operation in [
        "S3-SIATransition",
        "S3-GIRTransition"
    ]:
        transition_rates[operation] = float(price)

required_requests = [
    "Requests-Tier2",
    "Requests-SIA-Tier2",
    "Requests-GIR-Tier2"
]

for key in required_requests:

    if key not in request_rates:
        raise RuntimeError(
            f"Missing request price: {key}"
        )

for key in [
    "S3-SIATransition",
    "S3-GIRTransition"
]:

    if key not in transition_rates:
        raise RuntimeError(
            f"Missing transition price: {key}"
        )

# 2. Define illustrative retrieval rates
# These rates are assumptions, not API-verified.

retrieval_rates = {
    "STANDARD": 0.0,
    "STANDARD_IA": 0.01,
    "GLACIER_IR": 0.03
}

get_rates = {
    "STANDARD":
        request_rates["Requests-Tier2"],

    "STANDARD_IA":
        request_rates["Requests-SIA-Tier2"],

    "GLACIER_IR":
        request_rates["Requests-GIR-Tier2"]
}

migration_rates = {
    "STANDARD": 0.0,

    "STANDARD_IA":
        transition_rates["S3-SIATransition"],

    "GLACIER_IR":
        transition_rates["S3-GIRTransition"]
}

results = []

# 3. Calculate scenario net savings

for _, row in df.iterrows():

    target = row["recommended_class"]
    size_gb = float(row["size_gb"])
    monthly_gets = int(row["monthly_gets"])

    # Simulated object count:
    # Average object size assumed to be 100 MiB.

    object_count = max(
        1,
        int(-(-size_gb * 1024 // 100))
    )

    # Assumed monthly retrieval volume

    if target == "STANDARD_IA":
        retrieval_fraction = 0.05

    elif target == "GLACIER_IR":
        retrieval_fraction = 0.01

    else:
        retrieval_fraction = 0.0

    retrieved_gb = (
        size_gb * retrieval_fraction
    )

    transition_cost = (
        object_count * migration_rates[target]
    )

    monthly_retrieval_cost = (
        retrieved_gb * retrieval_rates[target]
    )

    additional_get_cost = (
        monthly_gets *
        (
            get_rates[target] -
            get_rates["STANDARD"]
        )
    )

    gross_annual = float(
        row["gross_annual_savings"]
    )

    annual_retrieval_cost = (
        monthly_retrieval_cost * 12
    )

    annual_additional_get_cost = (
        additional_get_cost * 12
    )

    annual_net = (
        gross_annual
        - transition_cost
        - annual_retrieval_cost
        - annual_additional_get_cost
    )

    recurring_monthly_savings = (
        float(row["gross_monthly_savings"])
        - monthly_retrieval_cost
        - additional_get_cost
    )

    payback_months = (
        transition_cost /
        recurring_monthly_savings
        if recurring_monthly_savings > 0
        else None
    )

    if target == "STANDARD":

        decision = "KEEP_CURRENT"

    elif annual_net > 0:

        decision = "REVIEW_FOR_MIGRATION"

    else:

        decision = "NOT_COST_EFFECTIVE"

    results.append({
        "scenario": row["scenario"],
        "region": REGION,
        "current_class": "STANDARD",
        "recommended_class": target,
        "size_gb": size_gb,
        "estimated_object_count": object_count,
        "monthly_gets": monthly_gets,
        "monthly_retrieved_gb": retrieved_gb,
        "gross_annual_savings": gross_annual,
        "transition_cost": transition_cost,
        "annual_retrieval_cost":
            annual_retrieval_cost,
        "annual_additional_get_cost":
            annual_additional_get_cost,
        "annual_net_savings": annual_net,
        "payback_months": payback_months,
        "decision": decision,
        "data_source": "SIMULATED",
        "retrieval_price_source": "ILLUSTRATIVE",
        "assumed_holding_months": 12
    })

report = pd.DataFrame(results)

print("\n===== NET SAVINGS REPORT =====")

print(report[[
    "scenario",
    "recommended_class",
    "gross_annual_savings",
    "transition_cost",
    "annual_retrieval_cost",
    "annual_additional_get_cost",
    "annual_net_savings",
    "decision"
]].round(4).to_string(index=False))

print("\n===== FINANCIAL SUMMARY =====")

print(
    "Gross annual savings:",
    f"${report['gross_annual_savings'].sum():.2f}"
)

print(
    "Total transition costs:",
    f"${report['transition_cost'].sum():.2f}"
)

print(
    "Annual retrieval costs:",
    f"${report['annual_retrieval_cost'].sum():.2f}"
)

print(
    "Annual additional GET costs:",
    f"${report['annual_additional_get_cost'].sum():.2f}"
)

print(
    "Estimated annual net savings:",
    f"${report['annual_net_savings'].sum():.2f}"
)

report.to_csv(
    "data/processed/net_savings_report.csv",
    index=False
)

print("\nNet savings report exported!")
print("All recommendations require manual review.")
print("No AWS objects modified.")
print("Net savings analysis completed!")
