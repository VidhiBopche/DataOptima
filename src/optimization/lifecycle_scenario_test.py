
import pandas as pd
from pathlib import Path

# Simulated enterprise scenarios
scenarios = [
    {
        "scenario": "Frequently accessed sales data",
        "age_days": 120,
        "size_gb": 100,
        "monthly_gets": 50000,
        "business_critical": False,
        "active_dependencies": 0
    },
    {
        "scenario": "Inactive historical reports",
        "age_days": 60,
        "size_gb": 500,
        "monthly_gets": 500,
        "business_critical": False,
        "active_dependencies": 0
    },
    {
        "scenario": "Rarely accessed historical logs",
        "age_days": 180,
        "size_gb": 1024,
        "monthly_gets": 20,
        "business_critical": False,
        "active_dependencies": 0
    },
    {
        "scenario": "Critical financial records",
        "age_days": 365,
        "size_gb": 500,
        "monthly_gets": 10,
        "business_critical": True,
        "active_dependencies": 0
    },
    {
        "scenario": "Active ETL dataset",
        "age_days": 180,
        "size_gb": 200,
        "monthly_gets": 50,
        "business_critical": False,
        "active_dependencies": 1
    },
    {
        "scenario": "Recently uploaded data",
        "age_days": 5,
        "size_gb": 100,
        "monthly_gets": 10,
        "business_critical": False,
        "active_dependencies": 0
    }
]

# Previously collected AWS regional pricing
prices = {
    "STANDARD": 0.023,
    "STANDARD_IA": 0.0125,
    "GLACIER_IR": 0.004
}

expected = [
    "STANDARD",
    "STANDARD_IA",
    "GLACIER_IR",
    "STANDARD",
    "STANDARD",
    "STANDARD"
]

results = []

for index, row in enumerate(scenarios):

    recommended = "STANDARD"

    if row["business_critical"]:
        reason = "Business-critical data"

    elif row["active_dependencies"] > 0:
        reason = "Active application dependency"

    elif row["age_days"] < 30:
        reason = "Recently uploaded data"

    elif (
        row["age_days"] >= 90
        and row["monthly_gets"] <= 100
    ):
        recommended = "GLACIER_IR"
        reason = "Rarely accessed data"

    elif (
        row["age_days"] >= 30
        and row["monthly_gets"] <= 1000
    ):
        recommended = "STANDARD_IA"
        reason = "Infrequently accessed data"

    else:
        reason = "Frequently accessed data"

    current_cost = (
        row["size_gb"] * prices["STANDARD"]
    )

    optimized_cost = (
        row["size_gb"] * prices[recommended]
    )

    monthly_savings = current_cost - optimized_cost

    status = (
        "PASSED"
        if recommended == expected[index]
        else "FAILED"
    )

    results.append({
        **row,
        "current_class": "STANDARD",
        "recommended_class": recommended,
        "current_monthly_cost": current_cost,
        "optimized_monthly_cost": optimized_cost,
        "gross_monthly_savings": monthly_savings,
        "gross_annual_savings": monthly_savings * 12,
        "reason": reason,
        "test_status": status,
        "data_source": "SIMULATED"
    })

report = pd.DataFrame(results)

print("\n===== DATAOPTIMA LIFECYCLE SCENARIO TEST =====")

print(report[[
    "scenario",
    "recommended_class",
    "gross_monthly_savings",
    "gross_annual_savings",
    "test_status"
]].round(2).to_string(index=False))

passed = report["test_status"].eq("PASSED").sum()

print("\nTests passed:", passed, "/", len(report))

print(
    "Gross monthly potential savings:",
    f"${report['gross_monthly_savings'].sum():.2f}"
)

print(
    "Gross annual potential savings:",
    f"${report['gross_annual_savings'].sum():.2f}"
)

Path("data/processed").mkdir(
    parents=True,
    exist_ok=True
)

report.to_csv(
    "data/processed/lifecycle_scenario_report.csv",
    index=False
)

assert passed == len(report), "Scenario test failed"

print("\nAll scenario checks passed!")
print("Scenario report exported!")
print("No AWS objects modified.")
