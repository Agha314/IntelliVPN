#!/usr/bin/env python3
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
VENV_SITE = ROOT / "venv" / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
if VENV_SITE.exists():
    sys.path.insert(0, str(VENV_SITE))

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)


V3 = ROOT / "data" / "v3"
MODELS = ROOT / "models"
SEED = 42
METADATA = {
    "source", "session_id", "device", "vpn_protocol", "port_tag",
    "label", "row_id",
}


def unit_for(name):
    if name == "protocol":
        return "IP protocol number"
    if name in {"flow_duration", "active_max", "active_min", "active_mean", "active_std",
                "idle_max", "idle_min", "idle_mean", "idle_std"}:
        return "milliseconds"
    if name in {"flow_byts_s", "fwd_byts_b_avg", "bwd_byts_b_avg"}:
        return "bytes/second"
    if name in {"flow_pkts_s", "fwd_pkts_s", "bwd_pkts_s"}:
        return "packets/second"
    if "_iat_" in name or name.startswith(("flow_iat", "fwd_iat", "bwd_iat")):
        return "milliseconds"
    if "pkts" in name or "pkt" in name:
        if name.endswith("_s"):
            return "packets/second"
        return "packets or bytes"
    if "byts" in name or "len" in name or "header" in name or "win" in name:
        return "bytes"
    if name.endswith("_rate_avg"):
        return "packets/second"
    if "flag" in name:
        return "count"
    if "ratio" in name:
        return "ratio"
    return "raw CICFlowMeter value"


def load_split(split):
    return pd.read_csv(V3 / "own_full" / f"{split}.csv")


def own_full_features(train, val):
    numeric = train.select_dtypes(include=[np.number]).columns
    features = [c for c in numeric if c not in METADATA and c != "label"]
    variance = train[features].var(ddof=0)
    features = [c for c in features if variance[c] != 0]
    missing = [c for c in features if c not in val]
    if missing:
        raise RuntimeError(f"Missing E1 features in validation data: {missing}")
    return features


def clean(df, features, medians):
    x = df[features].replace([np.inf, -np.inf], np.nan)
    return x.fillna(medians)


def main():
    train = load_split("train")
    val = load_split("val")
    test = load_split("test")
    features = own_full_features(train, val)

    combined = pd.concat([train, val], ignore_index=True)
    medians = combined[features].median()
    train_x = clean(combined, features, medians)
    train_y = combined["label"].astype(int)

    model = RandomForestClassifier(
        n_estimators=200,
        max_depth=None,
        min_samples_leaf=1,
        class_weight="balanced",
        random_state=SEED,
        n_jobs=-1,
    )
    model.fit(train_x, train_y)

    test_x = clean(test, features, medians)
    test_y = test["label"].astype(int).to_numpy()
    pred = model.predict(test_x)
    tn, fp, fn, tp = confusion_matrix(test_y, pred, labels=[0, 1]).ravel()
    fpr = fp / (fp + tn) if (fp + tn) else float("nan")

    changed_mask = test["port_tag"].eq("changed_4443").to_numpy()
    changed_recall = recall_score(
        test_y[changed_mask],
        pred[changed_mask],
        zero_division=0,
    )

    MODELS.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODELS / "vpn_rf.joblib")
    feature_manifest = {
        "feature_order": features,
        "features": [
            {"name": name, "unit": unit_for(name), "missing_value_median": float(medians[name])}
            for name in features
        ],
        "threshold": 0.5,
        "model": "RandomForestClassifier",
        "n_estimators": 200,
        "class_weight": "balanced",
        "random_state": SEED,
        "best_max_depth": None,
        "best_min_samples_leaf": 1,
        "training_split": "own_full train+val",
    }
    (MODELS / "feature_list.json").write_text(
        json.dumps(feature_manifest, indent=2) + "\n",
        encoding="utf-8",
    )

    print(
        "precision={:.4f} recall={:.4f} F1={:.4f} FPR={:.4f} "
        "confusion_matrix=[[{}, {}],[{}, {}]] changed_4443_recall={:.4f}".format(
            precision_score(test_y, pred, zero_division=0),
            recall_score(test_y, pred, zero_division=0),
            f1_score(test_y, pred, zero_division=0),
            fpr,
            tn,
            fp,
            fn,
            tp,
            changed_recall,
        )
    )
    print(f"accuracy={accuracy_score(test_y, pred):.4f}")


if __name__ == "__main__":
    main()
