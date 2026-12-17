# Smart Retail Intelligence Platform

A 4-layer portfolio project simulating an end-to-end retail analytics pipeline:
synthetic data generation, a relational database, a BI dashboard, a
Python-based sales forecasting model, and a deployed REST API.

> **CV / resume one-liner:**
> Designed and built a 4-layer retail analytics platform — PostgreSQL data
> model, Power BI dashboard, and a Holt-Winters sales forecasting model
> deployed as a live REST API (FastAPI + Docker) on Render.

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

4. **Live Forecast API (FastAPI + Docker)** — `api/app.py` wraps the same
   Holt-Winters logic from Layer 3 behind a small REST API, so the
   forecast can be called over the internet instead of run manually.
   - `GET /health` — liveness check
   - `GET /forecast` — combined monthly + weekly + per-category data
   - `GET /forecast/monthly`, `GET /forecast/weekly` — total revenue series
   - `GET /forecast/category` — monthly actual + next-3-month forecast
     **per product category** (Electronics, Groceries, Clothing, Home,
     Stationery), for stock/inventory-style questions that a single
     total-revenue number can't answer (e.g. "which category needs more
     stock next month")
   - Reads its database connection from a `DATABASE_URL` environment
     variable (not hardcoded), so the same code runs locally against the
     local PostgreSQL database and in the cloud against a hosted
     PostgreSQL instance (e.g. Supabase, Neon).
   - Results are cached for 15 minutes so repeated requests don't refit
     the model every time.
   - Containerized with a `Dockerfile`; `render.yaml` is a ready-made
     Render Blueprint for one-step deployment.
   - **Live URL:** https://smart-retail-forecast-api.onrender.com (see /docs for interactive Swagger UI)

## Tech Stack

- Python: pandas, numpy, SQLAlchemy, psycopg2, statsmodels, matplotlib
- FastAPI, uvicorn, Docker
- PostgreSQL (local for development; cloud-hosted for the live API)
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

### Running the API locally

```bash
cd api
pip install -r requirements.txt
export DATABASE_URL="postgresql://user:password@localhost:5432/dbname"
uvicorn app:app --reload --port 8000
# then open http://localhost:8000/docs for interactive API docs
```

## Key Insight

Monthly revenue forecast for the next 6 months shows a sharp seasonal peak
in December (~€99k), a drop to ~€31–39k in January/February, and recovery
toward ~€56k by May — consistent with the historical Nov/Dec demand boost
and Jan/Feb slowdown in the underlying data. In-sample RMSE is ~€12.4k on
monthly revenue averaging ~€58k.

## Author

Ayesha Ferdaus Drishty
