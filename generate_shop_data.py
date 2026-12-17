"""
Generates sample sales data for a Bangladeshi fashion shop selling
Pakistani dresses, sarees, and shoes — replacing the generic demo data
(Electronics/Groceries/etc.) with categories that match the user's
actual shop, so the forecasting project feels real to her.

Same structure as generate_data.py (customers.csv, products.csv,
orders.csv, order_items.csv) so the rest of the pipeline (load script,
API, migration script) works unchanged.
"""
import random
from datetime import timedelta

import pandas as pd

random.seed(7)

# ---------- 1. CUSTOMERS ----------
num_customers = 250
cities = ["Dhaka", "Chattogram", "Khulna", "Rajshahi", "Sylhet", "Barishal", "Rangpur", "Mymensingh"]
customer_segments = ["Regular", "Premium", "New"]

first_names = [
    "Ayesha", "Fatima", "Nusrat", "Shirin", "Rupa", "Tania", "Moushumi", "Shila",
    "Jannat", "Rima", "Sumaiya", "Farzana", "Lamia", "Mithila", "Nowshin", "Shahana",
    "Rokeya", "Salma", "Jahanara", "Tanjina", "Mahmuda", "Sadia", "Afsana", "Promi",
    "Nila", "Habiba", "Sharmin", "Kajol", "Rina", "Mukta"
]
last_names = ["Begum", "Akter", "Islam", "Khatun", "Chowdhury", "Sultana", "Rahman", "Ahmed"]

customers = []
start_cust_date = pd.Timestamp.now() - timedelta(days=730)
for i in range(1, num_customers + 1):
    customers.append({
        "customer_id": i,
        "customer_name": f"{random.choice(first_names)} {random.choice(last_names)}",
        "city": random.choice(cities),
        "segment": random.choices(customer_segments, weights=[0.5, 0.2, 0.3])[0],
        "join_date": (start_cust_date + timedelta(days=random.randint(0, 640))).date()
    })
customers_df = pd.DataFrame(customers)

# ---------- 2. PRODUCTS ----------
# Prices in BDT (Bangladeshi Taka), roughly matching real market rates.
categories = {
    "Pakistani Dress": [
        ("Lawn 3-Piece Suit", 1800, 4500),
        ("Chiffon Party Dress", 3000, 8000),
        ("Embroidered Kurti", 1200, 3000),
        ("Printed Cotton Suit", 1500, 3200),
        ("Velvet Winter Suit", 3500, 9000),
    ],
    "Saree": [
        ("Jamdani Saree", 3500, 15000),
        ("Katan Silk Saree", 4000, 12000),
        ("Georgette Saree", 1800, 4500),
        ("Half-Silk Saree", 2500, 6000),
        ("Cotton Tant Saree", 1000, 2800),
    ],
    "Shoes": [
        ("Ladies Flat Sandals", 600, 1500),
        ("Heeled Pumps", 900, 2200),
        ("Embellished Juti", 800, 2000),
        ("Casual Loafers", 1000, 2500),
        ("Party Heels", 1200, 3000),
    ],
}

products = []
pid = 1
for category, items in categories.items():
    for name, lo, hi in items:
        products.append({
            "product_id": pid,
            "product_name": name,
            "category": category,
            "unit_price": round(random.uniform(lo, hi), 2)
        })
        pid += 1
products_df = pd.DataFrame(products)

# ---------- 3. ORDERS + ORDER_ITEMS ----------
payment_methods = ["bKash", "Nagad", "Cash on Delivery", "Card"]
orders = []
order_items = []
order_id = 1
order_item_id = 1

start_date = pd.Timestamp.now() - timedelta(days=730)

for day_offset in range(730):
    current_date = start_date + timedelta(days=day_offset)
    month = current_date.month
    # Eid / wedding-season boosts: sarees and dresses spike around
    # Eid-ul-Fitr/Adha-like periods (roughly Mar-Apr and Jun-Jul here)
    # plus winter wedding season (Nov-Feb).
    seasonal_boost = 1.0
    if month in [3, 4, 6, 7]:
        seasonal_boost = 1.7
    elif month in [11, 12, 1, 2]:
        seasonal_boost = 1.4
    else:
        seasonal_boost = 0.85

    num_orders_today = max(0, int(random.gauss(5, 2) * seasonal_boost))

    for _ in range(num_orders_today):
        cust = random.choice(customers)
        orders.append({
            "order_id": order_id,
            "customer_id": cust["customer_id"],
            "order_date": current_date.date(),
            "payment_method": random.choice(payment_methods)
        })

        num_items = random.randint(1, 3)
        chosen_products = random.sample(products, num_items)
        for prod in chosen_products:
            qty = random.randint(1, 2)
            order_items.append({
                "order_item_id": order_item_id,
                "order_id": order_id,
                "product_id": prod["product_id"],
                "quantity": qty,
                "unit_price": prod["unit_price"]
            })
            order_item_id += 1

        order_id += 1

orders_df = pd.DataFrame(orders)
order_items_df = pd.DataFrame(order_items)

# ---------- SAVE ----------
customers_df.to_csv("customers.csv", index=False)
products_df.to_csv("products.csv", index=False)
orders_df.to_csv("orders.csv", index=False)
order_items_df.to_csv("order_items.csv", index=False)

print(f"Customers: {len(customers_df)} rows")
print(f"Products: {len(products_df)} rows ({list(categories.keys())})")
print(f"Orders: {len(orders_df)} rows")
print(f"Order Items: {len(order_items_df)} rows")
print("Shop-style CSV files created successfully!")
