"""
One-time migration: loads the same 4 CSV files used for the local
PostgreSQL database (customers.csv, products.csv, orders.csv,
order_items.csv) into a cloud PostgreSQL instance (Supabase/Neon), so the
deployed Layer 4 API has data to read from.

This mirrors load_to_postgres.py exactly, just pointed at a different
(cloud) connection string instead of localhost.

Usage:
  export CLOUD_DATABASE_URL="postgresql://postgres.xxxx:password@host:5432/postgres"
  python3 migrate_to_supabase.py
"""
import os
import sys

import pandas as pd
from sqlalchemy import create_engine, text

CLOUD_DATABASE_URL = os.environ.get("CLOUD_DATABASE_URL")
if not CLOUD_DATABASE_URL:
    print("ERROR: set CLOUD_DATABASE_URL first, e.g.")
    print('  export CLOUD_DATABASE_URL="postgresql://postgres.xxxx:password@host:5432/postgres"')
    sys.exit(1)

engine = create_engine(CLOUD_DATABASE_URL)

customers_df = pd.read_csv("customers.csv")
products_df = pd.read_csv("products.csv")
orders_df = pd.read_csv("orders.csv")
order_items_df = pd.read_csv("order_items.csv")

print(f"Loaded CSVs: {len(customers_df)} customers, {len(products_df)} products, "
      f"{len(orders_df)} orders, {len(order_items_df)} order_items")

with engine.connect() as conn:
    conn.execute(text("DROP TABLE IF EXISTS order_items CASCADE"))
    conn.execute(text("DROP TABLE IF EXISTS orders CASCADE"))
    conn.execute(text("DROP TABLE IF EXISTS products CASCADE"))
    conn.execute(text("DROP TABLE IF EXISTS customers CASCADE"))
    conn.commit()

customers_df.to_sql("customers", engine, if_exists="replace", index=False)
products_df.to_sql("products", engine, if_exists="replace", index=False)
orders_df.to_sql("orders", engine, if_exists="replace", index=False)
order_items_df.to_sql("order_items", engine, if_exists="replace", index=False)

with engine.connect() as conn:
    conn.execute(text("ALTER TABLE customers ADD PRIMARY KEY (customer_id)"))
    conn.execute(text("ALTER TABLE products ADD PRIMARY KEY (product_id)"))
    conn.execute(text("ALTER TABLE orders ADD PRIMARY KEY (order_id)"))
    conn.execute(text("ALTER TABLE order_items ADD PRIMARY KEY (order_item_id)"))

    conn.execute(text("ALTER TABLE orders ADD FOREIGN KEY (customer_id) REFERENCES customers(customer_id)"))
    conn.execute(text("ALTER TABLE order_items ADD FOREIGN KEY (order_id) REFERENCES orders(order_id)"))
    conn.execute(text("ALTER TABLE order_items ADD FOREIGN KEY (product_id) REFERENCES products(product_id)"))
    conn.commit()

print("All 4 tables created in the cloud PostgreSQL database, with relationships set up. Migration complete!")
