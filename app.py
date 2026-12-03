
from pathlib import Path
import logging
import warnings

import joblib
import numpy as np
import pandas as pd
from flask import Flask, jsonify, render_template, request

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "model.pkl"

app = Flask(__name__, template_folder="template")

logging.basicConfig(level=logging.INFO)

# Load ML Model
model = None

try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = joblib.load(MODEL_PATH)

    print("\n" + "=" * 40)
    print("MODEL LOADED SUCCESSFULLY!")
    print("Model:", type(model).__name__)
    print("=" * 40)

except Exception as error:
    print("MODEL LOADING ERROR:", error)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/predict", methods=["POST"])
def predict():

    if model is None:
        return jsonify({
            "success": False,
            "error": "Model is not loaded."
        }), 500

    try:
        data = request.get_json(silent=True) or {}

        required = [
            "type",
            "amount",
            "oldbalanceOrg",
            "newbalanceOrig",
            "oldbalanceDest",
            "newbalanceDest"
        ]

        missing = [
            col for col in required
            if col not in data or data[col] == ""
        ]

        if missing:
            return jsonify({
                "success": False,
                "error": "Please fill all fields."
            }), 400

        values = [
            float(data["type"]),
            float(data["amount"]),
            float(data["oldbalanceOrg"]),
            float(data["newbalanceOrig"]),
            float(data["oldbalanceDest"]),
            float(data["newbalanceDest"])
        ]

        if not np.all(np.isfinite(values)):
            return jsonify({
                "success": False,
                "error": "Enter valid numeric values."
            }), 400

        if any(value < 0 for value in values[1:]):
            return jsonify({
                "success": False,
                "error": "Amount and balances cannot be negative."
            }), 400

        columns = [
            "type",
            "amount",
            "oldbalanceOrg",
            "newbalanceOrig",
            "oldbalanceDest",
            "newbalanceDest"
        ]

        input_data = pd.DataFrame(
            [values],
            columns=columns
        )

        prediction = int(model.predict(input_data)[0])

        probability = None

        if hasattr(model, "predict_proba"):
            probabilities = model.predict_proba(input_data)[0]
            classes = list(model.classes_)

            if 1 in classes:
                probability = round(
                    float(probabilities[classes.index(1)]) * 100,
                    2
                )

        result = {
            "success": True,
            "prediction": prediction,
            "label": (
                "Fraudulent transaction"
                if prediction == 1
                else "Legitimate transaction"
            ),
            "probability": probability
        }

        return jsonify(result)

    except (TypeError, ValueError) as error:
        return jsonify({
            "success": False,
            "error": f"Invalid input: {error}"
        }), 400

    except Exception:
        logging.exception("Prediction failed")

        return jsonify({
            "success": False,
            "error": "Prediction failed. Check model input format."
        }), 500


if __name__ == "__main__":
    app.run(debug=True)
