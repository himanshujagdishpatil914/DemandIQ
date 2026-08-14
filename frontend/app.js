const API_BASE = window.DEMANDIQ_API_BASE || "http://localhost:8000";

const state = { stores: [], products: [], selectedStore: null, selectedSku: null };
let forecastChart, errorChart, severityChart;

const teal = "#19D6B5", amber = "#F5A623", red = "#FF5C5C", dim = "#55698C", grid = "#1A2740";

Chart.defaults.font.family = "'Inter', sans-serif";
Chart.defaults.color = "#8CA0BE";

async function getJSON(path) {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(`${path} -> ${res.status}`);
  return res.json();
}

async function init() {
  try {
    const [kpis, stores, products] = await Promise.all([
      getJSON("/api/kpis"),
      getJSON("/api/stores"),
      getJSON("/api/products"),
    ]);
    state.stores = stores;
    state.products = products;

    renderKpis(kpis);
    populateFilters();
    document.getElementById("severity-filter").addEventListener("change", loadAlerts);
    document.getElementById("store-select").addEventListener("change", onFilterChange);
    document.getElementById("sku-select").addEventListener("change", onFilterChange);

    state.selectedStore = stores[0]?.store_id;
    state.selectedSku = products[0]?.sku_id;
    document.getElementById("store-select").value = state.selectedStore;
    document.getElementById("sku-select").value = state.selectedSku;

    await Promise.all([loadForecast(), loadErrorChart(kpis), loadAlerts()]);
  } catch (err) {
    document.querySelector(".live-pill").innerHTML = `<span class="dot" style="background:#FF5C5C;box-shadow:0 0 8px #FF5C5C"></span>API unreachable — start backend`;
    document.querySelector(".live-pill").style.color = "#FF5C5C";
    console.error("DemandIQ dashboard init failed. Is the FastAPI backend running on :8000?", err);
  }
}

function renderKpis(kpis) {
  document.getElementById("model-version").textContent = kpis.model_version;
  document.getElementById("data-through").textContent = kpis.dataset.date_range[1];

  const reduction = kpis.headline_kpi.stockout_day_demand_error_reduction_pct;
  document.getElementById("kpi-error-reduction").textContent = `${reduction}%`;
  document.getElementById("kpi-stockout-rate").textContent = `${kpis.dataset.overall_stockout_day_rate_pct}%`;
  document.getElementById("kpi-mape").textContent = `${kpis.model_evaluation.corrected.mape_vs_true_demand}%`;
  document.getElementById("kpi-alerts").textContent = kpis.alerts.high_severity;
}

function populateFilters() {
  const storeSel = document.getElementById("store-select");
  storeSel.innerHTML = state.stores.map(s => `<option value="${s.store_id}">${s.store_id} — ${s.city}</option>`).join("");

  const skuSel = document.getElementById("sku-select");
  skuSel.innerHTML = state.products.map(p => `<option value="${p.sku_id}">${p.sku_id} — ${p.product_name}</option>`).join("");
}

function onFilterChange() {
  state.selectedStore = document.getElementById("store-select").value;
  state.selectedSku = document.getElementById("sku-select").value;
  loadForecast();
}

async function loadForecast() {
  const { selectedStore, selectedSku } = state;
  const [history, forecast] = await Promise.all([
    getJSON(`/api/sales?store_id=${selectedStore}&sku_id=${selectedSku}&days=90`),
    getJSON(`/api/forecast?store_id=${selectedStore}&sku_id=${selectedSku}`),
  ]);

  const histLabels = history.map(r => r.date);
  const histVals = history.map(r => r.observed_sales);
  const fcLabels = forecast.map(r => r.date);
  const naiveVals = forecast.map(r => r.forecast_naive);
  const corrVals = forecast.map(r => r.forecast_corrected);

  const labels = [...histLabels, ...fcLabels];
  const observedSeries = [...histVals, ...Array(fcLabels.length).fill(null)];
  const naiveSeries = [...Array(histLabels.length).fill(null), ...naiveVals];
  const corrSeries = [...Array(histLabels.length).fill(null), ...corrVals];

  const ctx = document.getElementById("forecast-chart");
  if (forecastChart) forecastChart.destroy();
  forecastChart = new Chart(ctx, {
    type: "line",
    data: {
      labels,
      datasets: [
        { label: "Observed sales", data: observedSeries, borderColor: dim, backgroundColor: "transparent", borderWidth: 1.5, pointRadius: 0, tension: 0.25 },
        { label: "Naive forecast", data: naiveSeries, borderColor: amber, backgroundColor: "transparent", borderWidth: 2, pointRadius: 0, borderDash: [4, 3], tension: 0.25 },
        { label: "DemandIQ corrected forecast", data: corrSeries, borderColor: teal, backgroundColor: "rgba(25,214,181,0.08)", borderWidth: 2.5, pointRadius: 0, fill: true, tension: 0.25 },
      ],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      interaction: { mode: "index", intersect: false },
      scales: {
        x: { grid: { color: grid }, ticks: { maxTicksLimit: 10, font: { family: "JetBrains Mono", size: 10 } } },
        y: { grid: { color: grid }, ticks: { font: { family: "JetBrains Mono", size: 10 } }, title: { display: true, text: "Units / day", color: "#55698C", font: { size: 11 } } },
      },
    },
  });
}

function loadErrorChart(kpis) {
  const ctx = document.getElementById("error-chart");
  if (errorChart) errorChart.destroy();
  errorChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels: ["Naive model", "DemandIQ corrected"],
      datasets: [{
        data: [kpis.headline_kpi.naive_mae_on_stockout_days, kpis.headline_kpi.corrected_mae_on_stockout_days],
        backgroundColor: [amber, teal],
        borderRadius: 6,
        maxBarThickness: 70,
      }],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, ticks: { font: { family: "JetBrains Mono", size: 11 } } },
        y: { grid: { color: grid }, title: { display: true, text: "MAE (units/day) vs. true demand", color: "#55698C", font: { size: 11 } } },
      },
    },
  });
}

async function loadAlerts() {
  const severity = document.getElementById("severity-filter").value;
  const alerts = await getJSON(`/api/alerts${severity ? `?severity=${severity}` : ""}`);

  const body = document.getElementById("alerts-body");
  body.innerHTML = alerts.slice(0, 25).map(a => `
    <tr>
      <td><span class="badge badge-${a.severity}">${a.severity}</span></td>
      <td>${a.store_id}</td>
      <td>${a.sku_id}</td>
      <td style="font-family:'Inter',sans-serif;color:#EAF0F7">${a.product_name}</td>
      <td>${a.current_on_hand}</td>
      <td>${a.projected_stockout_date}</td>
      <td>${a.recommended_reorder_qty.toLocaleString()}</td>
    </tr>
  `).join("");

  renderSeverityChart(alerts);
}

function renderSeverityChart(alerts) {
  const counts = { HIGH: 0, MEDIUM: 0, LOW: 0 };
  alerts.forEach(a => counts[a.severity]++);

  const ctx = document.getElementById("severity-chart");
  if (severityChart) severityChart.destroy();
  severityChart = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: ["High", "Medium", "Low"],
      datasets: [{
        data: [counts.HIGH, counts.MEDIUM, counts.LOW],
        backgroundColor: [red, amber, teal],
        borderColor: "#111A2C",
        borderWidth: 3,
      }],
    },
    options: {
      responsive: true,
      plugins: { legend: { position: "bottom", labels: { boxWidth: 10, font: { size: 11 } } } },
      cutout: "68%",
    },
  });
}

init();
