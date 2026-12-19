"""Churn-risk model (Gantt task 21).

Target definition
-----------------
The data has no churn label, so one is built from behaviour:

* Pick a cutoff date = latest order date in the data minus HORIZON_DAYS (default 90).
* Features are computed only from orders on or before the cutoff.
* A customer who made at least one valid (not cancelled/refunded) purchase before the cutoff
  is labelled **churned = 1** if they made no valid purchase in the HORIZON_DAYS after it.

To score customers today, the same features are computed on all orders, and the model
estimates the probability of no purchase in the next HORIZON_DAYS.

Two candidate models are trained (logistic regression and random forest, both with balanced
class weights) and compared on a stratified 25% hold-out with two baselines: "churn if
recency > 90 days" and "everyone churns". The model with the best ROC AUC is refitted on all
labelled customers.

Why ROC AUC and not F1: in the real Kaggle data about 97% of customers do not buy again
within 90 days. Predicting "everyone churns" then scores an F1 of about 0.98 on the churn
class while being useless. ROC AUC, balanced accuracy and macro F1 are not fooled by that,
so they decide; F1 for the churn class is still reported because the spec asks for it.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from app.pipeline.features import customer_features
from app.pipeline.standardize import CANCELLED_STATUSES

HORIZON_DAYS = 90
FEATURES = [
    "recency",
    "frequency",
    "monetary",
    "avg_order_value",
    "tenure_days",
    "total_items",
    "distinct_categories",
    "cancellation_rate",
]
MIN_CUSTOMERS = 100
MIN_PER_CLASS = 10
RANDOM_STATE = 42


class InsufficientDataError(ValueError):
    pass


@dataclass
class TrainingResult:
    model: Pipeline
    algorithm: str
    cutoff_date: pd.Timestamp
    horizon_days: int
    n_customers: int
    churn_rate: float
    metrics: dict
    feature_importance: list[dict]


def build_training_set(records: pd.DataFrame, horizon_days: int = HORIZON_DAYS) -> tuple[pd.DataFrame, pd.Timestamp]:
    df = records.dropna(subset=["order_date"]).copy()
    df["order_date"] = pd.to_datetime(df["order_date"])
    max_date = df["order_date"].max().normalize()
    cutoff = max_date - pd.Timedelta(days=horizon_days)
    history = df[df["order_date"] <= cutoff]
    if history.empty:
        raise InsufficientDataError(f"Need more than {horizon_days} days of order history to build a churn label.")
    feats = customer_features(history, snapshot=cutoff + pd.Timedelta(days=1))
    feats = feats[feats["frequency"] > 0]
    future = df[(df["order_date"] > cutoff) & ~df["order_status"].isin(CANCELLED_STATUSES)]
    returning = set(future["customer_id"].dropna())
    feats["churned"] = (~feats["customer_id"].isin(returning)).astype(int)
    return feats.reset_index(drop=True), cutoff


def _prep(X: pd.DataFrame) -> pd.DataFrame:
    X = X[FEATURES].astype(float).fillna(0)
    return X


def _log_cols(X):
    X = X.copy()
    for col in ("recency", "frequency", "monetary", "avg_order_value", "tenure_days", "total_items"):
        X[col] = np.log1p(X[col].clip(lower=0))
    return X


def _candidates() -> dict[str, Pipeline]:
    logreg = Pipeline([
        ("log", FunctionTransformer(_log_cols)),
        ("scale", ColumnTransformer([("num", StandardScaler(), FEATURES)])),
        ("clf", LogisticRegression(class_weight="balanced", max_iter=1000)),
    ])
    forest = Pipeline([
        ("clf", RandomForestClassifier(
            n_estimators=300, min_samples_leaf=5, class_weight="balanced",
            n_jobs=-1, random_state=RANDOM_STATE,
        )),
    ])
    return {"logistic_regression": logreg, "random_forest": forest}


def _scores(y_true, y_pred, y_prob=None) -> dict:
    out = {
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
        "f1_macro": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
    }
    if y_prob is not None and len(set(y_true)) > 1:
        out["roc_auc"] = round(float(roc_auc_score(y_true, y_prob)), 4)
        out["pr_auc"] = round(float(average_precision_score(y_true, y_prob)), 4)
    return out


def train(records: pd.DataFrame, horizon_days: int = HORIZON_DAYS) -> TrainingResult:
    data, cutoff = build_training_set(records, horizon_days)
    n = len(data)
    pos = int(data["churned"].sum())
    if n < MIN_CUSTOMERS:
        raise InsufficientDataError(f"Need at least {MIN_CUSTOMERS} customers with purchases before {cutoff.date()}; found {n}.")
    if pos < MIN_PER_CLASS or n - pos < MIN_PER_CLASS:
        raise InsufficientDataError(
            f"Need at least {MIN_PER_CLASS} churned and {MIN_PER_CLASS} returning customers; found {pos} and {n - pos}."
        )

    X, y = _prep(data), data["churned"].to_numpy()
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, stratify=y, random_state=RANDOM_STATE)

    metrics: dict = {
        "evaluation": "stratified 25% hold-out",
        "train_customers": int(len(X_tr)),
        "test_customers": int(len(X_te)),
        "selection_metric": "roc_auc",
        "test_churn_rate": round(float(y_te.mean()), 4),
        "baseline_recency_rule": _scores(y_te, (X_te["recency"] > 90).astype(int).to_numpy()),
        "baseline_everyone_churns": _scores(y_te, np.ones_like(y_te)),
        "models": {},
    }
    best_name, best_auc, fitted = None, -1.0, {}
    for name, pipe in _candidates().items():
        pipe.fit(X_tr, y_tr)
        prob = pipe.predict_proba(X_te)[:, 1]
        s = _scores(y_te, (prob >= 0.5).astype(int), prob)
        metrics["models"][name] = s
        fitted[name] = pipe
        if s["roc_auc"] > best_auc:
            best_name, best_auc = name, s["roc_auc"]
    metrics["selected_model"] = best_name

    imp = permutation_importance(fitted[best_name], X_te, y_te, scoring="roc_auc", n_repeats=5, random_state=RANDOM_STATE)
    importance = sorted(
        ({"feature": f, "importance": round(float(m), 4)} for f, m in zip(FEATURES, imp.importances_mean)),
        key=lambda d: -d["importance"],
    )

    final = _candidates()[best_name]
    final.fit(X, y)
    return TrainingResult(
        model=final,
        algorithm=best_name,
        cutoff_date=cutoff,
        horizon_days=horizon_days,
        n_customers=n,
        churn_rate=round(pos / n, 4),
        metrics=metrics,
        feature_importance=importance,
    )


def predict(model: Pipeline, customers: pd.DataFrame) -> np.ndarray:
    """customers has the FEATURES columns (as stored in the customers table)."""
    if customers.empty:
        return np.array([])
    return model.predict_proba(_prep(customers))[:, 1]
