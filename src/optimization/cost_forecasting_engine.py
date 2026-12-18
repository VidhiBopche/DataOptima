
import numpy as np
import pandas as pd

from pathlib import Path
from scipy.stats import t
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

BASE = Path("data/processed")

print("\n===== DATAOPTIMA COST FORECASTING ENGINE =====")

# ======================================
# 1. LOAD HISTORICAL DATA
# ======================================

df = pd.read_csv(
    BASE / "historical_cost_data.csv",
    parse_dates=["date"]
)

df = df.sort_values("date").reset_index(drop=True)

if len(df) < 60:
    raise RuntimeError("Insufficient historical data.")

if not df["data_source"].eq("SIMULATED").all():
    raise RuntimeError("Unexpected data source.")

if df["date"].duplicated().any():
    raise RuntimeError("Duplicate dates found.")

if not df["date"].diff().dropna().eq(
    pd.Timedelta(days=1)
).all():
    raise RuntimeError("Missing historical dates.")

df["day"] = (
    df["date"] - df["date"].min()
).dt.days

columns = [
    "storage_gb",
    "glue_dpu_hours",
    "s3_daily_cost",
    "glue_daily_cost",
    "total_daily_cost"
]

if not np.isfinite(df[columns].to_numpy()).all():
    raise RuntimeError("Invalid historical values.")


# ======================================
# 2. DESCRIPTIVE STATISTICS
# ======================================

statistics = df[columns].agg([
    "mean",
    "median",
    "std",
    "min",
    "max"
]).T

statistics.to_csv(
    BASE / "cost_statistical_summary.csv"
)

print("\n===== DESCRIPTIVE STATISTICS =====")

print(statistics.round(2))


# ======================================
# 3. CORRELATION ANALYSIS
# ======================================

correlation = df[columns].corr()

correlation.to_csv(
    BASE / "cost_correlation_report.csv"
)

print("\n===== CORRELATION MATRIX =====")

print(correlation.round(3))


# ======================================
# 4. CHRONOLOGICAL TRAIN-TEST SPLIT
# ======================================

split = int(len(df) * 0.80)

train = df.iloc[:split].copy()
test = df.iloc[split:].copy()

X_train = train[["day"]]
y_train = train["total_daily_cost"]

X_test = test[["day"]]
y_test = test["total_daily_cost"]

print("\nTraining records:", len(train))
print("Testing records:", len(test))


# ======================================
# 5. DETECT TRAINING ANOMALIES
# ======================================

initial_model = LinearRegression()

initial_model.fit(X_train, y_train)

train_residuals = (
    y_train - initial_model.predict(X_train)
)

residual_mean = train_residuals.mean()

residual_std = train_residuals.std(ddof=1)

if residual_std <= 0:
    raise RuntimeError("Invalid residual deviation.")

train_zscores = (
    train_residuals - residual_mean
) / residual_std

clean_train = train.loc[
    train_zscores.abs() <= 3
].copy()

print(
    "Training anomalies excluded:",
    len(train) - len(clean_train)
)


# ======================================
# 6. TRAIN LINEAR REGRESSION
# ======================================

model = LinearRegression()

model.fit(
    clean_train[["day"]],
    clean_train["total_daily_cost"]
)

test_predictions = model.predict(X_test)

mae = mean_absolute_error(
    y_test,
    test_predictions
)

rmse = np.sqrt(
    mean_squared_error(
        y_test,
        test_predictions
    )
)

r2 = r2_score(
    y_test,
    test_predictions
)

# Compare against a simple baseline

baseline_predictions = np.full(
    len(test),
    y_train.iloc[-1]
)

baseline_mae = mean_absolute_error(
    y_test,
    baseline_predictions
)

print("\n===== MODEL PERFORMANCE =====")

print(f"MAE: ${mae:.4f}")
print(f"RMSE: ${rmse:.4f}")
print(f"R2 Score: {r2:.4f}")
print(f"Baseline MAE: ${baseline_mae:.4f}")

pd.DataFrame([{
    "model": "Linear Regression",
    "training_records": len(clean_train),
    "testing_records": len(test),
    "mae": mae,
    "rmse": rmse,
    "r2_score": r2,
    "baseline_mae": baseline_mae,
    "data_source": "SIMULATED"
}]).to_csv(
    BASE / "forecast_model_metrics.csv",
    index=False
)

test["predicted_daily_cost"] = test_predictions

test.to_csv(
    BASE / "forecast_test_results.csv",
    index=False
)


# ======================================
# 7. HISTORICAL ANOMALY DETECTION
# ======================================

df["predicted_daily_cost"] = model.predict(
    df[["day"]]
)

df["residual"] = (
    df["total_daily_cost"]
    - df["predicted_daily_cost"]
)

clean_residuals = (
    clean_train["total_daily_cost"]
    - model.predict(clean_train[["day"]])
)

clean_std = clean_residuals.std(ddof=1)

if clean_std <= 0:
    raise RuntimeError("Invalid model deviation.")

df["z_score"] = (
    df["residual"] - clean_residuals.mean()
) / clean_std

df["is_anomaly"] = df["z_score"].abs() > 3

df["anomaly_type"] = np.select(
    [
        df["z_score"] > 3,
        df["z_score"] < -3
    ],
    [
        "UNUSUAL_COST_SPIKE",
        "UNUSUAL_COST_DROP"
    ],
    default="NORMAL"
)

df.to_csv(
    BASE / "cost_anomaly_analysis.csv",
    index=False
)

anomalies = df[df["is_anomaly"]].copy()

anomalies.to_csv(
    BASE / "cost_anomaly_report.csv",
    index=False
)

print("\n===== DETECTED COST ANOMALIES =====")

print(anomalies[[
    "date",
    "total_daily_cost",
    "predicted_daily_cost",
    "z_score",
    "anomaly_type"
]].round(2).to_string(index=False))

print("\nTotal detected anomalies:", len(anomalies))

# Validate against deliberately injected anomalies

actual = df["injected_anomaly"].astype(str).str.lower().eq(
    "true"
)

detected = df["is_anomaly"]

tp = int((actual & detected).sum())
fp = int((~actual & detected).sum())
fn = int((actual & ~detected).sum())

print("Injected anomalies detected:", tp)
print("False positives:", fp)
print("Missed injected anomalies:", fn)


# ======================================
# 8. REFIT MODEL FOR FUTURE FORECAST
# ======================================

clean_history = df.loc[
    ~df["is_anomaly"]
].copy()

final_model = LinearRegression()

final_model.fit(
    clean_history[["day"]],
    clean_history["total_daily_cost"]
)

last_day = int(df["day"].max())

future_days = np.arange(
    last_day + 1,
    last_day + 181
)

future = pd.DataFrame({
    "day": future_days
})

future["date"] = pd.date_range(
    start=df["date"].max() + pd.Timedelta(days=1),
    periods=180,
    freq="D"
)

future["predicted_daily_cost"] = (
    final_model.predict(future[["day"]])
)


# ======================================
# 9. 95% DAILY PREDICTION INTERVAL
# ======================================

x = clean_history["day"].to_numpy()

y = clean_history["total_daily_cost"].to_numpy()

n = len(x)

fitted = final_model.predict(
    clean_history[["day"]]
)

residual_error = np.sqrt(
    np.sum((y - fitted) ** 2) / (n - 2)
)

x_mean = x.mean()

sxx = np.sum((x - x_mean) ** 2)

t_value = t.ppf(0.975, df=n - 2)

margin = (
    t_value
    * residual_error
    * np.sqrt(
        1
        + 1 / n
        + (future_days - x_mean) ** 2 / sxx
    )
)

future["lower_95"] = (
    future["predicted_daily_cost"] - margin
)

future["upper_95"] = (
    future["predicted_daily_cost"] + margin
)

future["data_source"] = "SIMULATED_FORECAST"

future["currency"] = "USD"

future.to_csv(
    BASE / "future_cost_forecast.csv",
    index=False
)


# ======================================
# 10. FINANCIAL PROJECTIONS
# ======================================

summary = []

for horizon in [30, 90, 180]:

    predicted_cost = future.iloc[:horizon][
        "predicted_daily_cost"
    ].sum()

    summary.append({
        "forecast_days": horizon,
        "projected_total_cost": predicted_cost,
        "average_daily_cost": predicted_cost / horizon,
        "data_source": "SIMULATED_FORECAST",
        "currency": "USD"
    })

summary = pd.DataFrame(summary)

summary.to_csv(
    BASE / "forecast_financial_summary.csv",
    index=False
)

print("\n===== FUTURE AWS COST FORECAST =====")

print(summary.round(2).to_string(index=False))

print("\n===== COST GROWTH TREND =====")

print(
    "Estimated daily cost trend:",
    f"${final_model.coef_[0]:.4f} per day"
)

print(
    "Next day predicted cost:",
    f"${future.iloc[0]['predicted_daily_cost']:.2f}"
)

print(
    "Day 180 predicted cost:",
    f"${future.iloc[-1]['predicted_daily_cost']:.2f}"
)

print("\nForecast records:", len(future))
print("Data source: SIMULATED")
print("Forecast reports exported successfully!")
print("Statistical forecasting engine completed!")

