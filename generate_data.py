import pandas as pd
from faker import Faker
import random
from datetime import timedelta

fake = Faker()
random.seed(42)
Faker.seed(42)

# ---------- 1. CUSTOMERS ----------
num_customers = 300
cities = ["Berlin", "Hamburg", "Munich", "Cologne", "Frankfurt", "Stuttgart", "Düsseldorf", "Leipzig"]
customer_segments = ["Regular", "Premium", "New"]

customers = []
for i in range(1, num_customers + 1):
    customers.append({
        "customer_id": i,
        "customer_name": fake.name(),
        "city": random.choice(cities),
        "segment": random.choices(customer_segments, weights=[0.5, 0.2, 0.3])[0],
        "join_date": fake.date_between(start_date="-2y", end_date="-3m")
    })
customers_df = pd.DataFrame(customers)

# ---------- 2. PRODUCTS ----------
categories = {
    "Electronics": ["Wireless Mouse", "Bluetooth Speaker", "USB-C Cable", "Laptop Stand", "Webcam"],
    "Groceries": ["Sugar (1kg)", "Rice (5kg)", "Olive Oil (1L)", "Coffee Beans (500g)", "Tea Bags (100pk)"],
    "Clothing": ["Cotton T-Shirt", "Denim Jeans", "Winter Jacket", "Running Shoes", "Wool Socks"],
    "Home": ["Table Lamp", "Throw Pillow", "Kitchen Knife Set", "Bath Towel", "Scented Candle"],
    "Stationery": ["Notebook A5", "Gel Pen Set", "Sticky Notes", "Desk Organizer", "Highlighter Pack"]
}

products = []
pid = 1
for category, items in categories.items():
    for item in items:
        base_price = round(random.uniform(3, 150), 2)
        products.append({
            "product_id": pid,
            "product_name": item,
            "category": category,
            "unit_price": base_price
        })
        pid += 1
products_df = pd.DataFrame(products)

# ---------- 3. ORDERS + ORDER_ITEMS ----------
payment_methods = ["Credit Card", "PayPal", "Bank Transfer", "Cash on Delivery"]
orders = []
order_items = []
order_id = 1
order_item_id = 1

start_date = pd.Timestamp.now() - timedelta(days=730)

for day_offset in range(730):
    current_date = start_date + timedelta(days=day_offset)
    month = current_date.month
    seasonal_boost = 1.6 if month in [11, 12] else (0.8 if month in [1, 2] else 1.0)
    num_orders_today = max(0, int(random.gauss(4, 2) * seasonal_boost))

    for _ in range(num_orders_today):
        cust = random.choice(customers)
        orders.append({
            "order_id": order_id,
            "customer_id": cust["customer_id"],
            "order_date": current_date.date(),
            "payment_method": random.choice(payment_methods)
        })

        num_items = random.randint(1, 4)
        chosen_products = random.sample(products, num_items)
        for prod in chosen_products:
            qty = random.randint(1, 5)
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
print(f"Products: {len(products_df)} rows")
print(f"Orders: {len(orders_df)} rows")
print(f"Order Items: {len(order_items_df)} rows")
print("All 4 CSV files created successfully!")
