"""Optional trained-model layer (TF-IDF + Logistic Regression, saved with joblib).

The original project referenced ``models/fake_news_model.pkl`` but shipped no
model and no training data.  This module therefore *never pretends* a model
exists: if the file is missing, ``available`` is ``False`` and the detector
runs in clearly-labelled heuristic mode.  Train a real model with
``python scripts/train_model.py --data <labelled.csv>``.

Security note: joblib/pickle files can execute code when loaded.  Only load
model files you trained yourself or otherwise trust.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, Optional

from config.settings import get_settings

log = logging.getLogger(__name__)


class MLEngine:
    def __init__(self, model_path: Optional[Path] = None, metrics_path: Optional[Path] = None):
        s = get_settings()
        self.model_path = Path(model_path or s.model_path)
        self.metrics_path = Path(metrics_path or s.metrics_path)
        self.pipeline = None
        self.metrics: Optional[Dict] = None
        self.error: Optional[str] = None
        self._fake_index: Optional[int] = None
        self._load()

    # ------------------------------------------------------------------
    def _load(self) -> None:
        if not self.model_path.exists():
            self.error = "No trained model file found (heuristic mode)."
            return
        try:
            import joblib

            self.pipeline = joblib.load(self.model_path)
            if self.metrics_path.exists():
                self.metrics = json.loads(self.metrics_path.read_text(encoding="utf-8"))
            classes = list(getattr(self.pipeline, "classes_", []))
            fake_label = (self.metrics or {}).get("fake_label", 1)
            if fake_label not in classes:
                raise ValueError(f"fake label {fake_label!r} not in model classes {classes}")
            self._fake_index = classes.index(fake_label)
            self.error = None
        except Exception as exc:  # corrupt / incompatible file must not crash the app
            log.warning("Could not load ML model: %s", exc)
            self.pipeline = None
            self.metrics = None
            self.error = f"Model file could not be loaded: {exc}"

    @property
    def available(self) -> bool:
        return self.pipeline is not None

    @property
    def version(self) -> str:
        if not self.available:
            return "heuristic-v2"
        stamp = (self.metrics or {}).get("trained_at", "unknown")
        return f"tfidf-lr@{stamp}"

    def predict_fake_probability(self, text: str) -> Optional[float]:
        """Return P(fake) in [0, 1] from the trained model, or ``None``."""
        if not self.available or not text or not text.strip():
            return None
        try:
            proba = self.pipeline.predict_proba([text])[0]
            return float(proba[self._fake_index])
        except Exception as exc:
            log.warning("ML prediction failed: %s", exc)
            return None

    def summary(self) -> Dict:
        m = self.metrics or {}
        return {
            "available": self.available,
            "error": self.error,
            "accuracy": m.get("accuracy"),
            "precision": m.get("precision"),
            "recall": m.get("recall"),
            "f1": m.get("f1"),
            "n_train": m.get("n_train"),
            "n_test": m.get("n_test"),
            "dataset": m.get("dataset"),
            "trained_at": m.get("trained_at"),
            "algorithm": m.get("algorithm", "TF-IDF + Logistic Regression"),
        }
