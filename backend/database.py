"""
DemandIQ - Database layer
--------------------------
SQLite schema for the platform. Three core tables:
  stores          - store master data
  products        - SKU master data
  sales_daily     - daily observed sales + inventory + stockout flag (raw fact table)
  forecasts       - model output: corrected demand estimate + forward forecast + alerts

Run directly to (re)build demandiq.db from data/retail_sales.csv.
"""

import sqlite3
import pandas as pd
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "demandiq.db")
CSV_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "retail_sales.csv")

SCHEMA = """
CREATE TABLE IF NOT EXISTS stores (
    store_id TEXT PRIMARY KEY,
    city TEXT NOT NULL,
    store_tier TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    sku_id TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    price REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS sales_daily (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    store_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    is_promo INTEGER NOT NULL,
    on_hand_after INTEGER NOT NULL,
    stockout_flag INTEGER NOT NULL,
    observed_sales INTEGER NOT NULL,
    FOREIGN KEY (store_id) REFERENCES stores(store_id),
    FOREIGN KEY (sku_id) REFERENCES products(sku_id)
);
CREATE INDEX IF NOT EXISTS idx_sales_store_sku_date ON sales_daily(store_id, sku_id, date);

CREATE TABLE IF NOT EXISTS forecasts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    date TEXT NOT NULL,
    forecast_naive REAL,
    forecast_corrected REAL,
    model_version TEXT
);
CREATE INDEX IF NOT EXISTS idx_forecast_store_sku_date ON forecasts(store_id, sku_id, date);

CREATE TABLE IF NOT EXISTS inventory_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    alert_type TEXT NOT NULL,      -- 'STOCKOUT_RISK' | 'OVERSTOCK_RISK'
    severity TEXT NOT NULL,        -- 'HIGH' | 'MEDIUM' | 'LOW'
    projected_stockout_date TEXT,
    recommended_reorder_qty INTEGER,
    current_on_hand INTEGER,
    generated_on TEXT
);
"""

def build_database():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)

    df = pd.read_csv(CSV_PATH)

    stores = df[["store_id", "city", "store_tier"]].drop_duplicates()
    stores.to_sql("stores", conn, if_exists="append", index=False)

    products = df[["sku_id", "product_name", "category", "price"]].drop_duplicates()
    products.to_sql("products", conn, if_exists="append", index=False)

    sales = df[["date", "store_id", "sku_id", "is_promo", "on_hand_after", "stockout_flag", "observed_sales"]]
    sales.to_sql("sales_daily", conn, if_exists="append", index=False)

    conn.commit()
    n_sales = conn.execute("SELECT COUNT(*) FROM sales_daily").fetchone()[0]
    n_stores = conn.execute("SELECT COUNT(*) FROM stores").fetchone()[0]
    n_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    conn.close()
    print(f"Built {DB_PATH}")
    print(f"  stores={n_stores}  products={n_products}  sales_daily_rows={n_sales}")

def get_connection():
    return sqlite3.connect(DB_PATH)

if __name__ == "__main__":
    build_database()
