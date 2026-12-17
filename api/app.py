"""
Layer 4 — Live forecasting API for the Smart Retail Intelligence Platform.

Wraps the Layer 3 Holt-Winters forecasting logic in a small FastAPI service
so it can be deployed and called over the internet (e.g. from a resume link,
a demo, or another app).

Reads the Postgres connection string from the DATABASE_URL environment
variable instead of a hardcoded localhost connection, so the same code runs
locally and on a cloud host (Render/Railway) pointed at a cloud database
(Supabase/Neon).

Endpoints:
  GET  /health              -> {"status": "ok"}
  GET  /forecast/monthly    -> next 6 months, actual + forecast + 95% CI
  GET  /forecast/weekly     -> next 8 weeks, actual + forecast
  GET  /forecast/category   -> next 3 months, actual + forecast, PER product category
  GET  /forecast            -> all of the above, combined
  GET  /products            -> list of products (id, name, category, unit_price)
                               for building an "add a sale" form
  POST /sale                -> record a new real-world sale (one product,
                               a quantity, a date) directly into the database,
                               no developer/CSV/migration step involved.
                               Immediately invalidates the forecast cache.

Run locally:
  export DATABASE_URL="postgresql://user:pass@host:5432/dbname"
  uvicorn app:app --reload --port 8000
"""
import os
import warnings
from functools import lru_cache
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text
from statsmodels.tsa.holtwinters import ExponentialSmoothing

warnings.filterwarnings("ignore")

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://ayeshaferdausdrishty@localhost:5432/ayeshaferdausdrishty",
)

HORIZON_MONTHS = 6
HORIZON_WEEKS = 8
HORIZON_CATEGORY_MONTHS = 3  # shorter horizon: each category has ~1/5 the data of the total
CACHE_SECONDS = 15 * 60  # recompute at most every 15 minutes

app = FastAPI(
    title="Smart Retail Intelligence Platform — Forecast API",
    description="Holt-Winters sales forecasting over live retail order data.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def _load_daily_revenue() -> pd.Series:
    engine = create_engine(DATABASE_URL)
    query = """
        SELECT o.order_date, oi.quantity, oi.unit_price
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
    """
    try:
        merged = pd.read_sql(query, engine, parse_dates=["order_date"])
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc

    merged["revenue"] = merged["quantity"] * merged["unit_price"]
    daily = merged.groupby("order_date")["revenue"].sum().sort_index()
    full_idx = pd.date_range(daily.index.min(), daily.index.max(), freq="D")
    daily = daily.reindex(full_idx, fill_value=0.0)
    daily.index.name = "date"
    return daily


def _monthly_series(daily: pd.Series) -> pd.Series:
    monthly_full = daily.resample("MS").sum()
    last_month_start = daily.index.max().replace(day=1)
    if daily.index.max() < (last_month_start + pd.offsets.MonthEnd(0)):
        return monthly_full.iloc[:-1]
    return monthly_full


def _weekly_series(daily: pd.Series) -> pd.Series:
    weekly_full = daily.resample("W-MON").sum()
    last_week_day_count = daily.resample("W-MON").count().iloc[-1]
    return weekly_full.iloc[:-1] if last_week_day_count < 7 else weekly_full


def _load_daily_revenue_by_category() -> pd.DataFrame:
    """Same revenue calculation as _load_daily_revenue, but broken down by
    product category (joins in the products table). Used for stock/inventory
    style questions ("which category needs more stock next month"), as
    opposed to the single overall revenue number used for the main
    monthly/weekly forecast."""
    engine = create_engine(DATABASE_URL)
    query = """
        SELECT o.order_date, oi.quantity, oi.unit_price, p.category
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        JOIN products p ON p.product_id = oi.product_id
    """
    try:
        merged = pd.read_sql(query, engine, parse_dates=["order_date"])
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc

    merged["revenue"] = merged["quantity"] * merged["unit_price"]
    return merged


def _category_forecasts() -> dict:
    merged = _load_daily_revenue_by_category()
    full_idx = pd.date_range(merged["order_date"].min(), merged["order_date"].max(), freq="D")

    out = {}
    for category, group in merged.groupby("category"):
        daily = group.groupby("order_date")["revenue"].sum().sort_index()
        daily = daily.reindex(full_idx, fill_value=0.0)

        monthly_full = daily.resample("MS").sum()
        last_month_start = daily.index.max().replace(day=1)
        if daily.index.max() < (last_month_start + pd.offsets.MonthEnd(0)):
            monthly = monthly_full.iloc[:-1]
        else:
            monthly = monthly_full

        try:
            model = ExponentialSmoothing(
                monthly, trend="add", seasonal="add", seasonal_periods=12,
                initialization_method="estimated",
            ).fit(optimized=True)
        except Exception:  # noqa: BLE001
            # Falls back to a trend-only fit if a category's series is too
            # thin/flat for a seasonal fit (e.g. not enough variation).
            model = ExponentialSmoothing(
                monthly, trend="add", seasonal=None,
                initialization_method="estimated",
            ).fit(optimized=True)

        fc = model.forecast(HORIZON_CATEGORY_MONTHS)
        fc.index = pd.date_range(
            monthly.index[-1] + pd.offsets.MonthBegin(1),
            periods=HORIZON_CATEGORY_MONTHS, freq="MS"
        )

        out[category] = {
            "actual": [
                {"date": d.strftime("%Y-%m-%d"), "revenue": round(float(v), 2)}
                for d, v in monthly.items()
            ],
            "forecast": [
                {"date": d.strftime("%Y-%m-%d"), "revenue": round(float(v), 2)}
                for d, v in fc.items()
            ],
        }
    return out


def _compute_forecasts() -> dict:
    daily = _load_daily_revenue()
    monthly = _monthly_series(daily)
    weekly = _weekly_series(daily)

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

    weekly_model = ExponentialSmoothing(
        weekly, trend="add", seasonal="add", seasonal_periods=52,
        initialization_method="estimated",
    ).fit(optimized=True)
    weekly_forecast = weekly_model.forecast(HORIZON_WEEKS)
    weekly_forecast.index = pd.date_range(
        weekly.index[-1] + pd.Timedelta(weeks=1), periods=HORIZON_WEEKS, freq="W-MON"
    )

    return {
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "monthly": {
            "actual": [
                {"date": d.strftime("%Y-%m-%d"), "revenue": round(float(v), 2)}
                for d, v in monthly.items()
            ],
            "forecast": [
                {
                    "date": d.strftime("%Y-%m-%d"),
                    "revenue": round(float(v), 2),
                    "lower_95": round(float(v - ci_band), 2),
                    "upper_95": round(float(v + ci_band), 2),
                }
                for d, v in monthly_forecast.items()
            ],
            "rmse": round(rmse, 2),
        },
        "weekly": {
            "actual": [
                {"date": d.strftime("%Y-%m-%d"), "revenue": round(float(v), 2)}
                for d, v in weekly.items()
            ],
            "forecast": [
                {"date": d.strftime("%Y-%m-%d"), "revenue": round(float(v), 2)}
                for d, v in weekly_forecast.items()
            ],
        },
        "category": _category_forecasts(),
    }


class _TimedCache:
    """Tiny time-bucketed cache so repeated hits within CACHE_SECONDS don't
    refit the model every request (Holt-Winters fit is the expensive part)."""

    def __init__(self, ttl_seconds: int):
        self.ttl = ttl_seconds
        self._value = None
        self._computed_at = None

    def get(self):
        now = datetime.utcnow()
        if self._value is None or (now - self._computed_at) > timedelta(seconds=self.ttl):
            self._value = _compute_forecasts()
            self._computed_at = now
        return self._value

    def invalidate(self):
        """Force the next /forecast* call to recompute, e.g. right after a
        new sale is recorded, so the dashboard reflects it immediately
        instead of waiting up to CACHE_SECONDS."""
        self._value = None
        self._computed_at = None


_cache = _TimedCache(CACHE_SECONDS)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/forecast")
def forecast():
    return _cache.get()


@app.get("/forecast/monthly")
def forecast_monthly():
    return _cache.get()["monthly"]


@app.get("/forecast/weekly")
def forecast_weekly():
    return _cache.get()["weekly"]


@app.get("/forecast/category")
def forecast_category():
    """Monthly actual + next-3-month forecast, broken down per product
    category — answers "which category needs more stock next month",
    unlike /forecast/monthly which only gives a single total-revenue number."""
    return _cache.get()["category"]


@app.get("/products")
def products():
    """List of products (id, name, category, unit_price), for populating a
    dropdown in an "add a sale" form — so a shop owner records a real sale
    by picking from this list, no CSV/migration step involved."""
    try:
        engine = create_engine(DATABASE_URL)
        with engine.connect() as conn:
            rows = conn.execute(text(
                "SELECT product_id, product_name, category, unit_price "
                "FROM products ORDER BY category, product_name"
            )).mappings().all()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    return [dict(r) for r in rows]


class SaleIn(BaseModel):
    product_id: int = Field(..., description="product_id from GET /products")
    quantity: int = Field(..., ge=1, le=100)
    order_date: str | None = Field(
        None, description="YYYY-MM-DD; defaults to today if omitted"
    )
    customer_name: str | None = Field(
        None, description="Optional walk-in customer name; a generic "
        "'Walk-in Customer' row is used/created if omitted"
    )
    payment_method: str = Field("Cash on Delivery")


@app.post("/sale")
def record_sale(sale: SaleIn):
    """Record one real-world sale directly into the database: looks up the
    product's current price, creates a new order + order_item row, and
    invalidates the forecast cache so the next /forecast* call (and the
    dashboard) reflects it immediately. This is what a shop owner's "add a
    sale" form on the dashboard calls — no developer, CSV or migration
    script involved."""
    order_date = sale.order_date or datetime.utcnow().strftime("%Y-%m-%d")

    try:
        engine = create_engine(DATABASE_URL)
        with engine.begin() as conn:
            product_row = conn.execute(
                text("SELECT unit_price, category, product_name FROM products WHERE product_id = :pid"),
                {"pid": sale.product_id},
            ).mappings().first()
            if product_row is None:
                raise HTTPException(status_code=404, detail="Unknown product_id")
            unit_price = float(product_row["unit_price"])

            # Reuse a generic walk-in customer row (create once) unless a
            # name is given, so every sale doesn't need a real customer record.
            customer_label = sale.customer_name or "Walk-in Customer"
            customer_row = conn.execute(
                text("SELECT customer_id FROM customers WHERE customer_name = :name LIMIT 1"),
                {"name": customer_label},
            ).first()
            if customer_row:
                customer_id = customer_row[0]
            else:
                next_cust_id = conn.execute(text("SELECT COALESCE(MAX(customer_id), 0) + 1 FROM customers")).scalar()
                conn.execute(
                    text(
                        "INSERT INTO customers (customer_id, customer_name, city, segment, join_date) "
                        "VALUES (:id, :name, :city, :segment, :jd)"
                    ),
                    {"id": next_cust_id, "name": customer_label, "city": "Unknown",
                     "segment": "New", "jd": order_date},
                )
                customer_id = next_cust_id

            next_order_id = conn.execute(text("SELECT COALESCE(MAX(order_id), 0) + 1 FROM orders")).scalar()
            conn.execute(
                text(
                    "INSERT INTO orders (order_id, customer_id, order_date, payment_method) "
                    "VALUES (:id, :cid, :od, :pm)"
                ),
                {"id": next_order_id, "cid": customer_id, "od": order_date, "pm": sale.payment_method},
            )

            next_item_id = conn.execute(text("SELECT COALESCE(MAX(order_item_id), 0) + 1 FROM order_items")).scalar()
            conn.execute(
                text(
                    "INSERT INTO order_items (order_item_id, order_id, product_id, quantity, unit_price) "
                    "VALUES (:id, :oid, :pid, :qty, :price)"
                ),
                {"id": next_item_id, "oid": next_order_id, "pid": sale.product_id,
                 "qty": sale.quantity, "price": unit_price},
            )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=f"Could not record sale: {exc}") from exc

    _cache.invalidate()

    return {
        "status": "recorded",
        "order_id": next_order_id,
        "product_name": product_row["product_name"],
        "category": product_row["category"],
        "quantity": sale.quantity,
        "unit_price": unit_price,
        "total": round(unit_price * sale.quantity, 2),
        "order_date": order_date,
    }
