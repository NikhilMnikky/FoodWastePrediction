from datetime import datetime
import os, joblib
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer

MODEL_PATH = os.path.join(os.path.dirname(__file__), "surplus_model.joblib")

def train_model():
    # Demonstration training data. Replace with verified historical partner data for deployment.
    rng = np.random.default_rng(42)
    n = 800
    weekday = rng.integers(0, 7, n)
    temperature = rng.uniform(18, 40, n)
    footfall = rng.integers(20, 500, n)
    stock = rng.uniform(10, 250, n)
    event = rng.integers(0, 2, n)
    noise = rng.normal(0, 5, n)
    y = np.maximum(0, stock * 0.22 + footfall * 0.045 + event * 12
                   + np.maximum(temperature - 30, 0) * 0.7
                   + np.where(weekday >= 5, 5, 0) + noise)
    X = np.column_stack([weekday, temperature, footfall, stock, event])
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=.2, random_state=42)
    model = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("rf", RandomForestRegressor(n_estimators=140, max_depth=10, random_state=42))
    ])
    model.fit(X_train, y_train)
    mae = mean_absolute_error(y_test, model.predict(X_test))
    joblib.dump({"model": model, "mae": float(mae)}, MODEL_PATH)
    return mae

def predict_surplus(payload):
    if not os.path.exists(MODEL_PATH):
        train_model()
    saved = joblib.load(MODEL_PATH)
    values = [
        int(payload.get("weekday", datetime.utcnow().weekday())),
        float(payload.get("temperature", 28)),
        float(payload.get("footfall", 150)),
        float(payload.get("stock", payload.get("quantityKg", 50))),
        int(bool(payload.get("event", False)))
    ]
    prediction = max(0.0, float(saved["model"].predict([values])[0]))
    return {
        "predictedKg": round(prediction, 1),
        "model": "RandomForestRegressor",
        "validationMAE": round(saved["mae"], 2),
        "trainingNote": "Trained on generated demonstration data; retrain with verified historical partner data before real deployment."
    }

def explain_surplus(payload):
    reasons = []
    footfall = float(payload.get("footfall", 150))
    stock = float(payload.get("stock", payload.get("quantityKg", 50)))
    temp = float(payload.get("temperature", 28))
    if footfall > 250: reasons.append("Higher expected customer footfall can increase unsold prepared-food volume.")
    if stock > 100: reasons.append("Higher available stock increases the amount potentially left unsold.")
    if temp > 30: reasons.append("Hot weather can affect demand and safe storage time; verify temperature controls.")
    if not reasons: reasons.append("The estimate is influenced by the supplied stock, footfall, weekday and temperature inputs.")
    return reasons
