"""
DemandIQ - REST API
---------------------
FastAPI service exposing the SQLite-backed forecasting results to the
dashboard frontend. Run with:

    uvicorn api:app --reload --port 8000

Endpoints:
    GET /api/kpis                          - headline KPI summary
    GET /api/stores                        - store master data
    GET /api/products                      - product master data
    GET /api/sales?store_id=&sku_id=       - historical daily sales (filterable)
    GET /api/forecast?store_id=&sku_id=    - 30-day naive vs corrected forecast
    GET /api/alerts?severity=              - inventory reorder alerts
"""

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional
import sqlite3
import json
import os

from database import get_connection, DB_PATH

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")

app = FastAPI(title="DemandIQ API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def query_df(sql, params=()):
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.execute(sql, params)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


@app.get("/")
def root():
    return {"service": "DemandIQ API", "status": "ok", "docs": "/docs"}


@app.get("/api/kpis")
def get_kpis():
    with open(os.path.join(DATA_DIR, "kpi_summary.json")) as f:
        return json.load(f)


@app.get("/api/stores")
def get_stores():
    return query_df("SELECT * FROM stores ORDER BY store_id")


@app.get("/api/products")
def get_products():
    return query_df("SELECT * FROM products ORDER BY sku_id")


@app.get("/api/sales")
def get_sales(store_id: Optional[str] = None, sku_id: Optional[str] = None, days: int = 90):
    sql = "SELECT * FROM sales_daily WHERE 1=1"
    params = []
    if store_id:
        sql += " AND store_id = ?"
        params.append(store_id)
    if sku_id:
        sql += " AND sku_id = ?"
        params.append(sku_id)
    sql += " ORDER BY date DESC LIMIT ?"
    params.append(days)
    rows = query_df(sql, tuple(params))
    return list(reversed(rows))


@app.get("/api/forecast")
def get_forecast(store_id: Optional[str] = None, sku_id: Optional[str] = None):
    sql = "SELECT * FROM forecasts WHERE 1=1"
    params = []
    if store_id:
        sql += " AND store_id = ?"
        params.append(store_id)
    if sku_id:
        sql += " AND sku_id = ?"
        params.append(sku_id)
    sql += " ORDER BY date ASC"
    return query_df(sql, tuple(params))


@app.get("/api/alerts")
def get_alerts(severity: Optional[str] = None):
    sql = "SELECT a.*, p.product_name, p.category FROM inventory_alerts a JOIN products p ON a.sku_id = p.sku_id WHERE 1=1"
    params = []
    if severity:
        sql += " AND a.severity = ?"
        params.append(severity)
    sql += " ORDER BY CASE a.severity WHEN 'HIGH' THEN 0 WHEN 'MEDIUM' THEN 1 ELSE 2 END, a.projected_stockout_date ASC"
    return query_df(sql, tuple(params))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=False)
