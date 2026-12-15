# Smart Retail Intelligence Platform

A 4-layer portfolio project simulating an end-to-end retail analytics pipeline:
synthetic data generation, a relational database, a BI dashboard, and a
Python-based sales forecasting model.

## Layers

1. **Data & Database (PostgreSQL)** — Synthetic customers, products, orders,
   and order_items data is generated and loaded into a local PostgreSQL
   database with foreign-key relationships.
   - `generate_data.py` — generates 2 years of synthetic retail data
     (300 customers, 25 products across 5 categories, seasonal order volume)
     and writes it to CSV.
   - `load_to_postgres.py` — loads the CSVs into PostgreSQL, creating
     `customers`, `products`, `orders`, and `order_items` tables with
     primary/foreign keys.
   - `check_tables.py` — quick sanity check of row counts per table.

2. **BI Dashboard (Power BI)** — Built separately on Windows; visualizes
   sales trends and category performance. (Not included in this repo.)

3. **Sales Forecasting (Python + Holt-Winters)** — `forecast_sales_db.py`
   connects directly to the PostgreSQL database, builds a daily revenue
   series from `orders` + `order_items`, aggregates it to weekly and
   monthly granularity, and fits Holt-Winters (triple exponential
   smoothing) models capturing trend and yearly seasonality (the data has
   a built-in Nov/Dec demand boost and a Jan/Feb dip).
   - Outputs: `forecast_monthly.csv`, `forecast_weekly.csv` (actual +
     forecast with 95% confidence intervals), and `sales_forecast.png`
     (actual vs. forecast chart, monthly and weekly).
   - `forecast_sales.py` is a CSV-only variant of the same logic, useful
     for environments without direct database access.

4. **(Planned)** — API layer / further deployment.

## Tech Stack

- Python: pandas, numpy, SQLAlchemy, psycopg2, statsmodels, matplotlib
- PostgreSQL
- Power BI
- conda (environment management)

## How to Run

```bash
# 1. Recreate the Python environment
conda env create -f environment.yml
conda activate retail_forecast

# 2. (If starting fresh) generate data and load into PostgreSQL
python3 generate_data.py
python3 load_to_postgres.py
python3 check_tables.py

# 3. Run the forecast (reads directly from PostgreSQL)
python3 forecast_sales_db.py
```

## Key Insight

Monthly revenue forecast for the next 6 months shows a sharp seasonal peak
in December (~€99k), a drop to ~€31–39k in January/February, and recovery
toward ~€56k by May — consistent with the historical Nov/Dec demand boost
and Jan/Feb slowdown in the underlying data. In-sample RMSE is ~€12.4k on
monthly revenue averaging ~€58k.

## Author

Ayesha Ferdaus Drishty
