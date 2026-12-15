from sqlalchemy import create_engine, text

engine = create_engine("postgresql://ayeshaferdausdrishty@localhost:5432/ayeshaferdausdrishty")

with engine.connect() as conn:
    result = conn.execute(text("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema='public'
    """))
    print("Tables:", [row[0] for row in result])

    count = conn.execute(text("SELECT COUNT(*) FROM orders")).scalar()
    print("Orders count:", count)

    count2 = conn.execute(text("SELECT COUNT(*) FROM order_items")).scalar()
    print("Order items count:", count2)
