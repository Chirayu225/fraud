
from pathlib import Path
import json
import logging
import math
import struct

from flask import Flask, jsonify, render_template, request

BASE_DIR = Path(__file__).resolve().parent
TREE_MODEL_PATH = BASE_DIR / "model_tree.json"
REQUIRED_FIELDS = (
    "type",
    "amount",
    "oldbalanceOrg",
    "newbalanceOrig",
    "oldbalanceDest",
    "newbalanceDest",
)

app = Flask(__name__, template_folder="template", static_folder="static")

logging.basicConfig(level=logging.INFO)


class PureDecisionTreeModel:
    """Pure-Python evaluator for an exported scikit-learn DecisionTreeClassifier."""

    def __init__(self, tree_data: dict) -> None:
        self.classes = tree_data["classes"]
        self.children_left = tree_data["children_left"]
        self.children_right = tree_data["children_right"]
        self.feature = tree_data["feature"]
        self.threshold = tree_data["threshold"]
        self.value = tree_data["value"]

    @staticmethod
    def _to_float32(val: float) -> float:
        # Match scikit-learn's internal float32 casting before threshold comparison.
        try:
            return struct.unpack("f", struct.pack("f", val))[0]
        except OverflowError:
            return math.inf if val > 0 else -math.inf

    def predict_one(self, values: list[float]) -> tuple[int, float | None]:
        node = 0
        while self.children_left[node] != -1:
            feat_idx = self.feature[node]
            if self._to_float32(values[feat_idx]) <= self.threshold[node]:
                node = self.children_left[node]
            else:
                node = self.children_right[node]

        counts = self.value[node]
        total = sum(counts)
        best_idx = max(range(len(counts)), key=lambda idx: counts[idx])
        prediction = int(self.classes[best_idx])

        probability = None
        if total > 0 and 1 in self.classes:
            fraud_idx = self.classes.index(1)
            probability = round((counts[fraud_idx] / total) * 100.0, 2)

        return prediction, probability


def load_model() -> PureDecisionTreeModel | None:
    try:
        with TREE_MODEL_PATH.open("r", encoding="utf-8") as f:
            tree_data = json.load(f)
        loaded = PureDecisionTreeModel(tree_data)
        logging.info("Model loaded successfully (%s)", tree_data.get("model_name", "DecisionTree"))
        return loaded
    except Exception as error:
        logging.exception("MODEL LOADING ERROR: %s", error)
        return None


model = load_model()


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

        missing = [
            col for col in REQUIRED_FIELDS
            if col not in data or data[col] == ""
        ]
        if missing:
            return jsonify({
                "success": False,
                "error": "Please fill all fields."
            }), 400

        values = [float(data[col]) for col in REQUIRED_FIELDS]

        if not all(math.isfinite(val) for val in values):
            return jsonify({
                "success": False,
                "error": "Enter valid numeric values."
            }), 400

        if any(value < 0 for value in values[1:]):
            return jsonify({
                "success": False,
                "error": "Amount and balances cannot be negative."
            }), 400

        prediction, probability = model.predict_one(values)

        return jsonify({
            "success": True,
            "prediction": prediction,
            "label": (
                "Fraudulent transaction"
                if prediction == 1
                else "Legitimate transaction"
            ),
            "probability": probability
        })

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
