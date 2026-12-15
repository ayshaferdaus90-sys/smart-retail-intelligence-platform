import pandas as pd
from sqlalchemy import create_engine, text

engine = create_engine("postgresql://ayeshaferdausdrishty@localhost:5432/ayeshaferdausdrishty")

customers_df = pd.read_csv("customers.csv")
products_df = pd.read_csv("products.csv")
orders_df = pd.read_csv("orders.csv")
order_items_df = pd.read_csv("order_items.csv")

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

print("All 4 tables created in PostgreSQL with relationships (foreign keys) set up successfully!")
