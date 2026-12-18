

import pandas as pd
import numpy as np
from pathlib import Path

# Reproducible random data
np.random.seed(42)

# Create local data folders
base = Path(__file__).resolve().parents[1] / "data" / "sample"

folders = [
    "raw", "processed", "archive",
    "temp", "curated", "monitoring"
]

for folder in folders:
    (base / folder).mkdir(parents=True, exist_ok=True)

# Generate 10,000 sales transactions
n = 10000

sales = pd.DataFrame({
    "transaction_id": range(1, n + 1),
    "customer_id": np.random.randint(1000, 5000, n),
    "product": np.random.choice(
        ["Laptop", "Mobile", "Tablet", "Headphones"], n
    ),
    "quantity": np.random.randint(1, 6, n),
    "price": np.random.randint(500, 50000, n),
    "city": np.random.choice(
        ["Mumbai", "Pune", "Delhi", "Bangalore"], n
    ),
    "date": pd.date_range(
        start="2026-01-01", periods=n, freq="h"
    )
})

sales["total_amount"] = sales["quantity"] * sales["price"]

# 1. Raw sales data
sales.to_csv(base / "raw/sales.csv", index=False)

# 2. Application logs
logs = pd.DataFrame({
    "log_id": range(1, 5001),
    "level": np.random.choice(
        ["INFO", "WARNING", "ERROR"], 5000
    ),
    "service": np.random.choice(
        ["API", "Database", "ETL"], 5000
    )
})

logs.to_csv(base / "raw/application_logs.csv", index=False)

# 3. Processed data and intentional duplicate
sales.to_csv(
    base / "processed/sales_processed.csv", index=False
)

sales.to_csv(
    base / "processed/sales_duplicate.csv", index=False
)

# 4. Historical data
historical = sales.copy()
historical["date"] -= pd.DateOffset(years=2)

historical.to_csv(
    base / "archive/historical_sales.csv", index=False
)

# 5. Temporary ETL output
sales.head(2000).to_csv(
    base / "temp/etl_temp.csv", index=False
)

# 6. Important business report
report = sales.groupby(
    "city", as_index=False
)["total_amount"].sum()

report.to_csv(
    base / "curated/city_sales_report.csv", index=False
)

# Display generated files
total_size = 0

for file in base.rglob("*.csv"):
    size = file.stat().st_size
    total_size += size
    print(f"{file.relative_to(base)}: {size / 1024:.2f} KB")

print(f"\nTotal data: {total_size / 1024**2:.2f} MB")
print("Enterprise test data generated successfully!")
