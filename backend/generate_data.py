"""
DemandIQ - Synthetic Retail Dataset Generator
------------------------------------------------
Generates a realistic multi-store, multi-SKU daily sales dataset that includes
the exact phenomenon this project is built to solve: when a product goes
out of stock, observed sales drop to zero/near-zero even though TRUE customer
demand did not disappear. This "censored demand" pattern is what naive
forecasting models get wrong, and what DemandIQ is designed to correct for.

Since no proprietary retail dataset was available, this generator produces
a labeled synthetic dataset with a KNOWN ground-truth demand curve, so we can
objectively measure how well the correction algorithm recovers true demand
from stockout-censored observations. This is a standard technique in demand-
forecasting research (ground-truth simulation + censoring) used when real
POS/inventory data isn't accessible.
"""

import numpy as np
import pandas as pd
import sqlite3
import os
import json

np.random.seed(42)

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
os.makedirs(OUT_DIR, exist_ok=True)

STORES = [
    {"store_id": "S01", "city": "Pune", "tier": "Tier-1"},
    {"store_id": "S02", "city": "Nashik", "tier": "Tier-2"},
    {"store_id": "S03", "city": "Nagpur", "tier": "Tier-2"},
    {"store_id": "S04", "city": "Mumbai", "tier": "Tier-1"},
    {"store_id": "S05", "city": "Aurangabad", "tier": "Tier-3"},
]

PRODUCTS = [
    {"sku_id": "SKU001", "name": "Basmati Rice 5kg", "category": "Staples", "base_demand": 28, "price": 420},
    {"sku_id": "SKU002", "name": "Sunflower Oil 1L", "category": "Staples", "base_demand": 35, "price": 165},
    {"sku_id": "SKU003", "name": "Toor Dal 1kg", "category": "Staples", "base_demand": 22, "price": 140},
    {"sku_id": "SKU004", "name": "Amul Milk 1L", "category": "Dairy", "base_demand": 60, "price": 66},
    {"sku_id": "SKU005", "name": "Paneer 200g", "category": "Dairy", "base_demand": 18, "price": 90},
    {"sku_id": "SKU006", "name": "Colgate Toothpaste 150g", "category": "Personal Care", "base_demand": 15, "price": 95},
    {"sku_id": "SKU007", "name": "Lux Soap Bar", "category": "Personal Care", "base_demand": 20, "price": 45},
    {"sku_id": "SKU008", "name": "Maggi Noodles 4-pack", "category": "Snacks", "base_demand": 25, "price": 60},
    {"sku_id": "SKU009", "name": "Britannia Biscuits", "category": "Snacks", "base_demand": 30, "price": 30},
    {"sku_id": "SKU010", "name": "Surf Excel 1kg", "category": "Home Care", "base_demand": 14, "price": 180},
    {"sku_id": "SKU011", "name": "Tata Tea Gold 250g", "category": "Beverages", "base_demand": 19, "price": 140},
    {"sku_id": "SKU012", "name": "Nescafe Coffee 50g", "category": "Beverages", "base_demand": 12, "price": 165},
]

START_DATE = pd.Timestamp("2024-01-01")
END_DATE = pd.Timestamp("2025-12-31")
DATES = pd.date_range(START_DATE, END_DATE, freq="D")

def seasonal_factor(date, category):
    doy = date.dayofyear
    weekly = 1.25 if date.dayofweek in (5, 6) else 1.0
    yearly = 1 + 0.18 * np.sin(2 * np.pi * (doy / 365.25) + (0.5 if category == "Dairy" else 0))
    festive = 1.0
    if date.month in (10, 11):
        festive = 1.45
    elif date.month == 8 and 10 <= date.day <= 20:
        festive = 1.2
    return weekly * yearly * festive

def simulate():
    rows = []
    for store in STORES:
        tier_mult = {"Tier-1": 1.35, "Tier-2": 1.0, "Tier-3": 0.7}[store["tier"]]
        for prod in PRODUCTS:
            # per store-SKU replenishment behaviour (some stores are worse at restocking)
            stockout_risk = np.random.uniform(0.02, 0.10) * (1.4 if store["tier"] == "Tier-3" else 1.0)
            on_hand = np.random.randint(40, 90)
            reorder_point = np.random.randint(15, 30)
            reorder_qty = np.random.randint(60, 140)
            lead_time_days = np.random.randint(2, 6)
            incoming = {}  # date -> qty arriving

            for date in DATES:
                sfac = seasonal_factor(date, prod["category"])
                promo = 1.0
                is_promo = 0
                if np.random.random() < 0.04:
                    promo = np.random.uniform(1.4, 2.1)
                    is_promo = 1

                noise = np.random.normal(1.0, 0.12)
                true_demand = max(0, prod["base_demand"] * tier_mult * sfac * promo * noise)
                true_demand = np.random.poisson(true_demand)

                # receive incoming stock scheduled for today
                if date in incoming:
                    on_hand += incoming.pop(date)

                stockout_flag = 0
                if on_hand <= 0:
                    observed_sales = 0
                    stockout_flag = 1
                elif on_hand < true_demand:
                    observed_sales = on_hand
                    stockout_flag = 1
                else:
                    observed_sales = true_demand

                on_hand -= observed_sales

                # trigger reorder
                if on_hand <= reorder_point and np.random.random() > stockout_risk:
                    arrival = date + pd.Timedelta(days=int(lead_time_days))
                    incoming[arrival] = incoming.get(arrival, 0) + reorder_qty

                rows.append({
                    "date": date.strftime("%Y-%m-%d"),
                    "store_id": store["store_id"],
                    "city": store["city"],
                    "store_tier": store["tier"],
                    "sku_id": prod["sku_id"],
                    "product_name": prod["name"],
                    "category": prod["category"],
                    "price": prod["price"],
                    "is_promo": is_promo,
                    "on_hand_after": on_hand,
                    "stockout_flag": stockout_flag,
                    "true_demand": int(true_demand),        # ground truth (hidden in real life)
                    "observed_sales": int(observed_sales),  # what a naive model sees
                })
    return pd.DataFrame(rows)

if __name__ == "__main__":
    df = simulate()
    csv_path = os.path.join(OUT_DIR, "retail_sales.csv")
    df.to_csv(csv_path, index=False)

    stockout_rate = df["stockout_flag"].mean()
    lost_units = (df["true_demand"] - df["observed_sales"]).clip(lower=0).sum()
    print(f"Generated {len(df):,} rows across {len(STORES)} stores x {len(PRODUCTS)} SKUs x {len(DATES)} days")
    print(f"Overall stockout-day rate: {stockout_rate:.2%}")
    print(f"Total units of demand hidden by stockouts (ground truth): {lost_units:,}")
    print(f"Saved to {csv_path}")

    with open(os.path.join(OUT_DIR, "stores.json"), "w") as f:
        json.dump(STORES, f, indent=2)
    with open(os.path.join(OUT_DIR, "products.json"), "w") as f:
        json.dump(PRODUCTS, f, indent=2)
