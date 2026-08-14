# DemandIQ — Stockout-Aware Demand Forecasting & Inventory Intelligence

> A full-stack retail analytics platform that detects stockout-censored demand, forecasts true product demand, and generates proactive inventory reorder alerts.

DemandIQ addresses a common problem in retail forecasting: **when a product is out of stock, recorded sales fall to zero even though customer demand may still be high.**

A traditional forecasting model can interpret those zero-sales days as low demand, resulting in lower future orders and repeated stockouts.

DemandIQ attempts to break this cycle by:

* Detecting stockout-censored sales
* Estimating the hidden demand during stockout periods
* Training forecasting models using corrected demand
* Comparing corrected forecasts against a naive sales-based model
* Generating 30-day demand forecasts
* Identifying products at risk of stockout
* Recommending reorder quantities
* Providing the results through a FastAPI backend and interactive dashboard

---

## 📊 Key Result

DemandIQ was evaluated on a held-out test window using simulated ground-truth demand.

| Model                           | MAE on Stockout Days |      MAPE |
| ------------------------------- | -------------------: | --------: |
| Naive — Raw Sales               |      18.88 units/day |     27.8% |
| **DemandIQ — Corrected Demand** |   **8.47 units/day** | **22.7%** |

### **55.1% reduction in demand-estimation error on stockout days**

This result demonstrates how correcting censored sales observations can improve demand estimation compared with simply forecasting from observed sales.

> **Note:** The dataset is synthetic and contains known ground-truth demand specifically so the forecasting approach can be objectively evaluated.

---

## 🚀 Project Features

### 1. Stockout-Aware Demand Correction

DemandIQ identifies days where observed sales were limited by inventory availability.

Instead of treating these observations as genuine low demand, the system estimates demand using:

* Historical demand patterns
* Same-weekday observations
* Nearby uncensored periods
* Promotional activity

---

### 2. Demand Forecasting

Two models are trained using the same feature set:

**Naive model**

* Uses observed sales directly

**DemandIQ model**

* Uses corrected demand after accounting for stockouts

The models use features including:

* Day of week
* Month
* Weekend indicator
* Promotion flag
* 1-day lag
* 7-day lag
* 14-day lag
* 7-day rolling average
* 14-day rolling average
* Store
* SKU
* Product category
* Price

The forecasting engine generates a **30-day forward forecast** for store-SKU combinations.

---

### 3. Inventory Risk Alerts

DemandIQ converts forecasts into actionable inventory recommendations.

The system identifies:

* High-risk products
* Medium-risk products
* Low-risk products
* Projected stockout dates
* Current inventory
* Recommended reorder quantities

Alert severity is determined by the estimated number of days until stockout.

---

### 4. Interactive Analytics Dashboard

The frontend provides an analytics dashboard containing:

* Demand forecasting charts
* Naive vs. corrected forecast comparison
* Forecast accuracy metrics
* Stockout-day error comparison
* Alert severity distribution
* Inventory reorder alerts
* Store and SKU filters
* API connection status

---

## 🏗️ System Architecture

![DemandIQ Architecture](docs/architecture.png)

### Workflow

```text
Synthetic Retail Data
        │
        ▼
Stockout Detection
        │
        ▼
Censored Demand Correction
        │
        ▼
Feature Engineering
        │
        ├───────────────┐
        ▼               ▼
Naive Model       DemandIQ Model
        │               │
        └───────┬───────┘
                ▼
       Model Evaluation
                │
                ▼
       30-Day Forecast
                │
                ▼
       Inventory Analysis
                │
                ▼
       Reorder Alerts
                │
                ▼
        FastAPI Backend
                │
                ▼
       Interactive Dashboard
```

---

## 📁 Project Structure

```text
demandiq/
│
├── backend/
│   ├── generate_data.py      # Synthetic retail dataset generator
│   ├── database.py           # SQLite database setup and loader
│   ├── model.py              # Demand correction, forecasting and alerts
│   ├── api.py                # FastAPI REST API
│   └── requirements.txt      # Python dependencies
│
├── frontend/
│   ├── index.html            # Dashboard interface
│   ├── style.css             # Dashboard styling
│   └── app.js                # API integration and charts
│
├── data/
│   ├── retail_sales.csv      # Generated retail sales data
│   ├── demandiq.db           # SQLite database
│   ├── forecasts.json        # Forecast output
│   ├── alerts.json           # Inventory alerts
│   ├── kpi_summary.json      # KPI summary
│   └── products_list.json    # Product information
│
├── docs/
│   ├── architecture.png      # System architecture
│   ├── architecture.svg
│   ├── DemandIQ_Project_Report.docx
│   └── DemandIQ_Video_Script.docx
│
└── README.md
```

---

## 🛠️ Tech Stack

| Technology   | Purpose                              |
| ------------ | ------------------------------------ |
| Python       | Data processing and machine learning |
| Pandas       | Data manipulation                    |
| NumPy        | Numerical computation                |
| Scikit-learn | Gradient Boosting forecasting models |
| SQLite       | Local analytical database            |
| FastAPI      | REST API                             |
| Uvicorn      | API server                           |
| HTML/CSS     | Dashboard interface                  |
| JavaScript   | Frontend logic                       |
| Chart.js     | Interactive visualizations           |
| Git/GitHub   | Version control and project hosting  |

---

# ⚙️ How to Run Locally

## 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/DemandIQ.git
cd DemandIQ
```

---

## 2. Create a Virtual Environment

### Windows

```bash
python -m venv venv
venv\Scripts\activate
```

### macOS / Linux

```bash
python3 -m venv venv
source venv/bin/activate
```

---

## 3. Install Dependencies

Move into the backend directory:

```bash
cd backend
```

Install the required packages:

```bash
pip install -r requirements.txt
```

---

## 4. Generate the Dataset

Run:

```bash
python generate_data.py
```

This generates the synthetic retail dataset containing:

* Store information
* SKU information
* Product categories
* Daily sales
* Inventory levels
* Promotions
* Stockout indicators
* Simulated ground-truth demand

---

## 5. Build the Database

Run:

```bash
python database.py
```

This creates and populates the SQLite database used by the application.

---

## 6. Train the Models

Run:

```bash
python model.py
```

This performs the complete forecasting pipeline:

```text
Raw Sales
   ↓
Stockout Detection
   ↓
Demand Correction
   ↓
Feature Engineering
   ↓
Naive Model + DemandIQ Model
   ↓
Model Evaluation
   ↓
30-Day Forecast
   ↓
Inventory Alerts
```

The script also generates updated output files inside the `data/` directory.

---

## 7. Start the FastAPI Backend

From the `backend` directory:

```bash
uvicorn api:app --reload --port 8000
```

The API will be available at:

```text
http://localhost:8000
```

Interactive Swagger API documentation:

```text
http://localhost:8000/docs
```

---

## 8. Start the Dashboard

Open another terminal.

Navigate to the frontend:

```bash
cd frontend
```

Start a local web server:

```bash
python -m http.server 8080
```

Open:

```text
http://localhost:8080
```

The dashboard will connect to the FastAPI backend and display the generated forecasting and inventory analytics.

---

# 🔌 API Endpoints

DemandIQ exposes the following REST endpoints:

| Endpoint            | Description              |
| ------------------- | ------------------------ |
| `GET /`             | API health/status        |
| `GET /api/kpis`     | KPI summary              |
| `GET /api/stores`   | Store master data        |
| `GET /api/products` | Product master data      |
| `GET /api/sales`    | Historical sales         |
| `GET /api/forecast` | Demand forecasts         |
| `GET /api/alerts`   | Inventory reorder alerts |

### Example

```text
GET /api/sales?store_id=S001&sku_id=SKU001
```

```text
GET /api/forecast?store_id=S001&sku_id=SKU001
```

```text
GET /api/alerts?severity=HIGH
```

---

# 🧠 How DemandIQ Works

The central idea behind DemandIQ is **censored-demand correction**.

Suppose a product normally has demand of approximately:

```text
50 units/day
```

But the store only has:

```text
10 units available
```

The recorded sales might therefore be:

```text
Observed sales = 10
True customer demand ≈ 50
```

A traditional forecasting model may learn:

```text
Demand = 10
```

DemandIQ instead identifies the stockout condition and estimates the hidden demand:

```text
Observed Sales
      ↓
Was inventory constrained?
      ↓
     YES
      ↓
Estimate hidden demand
      ↓
Corrected Demand
      ↓
Forecast future demand
```

This allows the model to distinguish between:

**Low demand**

and

**High demand constrained by low inventory.**

---

# 📈 Model Evaluation

Because the synthetic dataset contains a `true_demand` variable, the system can objectively evaluate predictions.

The evaluation compares:

### Naive Model

```text
Observed Sales → Features → Gradient Boosting → Forecast
```

### DemandIQ Model

```text
Observed Sales
      ↓
Stockout Correction
      ↓
Corrected Demand
      ↓
Features
      ↓
Gradient Boosting
      ↓
Forecast
```

Both models are evaluated against the hidden ground-truth demand.

### Evaluation Metrics

* Mean Absolute Error (MAE)
* Mean Absolute Percentage Error (MAPE)
* Stockout-day MAE
* Overall forecast performance
* Demand estimation error reduction

---

# 📦 Inventory Optimization

DemandIQ uses the corrected forecast to estimate future inventory requirements.

For each store-SKU combination, it calculates:

```text
Current Inventory
        +
Forecasted Demand
        ↓
Projected Stockout
        ↓
Risk Classification
        ↓
Recommended Reorder Quantity
```

### Alert Levels

| Severity  | Meaning                                          |
| --------- | ------------------------------------------------ |
| 🔴 HIGH   | Projected stockout within 7 days                 |
| 🟠 MEDIUM | Projected stockout within 15 days                |
| 🟢 LOW    | Projected stockout later in the forecast horizon |

---

# 🧪 Dataset

The project uses a **synthetic retail dataset** because proprietary POS and inventory data is not publicly available for this project.

The generator intentionally creates data containing:

* Multiple stores
* Multiple SKUs
* Product categories
* Daily sales
* Inventory constraints
* Stockout events
* Promotional periods
* Product prices
* Known ground-truth demand

The known ground truth allows the forecasting models to be evaluated objectively.

The architecture can be adapted to real retail data by replacing the generated dataset with a real SQL/POS export while keeping the downstream forecasting and API pipeline.

---

# 🎯 Business Problem

Retail companies often face a difficult forecasting problem:

```text
Stockout
   ↓
Recorded sales decrease
   ↓
Forecast predicts lower demand
   ↓
Lower inventory order
   ↓
Future stockout
   ↓
Lost sales
```

DemandIQ attempts to break this cycle:

```text
Stockout
   ↓
Detect censored demand
   ↓
Estimate true demand
   ↓
Forecast corrected demand
   ↓
Predict inventory risk
   ↓
Reorder before stockout
```

### Potential Business Benefits

* Reduce stockout risk
* Improve demand visibility
* Improve inventory planning
* Reduce lost sales
* Improve reorder decisions
* Support data-driven retail operations

---

# 🔮 Future Improvements

Potential next steps for DemandIQ include:

* Real-time POS data integration
* Cloud database deployment
* Advanced time-series models
* XGBoost / LightGBM comparison
* LSTM/Transformer forecasting
* Automated reorder recommendations
* Supplier lead-time optimization
* Safety-stock optimization
* Multi-store demand transfer modeling
* Promotion-aware forecasting
* Model monitoring and drift detection
* Cloud deployment
* Authentication and role-based API access
* Production-grade database architecture

---

# 📚 Project Documentation

Additional project documentation is available in the `docs/` directory.

```text
docs/
├── architecture.png
├── architecture.svg
├── DemandIQ_Project_Report.docx
└── DemandIQ_Video_Script.docx
```

---

# 💡 What This Project Demonstrates

This project demonstrates practical skills across:

### Data Analytics

* Data generation
* Data cleaning
* Feature engineering
* KPI analysis
* Forecast evaluation

### Machine Learning

* Regression
* Gradient Boosting
* Time-based train/test splitting
* Forecasting
* Model comparison
* Error analysis

### Data Engineering

* SQLite database
* Data pipelines
* JSON outputs
* Structured data processing

### Backend Development

* REST API development
* FastAPI
* API documentation
* Database integration

### Data Visualization

* Interactive dashboard
* Forecast charts
* KPI cards
* Inventory alerts
* Model comparison

### Software Engineering

* Modular project structure
* Git/GitHub
* Virtual environments
* Reproducible local setup

---

# 👨‍💻 Author

**Himanshu Patil**

B.Tech Computer Science & Engineering — AI & ML

Interested in:

* Data Analytics
* Machine Learning
* Python
* SQL
* Business Intelligence
* AI/ML Applications

**LinkedIn:**
https://linkedin.com/in/himanshu-patil-2b6a9b256

**GitHub:**
https://github.com/himanshujagdishpatil914

---

# ⭐ If You Find This Project Interesting

Feel free to explore the code, experiment with the forecasting pipeline, and suggest improvements.

**DemandIQ — Turning stockout-limited sales into actionable demand intelligence.**
