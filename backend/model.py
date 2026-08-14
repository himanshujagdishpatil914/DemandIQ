"""
DemandIQ - Stockout-Aware Demand Correction & Forecasting Engine
------------------------------------------------------------------
Core innovation of this project (see docs/Project_Report.docx section 5 & 13):

Problem: naive forecasting models train directly on `observed_sales`. When a
SKU is out of stock, observed_sales collapses to 0 even though real customer
demand was unchanged or higher (e.g. during a promotion). The model then
learns "demand for this SKU is low", under-orders next cycle, and the store
stockouts again -> a self-reinforcing spiral seen across quick-commerce and
retail chains (Blinkit, Zepto, BigBasket all cite this as a live problem).

Fix (censored-demand correction, a lightweight adaptation of the classic
newsvendor/EM demand-censoring approach used in revenue management):
  1. Flag every store-SKU-day where stockout_flag == 1 (sales were censored
     by unavailable inventory, not by lack of customer interest).
  2. For each censored day, estimate the TRUE demand by blending:
       a) the store-SKU's demand on the same weekday in nearby uncensored
          weeks (local seasonal baseline), and
       b) an inflation multiplier when the day was also a promo day.
  3. Replace the censored observation with this corrected estimate to build
     a "corrected demand" training signal.
  4. Train a Gradient Boosting Regressor on (a) raw observed sales ("naive"
     baseline model) and (b) the corrected series ("DemandIQ" model), using
     identical lag/rolling/calendar features, then forecast 30 days forward
     for every store-SKU pair.

Because this dataset was generated with a KNOWN ground-truth `true_demand`
column, we can objectively score both models against it - this is how the
KPIs in the project report (Recommendation/Forecast Accuracy, error
reduction vs naive) were produced.
"""

import pandas as pd
import numpy as np
import sqlite3
import json
import os
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error

from database import get_connection, DB_PATH

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
FORECAST_HORIZON = 30
MODEL_VERSION = "demandiq-v1.0"


def load_raw():
    df = pd.read_csv(os.path.join(DATA_DIR, "retail_sales.csv"), parse_dates=["date"])
    return df.sort_values(["store_id", "sku_id", "date"]).reset_index(drop=True)


def correct_censored_demand(df):
    """Replace stockout-censored observations with an estimated true-demand value."""
    df = df.copy()
    df["dow"] = df["date"].dt.dayofweek
    df["corrected_demand"] = df["observed_sales"].astype(float)

    for (store, sku), grp in df.groupby(["store_id", "sku_id"]):
        idx = grp.index
        # rolling median of UNCENSORED sales for same weekday, +/- 3 weeks, as local baseline
        uncensored = grp[grp["stockout_flag"] == 0]
        for i in idx:
            row = df.loc[i]
            if row["stockout_flag"] == 1:
                same_dow = uncensored[uncensored["dow"] == row["dow"]]
                nearby = same_dow[(same_dow["date"] >= row["date"] - pd.Timedelta(days=28)) &
                                   (same_dow["date"] <= row["date"] + pd.Timedelta(days=28))]
                if len(nearby) >= 2:
                    baseline = nearby["observed_sales"].median()
                else:
                    baseline = uncensored["observed_sales"].median() if len(uncensored) else row["observed_sales"]
                promo_mult = 1.6 if row["is_promo"] == 1 else 1.0
                df.loc[i, "corrected_demand"] = max(row["observed_sales"], baseline * promo_mult)
    return df


def build_features(df, target_col):
    df = df.copy()
    df["dow"] = df["date"].dt.dayofweek
    df["month"] = df["date"].dt.month
    df["is_weekend"] = df["dow"].isin([5, 6]).astype(int)
    df = df.sort_values(["store_id", "sku_id", "date"])

    for lag in [1, 7, 14]:
        df[f"lag_{lag}"] = df.groupby(["store_id", "sku_id"])[target_col].shift(lag)
    df["roll_mean_7"] = df.groupby(["store_id", "sku_id"])[target_col].shift(1).rolling(7).mean().reset_index(level=[0,1], drop=True) if False else \
        df.groupby(["store_id", "sku_id"])[target_col].transform(lambda s: s.shift(1).rolling(7, min_periods=1).mean())
    df["roll_mean_14"] = df.groupby(["store_id", "sku_id"])[target_col].transform(lambda s: s.shift(1).rolling(14, min_periods=1).mean())

    df["store_id_c"] = df["store_id"].astype("category").cat.codes
    df["sku_id_c"] = df["sku_id"].astype("category").cat.codes
    df["category_c"] = df["category"].astype("category").cat.codes

    feature_cols = ["dow", "month", "is_weekend", "is_promo", "lag_1", "lag_7", "lag_14",
                     "roll_mean_7", "roll_mean_14", "store_id_c", "sku_id_c", "category_c", "price"]
    df = df.dropna(subset=feature_cols)
    return df, feature_cols


def train_and_evaluate(df):
    corrected_df = correct_censored_demand(df)

    results = {}
    models = {}
    feature_frames = {}

    for target, label in [("observed_sales", "naive"), ("corrected_demand", "corrected")]:
        feat_df, feature_cols = build_features(corrected_df, target)
        split_date = feat_df["date"].quantile(0.85)
        train = feat_df[feat_df["date"] <= split_date]
        test = feat_df[feat_df["date"] > split_date]

        model = GradientBoostingRegressor(
            n_estimators=180, max_depth=4, learning_rate=0.08,
            subsample=0.85, random_state=42
        )
        model.fit(train[feature_cols], train[target])

        preds = model.predict(test[feature_cols])
        preds = np.clip(preds, 0, None)

        # score BOTH models against the hidden ground-truth true_demand on stockout days
        stockout_mask = test["stockout_flag"] == 1
        mae_all = mean_absolute_error(test["true_demand"], preds)
        mae_stockout_days = mean_absolute_error(
            test.loc[stockout_mask, "true_demand"], preds[stockout_mask.values]
        ) if stockout_mask.sum() > 0 else None

        nonzero = test["true_demand"] > 0
        mape_all = mean_absolute_percentage_error(test.loc[nonzero, "true_demand"], preds[nonzero.values]) if nonzero.sum() else None

        results[label] = {
            "mae_vs_true_demand": round(float(mae_all), 3),
            "mae_vs_true_demand_on_stockout_days": round(float(mae_stockout_days), 3) if mae_stockout_days is not None else None,
            "mape_vs_true_demand": round(float(mape_all) * 100, 2) if mape_all is not None else None,
            "n_test_rows": int(len(test)),
            "n_stockout_days_in_test": int(stockout_mask.sum()),
        }
        models[label] = (model, feature_cols)
        feature_frames[label] = feat_df

    return corrected_df, results, models, feature_frames


def forecast_forward(models, feature_frames, stores, products):
    """Roll each model forward FORECAST_HORIZON days per store-SKU pair."""
    forecasts = []
    last_date = feature_frames["corrected"]["date"].max()
    future_dates = pd.date_range(last_date + pd.Timedelta(days=1), periods=FORECAST_HORIZON)

    for label in ["naive", "corrected"]:
        model, feature_cols = models[label]
        hist = feature_frames[label].copy()
        target_col = "observed_sales" if label == "naive" else "corrected_demand"

        for (store_id, sku_id), grp in hist.groupby(["store_id", "sku_id"]):
            grp = grp.sort_values("date")
            history_vals = list(grp[target_col].values[-14:])
            store_c, sku_c, cat_c, price = grp[["store_id_c", "sku_id_c", "category_c", "price"]].iloc[-1]

            for d in future_dates:
                dow, month = d.dayofweek, d.month
                is_weekend = int(dow in (5, 6))
                is_promo = 0
                lag_1 = history_vals[-1]
                lag_7 = history_vals[-7] if len(history_vals) >= 7 else np.mean(history_vals)
                lag_14 = history_vals[-14] if len(history_vals) >= 14 else np.mean(history_vals)
                roll_7 = np.mean(history_vals[-7:])
                roll_14 = np.mean(history_vals[-14:])

                X = pd.DataFrame([{
                    "dow": dow, "month": month, "is_weekend": is_weekend, "is_promo": is_promo,
                    "lag_1": lag_1, "lag_7": lag_7, "lag_14": lag_14,
                    "roll_mean_7": roll_7, "roll_mean_14": roll_14,
                    "store_id_c": store_c, "sku_id_c": sku_c, "category_c": cat_c, "price": price
                }])[feature_cols]
                pred = max(0.0, float(model.predict(X)[0]))
                history_vals.append(pred)

                forecasts.append({
                    "store_id": store_id, "sku_id": sku_id, "date": d.strftime("%Y-%m-%d"),
                    "label": label, "forecast": round(pred, 2)
                })

    fdf = pd.DataFrame(forecasts)
    pivot = fdf.pivot_table(index=["store_id", "sku_id", "date"], columns="label", values="forecast").reset_index()
    pivot = pivot.rename(columns={"naive": "forecast_naive", "corrected": "forecast_corrected"})
    return pivot


def generate_inventory_alerts(forecast_df, sales_df, products_df, as_of_date):
    """Flag store-SKU pairs at HIGH risk of stocking out within the forecast horizon,
    and recommend a reorder quantity based on the corrected demand forecast."""
    alerts = []
    latest_stock = sales_df.sort_values("date").groupby(["store_id", "sku_id"]).tail(1)
    latest_stock = latest_stock.set_index(["store_id", "sku_id"])["on_hand_after"].to_dict()

    for (store_id, sku_id), grp in forecast_df.groupby(["store_id", "sku_id"]):
        grp = grp.sort_values("date")
        on_hand = latest_stock.get((store_id, sku_id), 0)
        cum_demand = grp["forecast_corrected"].cumsum()
        stockout_day = grp.loc[cum_demand > on_hand, "date"]

        if len(stockout_day) > 0:
            days_to_stockout = (pd.to_datetime(stockout_day.iloc[0]) - as_of_date).days
            severity = "HIGH" if days_to_stockout <= 7 else ("MEDIUM" if days_to_stockout <= 15 else "LOW")
            recommended_qty = int(round(grp["forecast_corrected"].sum() * 1.15 - on_hand))
            alerts.append({
                "store_id": store_id, "sku_id": sku_id,
                "alert_type": "STOCKOUT_RISK", "severity": severity,
                "projected_stockout_date": stockout_day.iloc[0],
                "recommended_reorder_qty": max(recommended_qty, 0),
                "current_on_hand": int(on_hand),
            })
    return pd.DataFrame(alerts)


def main():
    df = load_raw()
    products_df = df[["sku_id", "product_name", "category", "price"]].drop_duplicates()

    corrected_df, results, models, feature_frames = train_and_evaluate(df)
    print(json.dumps(results, indent=2))

    forecast_df = forecast_forward(models, feature_frames, None, products_df)
    as_of_date = df["date"].max() + pd.Timedelta(days=1)
    alerts_df = generate_inventory_alerts(forecast_df, df, products_df, as_of_date)

    # persist to sqlite
    conn = get_connection()
    conn.execute("DELETE FROM forecasts")
    conn.execute("DELETE FROM inventory_alerts")
    forecast_df.assign(model_version=MODEL_VERSION).to_sql("forecasts", conn, if_exists="append", index=False)
    alerts_df.assign(generated_on=as_of_date.strftime("%Y-%m-%d")).rename(
        columns={"projected_stockout_date": "projected_stockout_date"}
    ).to_sql("inventory_alerts", conn, if_exists="append", index=False)
    conn.commit()
    conn.close()

    # KPI summary + a compact JSON payload the dashboard can load without hitting the DB
    stockout_rate = df["stockout_flag"].mean()
    mae_naive = results["naive"]["mae_vs_true_demand_on_stockout_days"]
    mae_corrected = results["corrected"]["mae_vs_true_demand_on_stockout_days"]
    error_reduction_pct = round((1 - mae_corrected / mae_naive) * 100, 1) if mae_naive else None

    summary = {
        "generated_on": pd.Timestamp.today().strftime("%Y-%m-%d"),
        "model_version": MODEL_VERSION,
        "dataset": {
            "rows": int(len(df)), "stores": int(df["store_id"].nunique()),
            "skus": int(df["sku_id"].nunique()),
            "date_range": [df["date"].min().strftime("%Y-%m-%d"), df["date"].max().strftime("%Y-%m-%d")],
            "overall_stockout_day_rate_pct": round(stockout_rate * 100, 2),
        },
        "model_evaluation": results,
        "headline_kpi": {
            "stockout_day_demand_error_reduction_pct": error_reduction_pct,
            "naive_mae_on_stockout_days": mae_naive,
            "corrected_mae_on_stockout_days": mae_corrected,
        },
        "alerts": {
            "total": int(len(alerts_df)),
            "high_severity": int((alerts_df["severity"] == "HIGH").sum()) if len(alerts_df) else 0,
        }
    }
    with open(os.path.join(DATA_DIR, "kpi_summary.json"), "w") as f:
        json.dump(summary, f, indent=2)

    forecast_df.to_json(os.path.join(DATA_DIR, "forecasts.json"), orient="records")
    alerts_df.to_json(os.path.join(DATA_DIR, "alerts.json"), orient="records")
    products_df.to_json(os.path.join(DATA_DIR, "products_list.json"), orient="records")

    print("\n=== HEADLINE RESULT ===")
    print(f"Stockout-day demand estimation error reduced by {error_reduction_pct}% vs naive model")
    print(f"(naive MAE={mae_naive} units/day  ->  DemandIQ MAE={mae_corrected} units/day)")
    print(f"High-severity reorder alerts generated: {summary['alerts']['high_severity']} of {summary['alerts']['total']}")


if __name__ == "__main__":
    main()
