"""
Layer 3 — Sales forecasting for the Smart Retail Intelligence Platform.

Pulls order + order_item data straight from the PostgreSQL database built
in Layer 1 (customers, products, orders, order_items), builds a daily
revenue series, aggregates to weekly/monthly granularity, fits Holt-Winters
(triple exponential smoothing) models to capture trend + yearly seasonality,
and writes forecast CSVs + a chart (actual vs forecast).

Usage: python3 forecast_sales_db.py [output_dir]
  output_dir defaults to the current directory.

Requires: pandas, sqlalchemy, psycopg2-binary, statsmodels, matplotlib, numpy
"""
import sys
import warnings
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sqlalchemy import create_engine
from statsmodels.tsa.holtwinters import ExponentialSmoothing

warnings.filterwarnings("ignore")

output_dir = sys.argv[1] if len(sys.argv) > 1 else "."

# ---------- 1. Pull data from PostgreSQL ----------
# Same connection used by load_to_postgres.py / check_tables.py
engine = create_engine("postgresql://ayeshaferdausdrishty@localhost:5432/ayeshaferdausdrishty")

query = """
    SELECT o.order_date, oi.quantity, oi.unit_price
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.order_id
"""
merged = pd.read_sql(query, engine, parse_dates=["order_date"])
merged["revenue"] = merged["quantity"] * merged["unit_price"]

# ---------- 2. Build a clean daily revenue series ----------
daily = merged.groupby("order_date")["revenue"].sum().sort_index()
full_idx = pd.date_range(daily.index.min(), daily.index.max(), freq="D")
daily = daily.reindex(full_idx, fill_value=0.0)
daily.index.name = "date"

# Drop the current, still-partial month so it doesn't distort the fit
monthly_full = daily.resample("MS").sum()
last_month_start = daily.index.max().replace(day=1)
if daily.index.max() < (last_month_start + pd.offsets.MonthEnd(0)):
    monthly = monthly_full.iloc[:-1]
else:
    monthly = monthly_full

weekly_full = daily.resample("W-MON").sum()
last_week_day_count = daily.resample("W-MON").count().iloc[-1]
weekly = weekly_full.iloc[:-1] if last_week_day_count < 7 else weekly_full

print(f"Daily series: {daily.index.min().date()} to {daily.index.max().date()} ({len(daily)} days)")
print(f"Monthly points used for fitting: {len(monthly)}")

# ---------- 3. Monthly forecast (Holt-Winters, yearly seasonality) ----------
HORIZON_MONTHS = 6
monthly_model = ExponentialSmoothing(
    monthly, trend="add", seasonal="add", seasonal_periods=12,
    initialization_method="estimated",
).fit(optimized=True)

monthly_forecast = monthly_model.forecast(HORIZON_MONTHS)
monthly_forecast.index = pd.date_range(
    monthly.index[-1] + pd.offsets.MonthBegin(1), periods=HORIZON_MONTHS, freq="MS"
)

resid = monthly_model.resid
rmse = float(np.sqrt(np.mean(resid**2)))
ci_band = 1.96 * rmse

monthly_out = pd.DataFrame({
    "date": list(monthly.index) + list(monthly_forecast.index),
    "revenue": list(monthly.values) + list(monthly_forecast.values),
    "type": ["actual"] * len(monthly) + ["forecast"] * len(monthly_forecast),
})
monthly_out["lower_95"] = np.where(monthly_out["type"] == "forecast", monthly_out["revenue"] - ci_band, np.nan)
monthly_out["upper_95"] = np.where(monthly_out["type"] == "forecast", monthly_out["revenue"] + ci_band, np.nan)
monthly_out.to_csv(f"{output_dir}/forecast_monthly.csv", index=False)

# ---------- 4. Weekly forecast ----------
HORIZON_WEEKS = 8
weekly_model = ExponentialSmoothing(
    weekly, trend="add", seasonal="add", seasonal_periods=52,
    initialization_method="estimated",
).fit(optimized=True)
weekly_forecast = weekly_model.forecast(HORIZON_WEEKS)
weekly_forecast.index = pd.date_range(
    weekly.index[-1] + pd.Timedelta(weeks=1), periods=HORIZON_WEEKS, freq="W-MON"
)
weekly_out = pd.DataFrame({
    "week_start": list(weekly.index) + list(weekly_forecast.index),
    "revenue": list(weekly.values) + list(weekly_forecast.values),
    "type": ["actual"] * len(weekly) + ["forecast"] * len(weekly_forecast),
})
weekly_out.to_csv(f"{output_dir}/forecast_weekly.csv", index=False)

# ---------- 5. Chart ----------
fig, axes = plt.subplots(2, 1, figsize=(11, 9))

ax = axes[0]
ax.plot(monthly.index, monthly.values, marker="o", label="Actual (monthly)", color="#2563eb")
ax.plot(monthly_forecast.index, monthly_forecast.values, marker="o", linestyle="--",
        label=f"Forecast (next {HORIZON_MONTHS} mo)", color="#f97316")
ax.fill_between(
    monthly_forecast.index,
    monthly_forecast.values - ci_band,
    monthly_forecast.values + ci_band,
    color="#f97316", alpha=0.2, label="95% interval",
)
ax.set_title("Monthly Revenue: Actual vs Forecast (Holt-Winters, yearly seasonality)")
ax.set_ylabel("Revenue (EUR)")
ax.legend()
ax.grid(alpha=0.3)

ax2 = axes[1]
ax2.plot(weekly.index, weekly.values, label="Actual (weekly)", color="#2563eb", linewidth=1)
ax2.plot(weekly_forecast.index, weekly_forecast.values, linestyle="--",
         label=f"Forecast (next {HORIZON_WEEKS} wk)", color="#f97316")
ax2.set_title("Weekly Revenue: Actual vs Forecast")
ax2.set_ylabel("Revenue (EUR)")
ax2.legend()
ax2.grid(alpha=0.3)

fig.tight_layout()
fig.savefig(f"{output_dir}/sales_forecast.png", dpi=150)

print("\n--- Monthly forecast (next 6 months) ---")
for d, v in monthly_forecast.items():
    print(f"{d.strftime('%Y-%m')}: {v:,.2f} EUR  (±{ci_band:,.0f})")

print(f"\nModel RMSE (in-sample, monthly): {rmse:,.2f} EUR")
print("Saved: forecast_monthly.csv, forecast_weekly.csv, sales_forecast.png")
