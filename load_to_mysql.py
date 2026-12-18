"""Run this ONCE to clean superstore.csv and load it into the MySQL 'orders' table.

    python load_to_mysql.py
"""
from pathlib import Path

import pandas as pd
from sqlalchemy import text

from db import get_engine

CSV = Path(__file__).resolve().parent / "data" / "superstore.csv"

DDL = """
CREATE TABLE orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    Order_ID VARCHAR(30) NOT NULL,
    Order_Date DATE NOT NULL,
    Region VARCHAR(20) NOT NULL,
    Category VARCHAR(30) NOT NULL,
    Product_Name VARCHAR(255) NOT NULL,
    Sales DECIMAL(12,4) NOT NULL,
    Discount DECIMAL(4,2) NOT NULL,
    Profit DECIMAL(12,4) NOT NULL,
    INDEX idx_order_date (Order_Date),
    INDEX idx_region (Region)
)
"""

df = pd.read_csv(CSV, encoding="latin1")
print("Raw rows:", len(df))

# ---- cleaning (same rules as before) ----
df = df.drop_duplicates()
df["Order Date"] = pd.to_datetime(df["Order Date"], errors="coerce")
df["Discount"] = df["Discount"].fillna(0)
df = df.dropna(subset=["Order Date", "Sales", "Profit"])
df["Order Date"] = df["Order Date"].dt.date
print("Clean rows:", len(df))

df = df.rename(columns=lambda c: c.replace(" ", "_").replace("-", "_"))
df = df[["Order_ID", "Order_Date", "Region", "Category", "Product_Name", "Sales", "Discount", "Profit"]]

engine = get_engine()
with engine.begin() as con:
    con.execute(text("DROP TABLE IF EXISTS orders"))
    con.execute(text(DDL))
df.to_sql("orders", engine, if_exists="append", index=False, chunksize=1000, method="multi")

with engine.connect() as con:
    n = con.execute(text("SELECT COUNT(*) FROM orders")).scalar()
print("Rows now in MySQL table 'orders':", n)
