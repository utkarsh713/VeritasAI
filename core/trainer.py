"""Reproducible training pipeline: TF-IDF + Logistic Regression.

* fixed random seed, stratified train/test split;
* **duplicates removed before the split** and the vectoriser is fitted inside a
  scikit-learn ``Pipeline`` on the training fold only → no data leakage;
* optional removal of publisher boilerplate such as "WASHINGTON (Reuters) -"
  that otherwise lets a model "cheat" on popular public datasets;
* reports accuracy / precision / recall / F1 / confusion matrix measured on the
  held-out test split and stores them next to the model.

No dataset is bundled (the original project had none).  Supply a labelled CSV.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix,
                             f1_score, precision_score, recall_score)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from core.text_processor import clean_text

SEED = 42
FAKE_LABELS = {"fake", "false", "1", "unreliable", "misinformation", "0.0_fake"}
PUBLISHER_MARKERS = re.compile(
    r"^\s*(?:[A-Z][A-Za-z .,'-]{2,40}\s*\((?:Reuters|AP|AFP|PTI|IANS)\)\s*[-–—]\s*)", re.MULTILINE)


def _to_binary(series: pd.Series, fake_values: Optional[set] = None) -> pd.Series:
    """Map arbitrary labels to 1 = fake, 0 = real."""
    fv = {str(v).strip().lower() for v in (fake_values or FAKE_LABELS)}
    return series.astype(str).str.strip().str.lower().isin(fv).astype(int)


def load_dataset(path: Optional[str] = None, *, fake_csv: Optional[str] = None,
                 real_csv: Optional[str] = None, text_col: str = "text",
                 label_col: str = "label", fake_values: Optional[set] = None) -> pd.DataFrame:
    if fake_csv and real_csv:
        f = pd.read_csv(fake_csv)[[text_col]].assign(label=1)
        r = pd.read_csv(real_csv)[[text_col]].assign(label=0)
        df = pd.concat([f, r], ignore_index=True)
        df = df.rename(columns={text_col: "text"})
    elif path:
        raw = pd.read_csv(path)
        if text_col not in raw or label_col not in raw:
            raise ValueError(f"CSV must contain '{text_col}' and '{label_col}' columns; found {list(raw.columns)}")
        df = pd.DataFrame({"text": raw[text_col], "label": _to_binary(raw[label_col], fake_values)})
    else:
        raise ValueError("Provide --data, or both --fake-csv and --real-csv")
    return df


def train(df: pd.DataFrame, *, model_path: Path, metrics_path: Path, dataset_name: str = "user-supplied",
          test_size: float = 0.2, strip_markers: bool = True, min_chars: int = 40,
          max_features: int = 50000) -> Dict:
    df = df.dropna(subset=["text"]).copy()
    df["text"] = df["text"].astype(str).map(clean_text)
    if strip_markers:
        df["text"] = df["text"].map(lambda t: PUBLISHER_MARKERS.sub("", t, count=1))
    df = df[df["text"].str.len() >= min_chars]
    before = len(df)
    df = df.drop_duplicates(subset="text")               # leakage guard #1
    removed = before - len(df)
    if df["label"].nunique() < 2:
        raise ValueError("Dataset must contain both fake (1) and real (0) examples")
    if len(df) < 20:
        raise ValueError(f"Only {len(df)} usable rows – need at least 20 to train/evaluate")

    X_tr, X_te, y_tr, y_te = train_test_split(
        df["text"], df["label"], test_size=test_size, random_state=SEED, stratify=df["label"])

    pipe = Pipeline([
        ("tfidf", TfidfVectorizer(lowercase=True, stop_words="english", ngram_range=(1, 2),
                                  min_df=2 if len(X_tr) > 200 else 1, max_features=max_features,
                                  sublinear_tf=True)),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=SEED)),
    ])
    pipe.fit(X_tr, y_tr)                                  # fitted on TRAIN fold only
    pred = pipe.predict(X_te)

    names = np.array(pipe.named_steps["tfidf"].get_feature_names_out())
    coef = pipe.named_steps["clf"].coef_[0]
    order = np.argsort(coef)
    metrics = {
        "algorithm": "TF-IDF + Logistic Regression",
        "dataset": dataset_name,
        "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED,
        "sklearn_version": sklearn.__version__,
        "fake_label": 1,
        "n_total": int(len(df)),
        "n_train": int(len(X_tr)),
        "n_test": int(len(X_te)),
        "duplicates_removed": int(removed),
        "class_balance": {"fake": int((df.label == 1).sum()), "real": int((df.label == 0).sum())},
        "accuracy": round(float(accuracy_score(y_te, pred)) * 100, 2),
        "precision": round(float(precision_score(y_te, pred, zero_division=0)) * 100, 2),
        "recall": round(float(recall_score(y_te, pred, zero_division=0)) * 100, 2),
        "f1": round(float(f1_score(y_te, pred, zero_division=0)) * 100, 2),
        "confusion_matrix": confusion_matrix(y_te, pred, labels=[0, 1]).tolist(),
        "confusion_matrix_labels": ["real", "fake"],
        "classification_report": classification_report(y_te, pred, target_names=["real", "fake"],
                                                       output_dict=True, zero_division=0),
        "top_fake_terms": names[order[-15:]][::-1].tolist(),
        "top_real_terms": names[order[:15]].tolist(),
        "data_sha256": hashlib.sha256("\n".join(sorted(df["text"].head(2000))).encode()).hexdigest()[:16],
        "note": ("Metrics are measured on a held-out split of the supplied dataset only. "
                 "They do not guarantee accuracy on news from other sources or time periods."),
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, model_path)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics
