
import pandas as pd
import numpy as np

from pathlib import Path

BASE = Path("data/processed")

print("\n===== DATAOPTIMA RECOMMENDATION ENGINE =====")

# Load integrated savings report

report = pd.read_csv(
    BASE / "integrated_savings_report.csv"
)

required_columns = [
    "service",
    "optimization_strategy",
    "scenario",
    "potential_monthly_savings",
    "potential_annual_savings",
    "data_source",
    "status",
    "notes"
]

missing = set(required_columns) - set(report.columns)

if missing:
    raise RuntimeError(f"Missing columns: {missing}")

if report.empty:
    raise RuntimeError("Integrated report is empty.")

report["potential_annual_savings"] = pd.to_numeric(
    report["potential_annual_savings"],
    errors="raise"
)

if not np.isfinite(
    report["potential_annual_savings"]
).all():
    raise RuntimeError("Invalid savings values.")


# ======================================
# 1. FINANCIAL PRIORITY
# ======================================

def calculate_priority(savings):

    if savings <= 0:
        return "NO SAVINGS"

    elif savings >= 10000:
        return "CRITICAL"

    elif savings >= 1000:
        return "HIGH"

    elif savings >= 100:
        return "MEDIUM"

    else:
        return "LOW"


report["priority"] = report[
    "potential_annual_savings"
].apply(calculate_priority)


# ======================================
# 2. IMPLEMENTATION RISK
# ======================================

risk_mapping = {
    "Safe Duplicate Optimization": "HIGH",
    "Format Optimization": "MEDIUM",
    "Lifecycle Optimization": "MEDIUM",
    "ETL Cost Optimization": "HIGH"
}

report["implementation_risk"] = report[
    "optimization_strategy"
].map(risk_mapping).fillna("UNKNOWN")


# ======================================
# 3. RECOMMENDED BUSINESS ACTION
# ======================================

def recommend_action(row):

    if row["potential_annual_savings"] <= 0:

        return "KEEP CURRENT CONFIGURATION"

    strategy = row["optimization_strategy"]

    if strategy == "Safe Duplicate Optimization":

        return (
            "Revalidate dependencies and retention "
            "policies. Obtain approval before deletion."
        )

    elif strategy == "Format Optimization":

        return (
            "Validate compression on representative "
            "data and evaluate conversion costs."
        )

    elif strategy == "Lifecycle Optimization":

        return (
            "Verify object access frequency, retrieval "
            "charges and minimum storage duration."
        )

    elif strategy == "ETL Cost Optimization":

        return (
            "Benchmark proposed workers and execution "
            "class. Verify compatibility and SLA."
        )

    return "MANUAL REVIEW REQUIRED"


report["recommended_action"] = report.apply(
    recommend_action,
    axis=1
)


# ======================================
# 4. EVIDENCE CLASSIFICATION
# ======================================

evidence_mapping = {
    "AWS_METADATA_AND_LOCAL_POLICIES":
        "COLLECTED_METADATA_WITH_LOCAL_POLICIES",

    "LOCAL_BENCHMARK_EXTRAPOLATION":
        "BENCHMARK_BASED_ESTIMATE",

    "SIMULATED":
        "SIMULATED_ESTIMATE"
}

report["evidence_type"] = report[
    "data_source"
].map(evidence_mapping).fillna("UNVERIFIED")


# ======================================
# 5. SAFETY AND APPROVAL STATUS
# ======================================

report["execution_allowed"] = False

report["approval_status"] = np.where(
    report["potential_annual_savings"] > 0,
    "PENDING_REVIEW",
    "NOT_APPLICABLE"
)


# ======================================
# 6. RANK RECOMMENDATIONS
# ======================================

priority_order = {
    "CRITICAL": 1,
    "HIGH": 2,
    "MEDIUM": 3,
    "LOW": 4,
    "NO SAVINGS": 5
}

report["priority_order"] = report[
    "priority"
].map(priority_order)

# Rank within comparable strategy groups,
# not across unrelated workload scenarios.

report = report.sort_values(
    [
        "optimization_strategy",
        "priority_order",
        "potential_annual_savings"
    ],
    ascending=[True, True, False]
).reset_index(drop=True)

report["strategy_rank"] = (
    report.groupby("optimization_strategy")
    .cumcount() + 1
)

report = report.drop(columns=["priority_order"])


# ======================================
# 7. EXPORT RECOMMENDATIONS
# ======================================

report.to_csv(
    BASE / "prioritized_recommendations.csv",
    index=False
)

print("\n===== PRIORITIZED RECOMMENDATIONS =====")

print(report[[
    "service",
    "scenario",
    "potential_annual_savings",
    "priority",
    "implementation_risk",
    "approval_status"
]].round(4).to_string(index=False))


# ======================================
# 8. MANAGEMENT SUMMARY
# ======================================

print("\n===== PRIORITY SUMMARY =====")

print(report["priority"].value_counts())

print("\n===== RISK SUMMARY =====")

print(
    report["implementation_risk"].value_counts()
)

print("\n===== EVIDENCE SUMMARY =====")

print(report["evidence_type"].value_counts())

print("\nTotal recommendations:", len(report))

print(
    "Positive savings scenarios:",
    (report["potential_annual_savings"] > 0).sum()
)

print(
    "Automatically executable recommendations:",
    report["execution_allowed"].sum()
)

print("\nNo AWS resources modified.")
print("All positive savings require review.")
print("Alternative scenarios must not be added together.")
print("Recommendation report exported successfully!")
print("Recommendation engine completed!")
