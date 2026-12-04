const FIELDS = [
  "amount",
  "oldbalanceOrg",
  "newbalanceOrig",
  "oldbalanceDest",
  "newbalanceDest",
];

const HISTORY_KEY = "shieldguard_history_v1";

const PRESETS = {
  safe: {
    amount: 1850.5,
    oldbalanceOrg: 45000.0,
    newbalanceOrig: 43149.5,
    oldbalanceDest: 12000.0,
    newbalanceDest: 13850.5,
  },
  fraud: {
    amount: 450000.0,
    oldbalanceOrg: 450000.0,
    newbalanceOrig: 0.0,
    oldbalanceDest: 0.0,
    newbalanceDest: 0.0,
  },
};

const el = {
  statusBadge: document.getElementById("api-status-badge"),
  statusText: document.getElementById("status-text"),
  form: document.getElementById("predict-form"),
  predictBtn: document.getElementById("predict-btn"),
  resetBtn: document.getElementById("reset-btn"),
  presetSafeBtn: document.getElementById("preset-safe-btn"),
  presetFraudBtn: document.getElementById("preset-fraud-btn"),
  liveOrigDelta: document.getElementById("live-orig-delta"),
  liveDestDelta: document.getElementById("live-dest-delta"),
  errorBox: document.getElementById("error-box"),
  resultEmpty: document.getElementById("result-empty"),
  resultContent: document.getElementById("result-content"),
  verdictCard: document.getElementById("verdict-card"),
  verdictIcon: document.getElementById("verdict-icon"),
  verdictTitle: document.getElementById("verdict-title"),
  verdictSubtitle: document.getElementById("verdict-subtitle"),
  riskBadge: document.getElementById("risk-badge"),
  latencyBadge: document.getElementById("latency-badge"),
  fraudProbText: document.getElementById("fraud-prob-text"),
  fraudProbBar: document.getElementById("fraud-prob-bar"),
  legitProbText: document.getElementById("legit-prob-text"),
  legitProbBar: document.getElementById("legit-prob-bar"),
  telemetryOrig: document.getElementById("telemetry-orig"),
  telemetryDest: document.getElementById("telemetry-dest"),
  historyList: document.getElementById("history-list"),
  clearHistoryBtn: document.getElementById("clear-history-btn"),
};

function formatCurrency(num) {
  const sign = num < 0 ? "-" : num > 0 ? "+" : "";
  return `${sign}$${Math.abs(num).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function updateLiveDeltas() {
  const oldOrg = parseFloat(document.getElementById("oldbalanceOrg").value) || 0;
  const newOrg = parseFloat(document.getElementById("newbalanceOrig").value) || 0;
  const oldDest = parseFloat(document.getElementById("oldbalanceDest").value) || 0;
  const newDest = parseFloat(document.getElementById("newbalanceDest").value) || 0;

  el.liveOrigDelta.textContent = formatCurrency(newOrg - oldOrg);
  el.liveDestDelta.textContent = formatCurrency(newDest - oldDest);
}

function showError(msg) {
  el.errorBox.textContent = msg;
  el.errorBox.classList.remove("hidden");
}

function clearError() {
  el.errorBox.textContent = "";
  el.errorBox.classList.add("hidden");
}

function setLoading(loading) {
  el.predictBtn.disabled = loading;
  el.predictBtn.querySelector(".btn-text").textContent = loading
    ? "Analyzing..."
    : "Analyze Transaction";
  el.predictBtn.querySelector(".spinner").classList.toggle("hidden", !loading);
}

function fillValues(obj) {
  FIELDS.forEach((field) => {
    document.getElementById(field).value = obj[field];
  });
  updateLiveDeltas();
  clearError();
}

function renderResult(data) {
  el.resultEmpty.classList.add("hidden");
  el.resultContent.classList.remove("hidden");

  const isFraud = data.is_fraud === 1;
  el.verdictCard.classList.remove("safe", "fraud");
  el.verdictCard.classList.add(isFraud ? "fraud" : "safe");

  el.verdictIcon.textContent = isFraud ? "!" : "✓";
  el.verdictTitle.textContent = data.label;
  el.verdictSubtitle.textContent = `Model Output: isFraud = ${data.is_fraud}`;
  el.riskBadge.textContent = data.risk_level;

  el.latencyBadge.textContent = `${data.latency_ms} ms`;
  el.latencyBadge.classList.remove("hidden");

  el.fraudProbText.textContent = `${data.fraud_probability}%`;
  el.fraudProbBar.style.width = `${data.fraud_probability}%`;

  el.legitProbText.textContent = `${data.legit_probability}%`;
  el.legitProbBar.style.width = `${data.legit_probability}%`;

  el.telemetryOrig.textContent = formatCurrency(data.telemetry.orig_delta);
  el.telemetryDest.textContent = formatCurrency(data.telemetry.dest_delta);
}

function getHistory() {
  try {
    return JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
  } catch {
    return [];
  }
}

function saveHistory(inputs, result) {
  const list = getHistory();
  list.unshift({
    inputs,
    is_fraud: result.is_fraud,
    fraud_probability: result.fraud_probability,
  });
  localStorage.setItem(HISTORY_KEY, JSON.stringify(list.slice(0, 8)));
  renderHistory();
}

function renderHistory() {
  const list = getHistory();
  el.historyList.innerHTML = "";

  if (list.length === 0) {
    el.historyList.innerHTML = `<li class="history-empty">No transactions analyzed yet.</li>`;
    return;
  }

  list.forEach((item) => {
    const li = document.createElement("li");
    li.className = "history-item";
    const isFraud = item.is_fraud === 1;
    li.innerHTML = `
      <span class="history-meta">$${Number(item.inputs.amount).toLocaleString()}</span>
      <span class="history-tag ${isFraud ? "fraud" : "safe"}">
        ${isFraud ? "Fraud" : "Safe"} · ${item.fraud_probability}%
      </span>
    `;
    li.addEventListener("click", () => fillValues(item.inputs));
    el.historyList.appendChild(li);
  });
}

async function checkHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    el.statusBadge.classList.remove("online", "offline");
    if (res.ok && data.model_loaded) {
      el.statusBadge.classList.add("online");
      el.statusText.textContent = "Model Online";
    } else {
      el.statusBadge.classList.add("offline");
      el.statusText.textContent = "Model Error";
      showError(data.error || "Model could not be loaded.");
    }
  } catch {
    el.statusBadge.classList.remove("online");
    el.statusBadge.classList.add("offline");
    el.statusText.textContent = "API Offline";
  }
}

el.form.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearError();

  const payload = {};
  for (const field of FIELDS) {
    const raw = document.getElementById(field).value.trim();
    const num = Number(raw);
    if (raw === "" || Number.isNaN(num) || num < 0) {
      showError(`Please enter a valid non-negative number for "${field}".`);
      return;
    }
    payload[field] = num;
  }

  setLoading(true);
  try {
    const res = await fetch("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();

    if (!res.ok) {
      showError(data.error || "Prediction failed.");
      return;
    }

    renderResult(data);
    saveHistory(payload, data);
  } catch {
    showError("Network error while contacting /api/predict.");
  } finally {
    setLoading(false);
  }
});

FIELDS.forEach((field) => {
  document.getElementById(field).addEventListener("input", updateLiveDeltas);
});

el.presetSafeBtn.addEventListener("click", () => fillValues(PRESETS.safe));
el.presetFraudBtn.addEventListener("click", () => fillValues(PRESETS.fraud));

el.resetBtn.addEventListener("click", () => {
  el.form.reset();
  updateLiveDeltas();
  clearError();
});

el.clearHistoryBtn.addEventListener("click", () => {
  localStorage.removeItem(HISTORY_KEY);
  renderHistory();
});

renderHistory();
checkHealth();