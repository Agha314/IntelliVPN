#!/usr/bin/env python3
import argparse
import json
from functools import lru_cache
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
VENV_SITE = ROOT / "venv" / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
if VENV_SITE.exists():
    sys.path.insert(0, str(VENV_SITE))

import joblib
import numpy as np
import pandas as pd


MODEL_PATH = ROOT / "models" / "vpn_rf.joblib"
FEATURE_PATH = ROOT / "models" / "feature_list.json"


@lru_cache(maxsize=8)
def _load_model(model_dir):
    model_dir = str(model_dir)
    model_path = Path(model_dir) / "vpn_rf.joblib"
    feature_path = Path(model_dir) / "feature_list.json"
    manifest = json.loads(feature_path.read_text(encoding="utf-8"))
    model = joblib.load(model_path)
    return model, manifest


def predict_dataframe(df, model_dir=None, threshold=None):
    """Clean and predict flows using the model manifest; used by live and CLI."""
    model_dir = Path(model_dir) if model_dir else ROOT / "models"
    feature_path = model_dir / "feature_list.json"
    model_path = model_dir / "vpn_rf.joblib"
    if not model_path.exists() or not feature_path.exists():
        raise FileNotFoundError(
            f"Detector not packaged: {model_dir}/vpn_rf.joblib and feature_list.json required"
        )

    model, manifest = _load_model(str(model_dir))
    features = manifest["feature_order"]
    medians = {
        item["name"]: item["missing_value_median"]
        for item in manifest["features"]
    }
    missing = [name for name in features if name not in df.columns]
    if missing:
        raise ValueError(
            "Missing required CICFlowMeter columns: "
            + ", ".join(missing[:12])
        )

    # Use medians saved with the model to clean non-finite feature values.
    x = df[features].replace([np.inf, -np.inf], np.nan)
    x = x.fillna(pd.Series(medians))
    model = joblib.load(model_path)
    probability = model.predict_proba(x)[:, 1]
    cut = float(threshold if threshold is not None else manifest.get("threshold", 0.5))
    predicted = (probability >= cut).astype(int)

    output = df.copy()
    output["vpn_probability"] = probability
    output["predicted_label"] = predicted
    return output


def parse_args():
    parser = argparse.ArgumentParser(
        description="Predict VPN flows from a CICFlowMeter-style CSV."
    )
    parser.add_argument("input_csv", type=Path)
    parser.add_argument("--output", "-o", type=Path)
    parser.add_argument("--threshold", type=float, default=0.5)
    args = parser.parse_args()
    if not 0.0 <= args.threshold <= 1.0:
        parser.error("--threshold must be between 0 and 1")
    return args


def main():
    args = parse_args()
    if not MODEL_PATH.exists() or not FEATURE_PATH.exists():
        raise SystemExit(
            "Detector not packaged. Run: venv/bin/python tools/package_final_detector.py"
        )
    if not args.input_csv.exists():
        raise SystemExit(f"Input CSV not found: {args.input_csv}")

    df = pd.read_csv(args.input_csv)
    try:
        output = predict_dataframe(df, ROOT / "models", args.threshold)
    except (FileNotFoundError, ValueError) as exc:
        raise SystemExit(str(exc))

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        output.to_csv(args.output, index=False)

    count = len(output)
    flagged = int(output["predicted_label"].sum())
    percent = 100.0 * flagged / count if count else 0.0
    print(f"{count} flows, {percent:.2f}% flagged VPN")


if __name__ == "__main__":
    main()
