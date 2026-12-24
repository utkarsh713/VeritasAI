"""Train the optional TF-IDF + Logistic Regression model.

Examples (run from the project folder):

    python scripts/train_model.py --data data/news.csv --text-col text --label-col label
    python scripts/train_model.py --fake-csv data/Fake.csv --real-csv data/True.csv --text-col text

Label values counted as FAKE: fake, false, 1, unreliable, misinformation
(override with --fake-values).  Everything else is REAL.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import get_settings            # noqa: E402
from core.trainer import load_dataset, train         # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data")
    ap.add_argument("--fake-csv")
    ap.add_argument("--real-csv")
    ap.add_argument("--text-col", default="text")
    ap.add_argument("--label-col", default="label")
    ap.add_argument("--fake-values", default="", help="comma separated label values meaning FAKE")
    ap.add_argument("--dataset-name", default="")
    ap.add_argument("--test-size", type=float, default=0.2)
    ap.add_argument("--keep-markers", action="store_true", help="do not strip '(Reuters) -' style prefixes")
    a = ap.parse_args()
    s = get_settings()
    fv = {v.strip() for v in a.fake_values.split(",") if v.strip()} or None
    df = load_dataset(a.data, fake_csv=a.fake_csv, real_csv=a.real_csv, text_col=a.text_col,
                      label_col=a.label_col, fake_values=fv)
    m = train(df, model_path=s.model_path, metrics_path=s.metrics_path,
              dataset_name=a.dataset_name or Path(a.data or a.fake_csv).name,
              test_size=a.test_size, strip_markers=not a.keep_markers)
    print(f"Trained on {m['n_train']} / tested on {m['n_test']} articles (seed {m['seed']})")
    print(f"Accuracy {m['accuracy']}%  Precision {m['precision']}%  Recall {m['recall']}%  F1 {m['f1']}%")
    print("Confusion matrix [rows=true real,fake | cols=pred real,fake]:", m["confusion_matrix"])
    print(f"Saved: {s.model_path}\nSaved: {s.metrics_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
