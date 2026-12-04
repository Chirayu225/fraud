import os
import time
import math
import pickle
import pickletools
import numpy as np
import xgboost as xgb
from flask import Flask, render_template, request, jsonify

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
if not os.path.exists(os.path.join(TEMPLATE_DIR, "index.html")):
    TEMPLATE_DIR = BASE_DIR

STATIC_DIR = os.path.join(BASE_DIR, "static")
if not os.path.exists(STATIC_DIR):
    STATIC_DIR = BASE_DIR

app = Flask(
    __name__,
    template_folder=TEMPLATE_DIR,
    static_folder=STATIC_DIR,
)

FEATURE_ORDER = [
    "amount",
    "oldbalanceOrg",
    "newbalanceOrig",
    "oldbalanceDest",
    "newbalanceDest",
]

MODEL_CANDIDATES = [
    os.path.join(BASE_DIR, "model.json"),
    os.path.join(BASE_DIR, "model.ubj"),
    os.path.join(BASE_DIR, "model.pkl"),
    os.path.join(BASE_DIR, "model (1).pkl"),
]

model = None
model_load_error = None
loaded_model_file = None


def load_booster_from_corrupted_pkl(raw_bytes):
    """Extract the portable Model UBJ payload from an XGBoost pickle file."""
    blob = None
    for op, arg, _ in pickletools.genops(raw_bytes):
        if op.name in ("BINBYTES", "BINBYTES8") and isinstance(arg, (bytes, bytearray)):
            blob = arg
            break

    if blob is None:
        raise ValueError("No serialized XGBoost buffer found inside pickle.")

    marker = b"L\x00\x00\x00\x00\x00\x00\x00\x05Model{"
    m_pos = blob.find(marker)
    if m_pos == -1:
        raise ValueError("Portable Model section not found in XGBoost buffer.")

    # Slice from '{' after 'Model' up to before the outer closing '}'
    model_ubj = blob[m_pos + len(marker) - 1 : -1]
    booster = xgb.Booster()
    booster.load_model(bytearray(model_ubj))
    return booster


def load_model():
    global model, model_load_error, loaded_model_file
    model_path = next((p for p in MODEL_CANDIDATES if os.path.exists(p)), None)

    if not model_path:
        model_load_error = "Model file not found. Place 'model.pkl' or 'model (1).pkl' in the project root."
        return

    try:
        if model_path.endswith((".json", ".ubj")):
            booster = xgb.Booster()
            booster.load_model(model_path)
            model = booster
        else:
            with open(model_path, "rb") as f:
                raw_bytes = f.read()
            try:
                model = pickle.loads(raw_bytes)
            except Exception:
                model = load_booster_from_corrupted_pkl(raw_bytes)

        loaded_model_file = os.path.basename(model_path)
        model_load_error = None
    except Exception as exc:
        model = None
        model_load_error = f"Failed to load {os.path.basename(model_path)}: {str(exc)}"


load_model()


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({
        "status": "ok" if model is not None else "error",
        "model_loaded": model is not None,
        "model_file": loaded_model_file,
        "model_type": type(model).__name__ if model is not None else None,
        "features": FEATURE_ORDER,
        "error": model_load_error,
    }), 200 if model is not None else 500


@app.route("/api/predict", methods=["POST"])
def predict():
    if model is None:
        return jsonify({"error": model_load_error or "Model is not loaded."}), 500

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Invalid JSON request body."}), 400

    if "features" in payload and isinstance(payload["features"], list):
        if len(payload["features"]) != len(FEATURE_ORDER):
            return jsonify({
                "error": f"Expected {len(FEATURE_ORDER)} features: {', '.join(FEATURE_ORDER)}"
            }), 400
        raw_values = payload["features"]
    else:
        missing = [name for name in FEATURE_ORDER if name not in payload]
        if missing:
            return jsonify({
                "error": f"Missing required field(s): {', '.join(missing)}"
            }), 400
        raw_values = [payload[name] for name in FEATURE_ORDER]

    parsed_values = []
    for name, val in zip(FEATURE_ORDER, raw_values):
        try:
            num = float(val)
        except (TypeError, ValueError):
            return jsonify({"error": f"'{name}' must be a valid number."}), 400
        if math.isnan(num) or math.isinf(num) or num < 0:
            return jsonify({"error": f"'{name}' must be a non-negative finite number."}), 400
        parsed_values.append(num)

    try:
        start_time = time.perf_counter()
        X_input = np.array([parsed_values], dtype=np.float32)

        if isinstance(model, xgb.Booster):
            dmatrix = xgb.DMatrix(X_input, feature_names=FEATURE_ORDER)
            fraud_prob_raw = float(model.predict(dmatrix)[0])
            raw_pred = 1 if fraud_prob_raw >= 0.5 else 0
            legit_prob = round((1.0 - fraud_prob_raw) * 100, 2)
            fraud_prob = round(fraud_prob_raw * 100, 2)
        else:
            raw_pred = int(model.predict(X_input)[0])
            probs = model.predict_proba(X_input)[0]
            legit_prob = round(float(probs[0]) * 100, 2)
            fraud_prob = round(float(probs[1]) * 100, 2)

        if fraud_prob >= 70:
            risk_level = "High Risk"
        elif fraud_prob >= 35:
            risk_level = "Medium Risk"
        else:
            risk_level = "Low Risk"

        amount, old_org, new_org, old_dest, new_dest = parsed_values
        latency_ms = round((time.perf_counter() - start_time) * 1000, 2)

        return jsonify({
            "is_fraud": raw_pred,
            "label": "Fraudulent Transaction" if raw_pred == 1 else "Legitimate Transaction",
            "fraud_probability": fraud_prob,
            "legit_probability": legit_prob,
            "risk_level": risk_level,
            "telemetry": {
                "amount": round(amount, 2),
                "orig_delta": round(new_org - old_org, 2),
                "dest_delta": round(new_dest - old_dest, 2),
            },
            "latency_ms": latency_ms,
        })
    except Exception as exc:
        return jsonify({"error": f"Prediction failed: {str(exc)}"}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)