#!/usr/bin/env python3
from pathlib import Path
import json

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


ROOT = Path(__file__).resolve().parents[1]
V3 = ROOT / "data" / "v3"
RESULTS = ROOT / "results"
SEED = 42
METADATA = {
    "source", "session_id", "device", "vpn_protocol", "port_tag",
    "label", "row_id",
}
F19_DROP = {"total_fiat", "total_biat", "min_fiat", "min_biat"}
F19 = [
    "duration", "max_fiat", "max_biat", "mean_fiat", "mean_biat",
    "flowPktsPerSecond", "flowBytesPerSecond", "min_flowiat",
    "max_flowiat", "mean_flowiat", "std_flowiat", "min_active",
    "mean_active", "max_active", "std_active", "min_idle",
    "mean_idle", "max_idle", "std_idle",
]


def metric_row(experiment, model, breakdown, y_true, y_pred, y_score=None):
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()
    precision = precision_score(y_true, y_pred, zero_division=0)
    recall = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)
    fpr = fp / (fp + tn) if (fp + tn) else np.nan
    pr_auc = average_precision_score(y_true, y_score) if y_score is not None and len(set(y_true)) > 1 else np.nan
    roc_auc = roc_auc_score(y_true, y_score) if y_score is not None and len(set(y_true)) > 1 else np.nan
    return {
        "experiment": experiment,
        "model": model,
        "split_breakdown": breakdown,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "false_positive_rate": fpr,
        "pr_auc": pr_auc,
        "roc_auc": roc_auc,
        "accuracy": accuracy_score(y_true, y_pred),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
    }


def load_split(scenario, split):
    return pd.read_csv(V3 / scenario / f"{split}.csv")


def f19_features(df):
    return [c for c in F19 if c in df.columns]


def own_full_features(train, val):
    numeric = train.select_dtypes(include=[np.number]).columns
    candidates = [c for c in numeric if c not in METADATA and c != "label"]
    variance_train = train[candidates].var(ddof=0)
    candidates = [c for c in candidates if variance_train[c] != 0]
    for c in candidates:
        if c not in val:
            raise ValueError(f"Validation split missing own_full feature: {c}")
    return candidates


# Learn replacement values from training rows to avoid validation leakage.
def clean_xy(train, val, test, features):
    parts = [train, val, test]
    medians = train[features].median()
    cleaned = []
    for df in parts:
        x = df[features].replace([np.inf, -np.inf], np.nan).fillna(medians)
        cleaned.append(x)
    y = [df["label"].astype(int) for df in parts]
    return cleaned[0], cleaned[1], cleaned[2], y[0], y[1], y[2]


def tune_decision_tree(train_x, train_y, val_x, val_y):
    best = None
    best_score = -1.0
    for depth in (None, 5, 10, 20):
        for leaf in (1, 5, 10, 20):
            model = DecisionTreeClassifier(
                max_depth=depth,
                min_samples_leaf=leaf,
                random_state=SEED,
            )
            model.fit(train_x, train_y)
            pred = model.predict(val_x)
            score = f1_score(val_y, pred, zero_division=0)
            if score > best_score:
                best_score = score
                best = (depth, leaf)
    return best


def tune_random_forest(train_x, train_y, val_x, val_y):
    best = None
    best_score = -1.0
    for depth in (None, 10, 20):
        for leaf in (1, 5, 10):
            model = RandomForestClassifier(
                n_estimators=200,
                max_depth=depth,
                min_samples_leaf=leaf,
                class_weight="balanced",
                random_state=SEED,
                n_jobs=-1,
            )
            model.fit(train_x, train_y)
            pred = model.predict(val_x)
            score = f1_score(val_y, pred, zero_division=0)
            if score > best_score:
                best_score = score
                best = (depth, leaf)
    return best


def make_rf(params=None):
    depth, leaf = params if params is not None else (None, 1)
    return RandomForestClassifier(
        n_estimators=200,
        max_depth=depth,
        min_samples_leaf=leaf,
        class_weight="balanced",
        random_state=SEED,
        n_jobs=-1,
    )


def make_dt(params=None):
    depth, leaf = params if params is not None else (None, 1)
    return DecisionTreeClassifier(
        max_depth=depth,
        min_samples_leaf=leaf,
        random_state=SEED,
    )


def scores(model, x):
    if hasattr(model, "predict_proba"):
        return model.predict_proba(x)[:, 1]
    return None


def port_predictions(df, lookup):
    mapped = df[["row_id"]].merge(
        lookup, on="row_id", how="left", validate="many_to_one"
    )
    own = (
        df["source"].eq("own").to_numpy()
        if "source" in df
        else np.ones(len(df), dtype=bool)
    )
    vpn_port = (
        mapped["src_port"].isin({1194, 51820}).to_numpy()
        | mapped["dst_port"].isin({1194, 51820}).to_numpy()
    )
    return pd.Series(own & vpn_port, index=df.index, dtype=int)


def append_eval(rows, experiment, model, breakdown, df, pred, lookup=None, score=None):
    y = df["label"].astype(int).to_numpy()
    if lookup is not None and model == "port_heuristic":
        pred = port_predictions(df, lookup).to_numpy()
        score = pred.astype(float)
    rows.append(metric_row(experiment, model, breakdown, y, np.asarray(pred), score))


def test_breakdowns(experiment, model, test, pred, score, lookup, rows):
    if model == "port_heuristic":
        pred = port_predictions(test, lookup).to_numpy()
        score = pred.astype(float)
    append_eval(rows, experiment, model, "test", test, pred, lookup if model == "port_heuristic" else None, score)

    for value in ("standard", "changed_4443"):
        mask = test["port_tag"].eq(value).to_numpy()
        if mask.any():
            append_eval(
                rows, experiment, model, f"port_tag={value}",
                test.iloc[mask], np.asarray(pred)[mask],
                lookup if model == "port_heuristic" else None,
                np.asarray(score)[mask] if score is not None else None,
            )
    for value in ("laptop", "mobile"):
        mask = test["device"].eq(value).to_numpy()
        if mask.any():
            append_eval(
                rows, experiment, model, f"device={value}",
                test.iloc[mask], np.asarray(pred)[mask],
                lookup if model == "port_heuristic" else None,
                np.asarray(score)[mask] if score is not None else None,
            )
    for value in ("openvpn", "wireguard"):
        mask = test["vpn_protocol"].eq(value).to_numpy()
        if mask.any():
            append_eval(
                rows, experiment, model, f"vpn_protocol={value}",
                test.iloc[mask], np.asarray(pred)[mask],
                lookup if model == "port_heuristic" else None,
                np.asarray(score)[mask] if score is not None else None,
            )


def run_tuned_experiment(experiment, scenario, feature_mode, lookup, rows):
    train = load_split(scenario, "train")
    val = load_split(scenario, "val")
    test = load_split(scenario, "test")

    if feature_mode == "own_full":
        features = own_full_features(train, val)
    else:
        features = f19_features(train)
    train_x, val_x, test_x, train_y, val_y, test_y = clean_xy(
        train, val, test, features
    )

    test_breakdowns(experiment, "port_heuristic", test, None, None, lookup, rows)

    dt_params = tune_decision_tree(train_x, train_y, val_x, val_y)
    dt = make_dt(dt_params)
    dt.fit(pd.concat([train_x, val_x], ignore_index=True), pd.concat([train_y, val_y], ignore_index=True))
    dt_pred = dt.predict(test_x)
    dt_score = scores(dt, test_x)
    test_breakdowns(experiment, "decision_tree", test, dt_pred, dt_score, lookup, rows)

    rf_params = tune_random_forest(train_x, train_y, val_x, val_y)
    rf = make_rf(rf_params)
    rf.fit(pd.concat([train_x, val_x], ignore_index=True), pd.concat([train_y, val_y], ignore_index=True))
    rf_pred = rf.predict(test_x)
    rf_score = scores(rf, test_x)
    test_breakdowns(experiment, "random_forest", test, rf_pred, rf_score, lookup, rows)
    return rf, rf_params, features


def run_fixed_experiment(experiment, scenario, lookup, rows):
    train = load_split(scenario, "train")
    test = load_split(scenario, "test")
    val = pd.DataFrame(columns=train.columns)
    features = f19_features(train)
    medians = train[features].median()
    train_x = train[features].replace([np.inf, -np.inf], np.nan).fillna(medians)
    test_x = test[features].replace([np.inf, -np.inf], np.nan).fillna(medians)
    train_y = train["label"].astype(int)

    if experiment in ("E5-cross_iscx_to_own", "E5-cross_own_to_iscx"):
        append_eval(rows, experiment, "port_heuristic", "test", test, None, lookup)

    dt = make_dt()
    dt.fit(train_x, train_y)
    dt_pred = dt.predict(test_x)
    dt_score = scores(dt, test_x)
    append_eval(rows, experiment, "decision_tree", "test", test, dt_pred, score=dt_score)

    rf = make_rf()
    rf.fit(train_x, train_y)
    rf_pred = rf.predict(test_x)
    rf_score = scores(rf, test_x)
    append_eval(rows, experiment, "random_forest", "test", test, rf_pred, score=rf_score)
    return features


def write_feature_importance(rf, features, experiment, rows):
    order = np.argsort(rf.feature_importances_)[::-1][:15]
    for rank, idx in enumerate(order, 1):
        rows.append({
            "experiment": experiment,
            "rank": rank,
            "feature": features[idx],
            "importance": rf.feature_importances_[idx],
        })


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    lookup = pd.read_csv(V3 / "ports_lookup.csv")
    rows = []

    e1_rf, e1_rf_params, e1_features = run_tuned_experiment(
        "E1-own_full", "own_full", "own_full", lookup, rows
    )
    e2_rf, e2_rf_params, e2_features = run_tuned_experiment(
        "E2-own_only_F19", "own_only", "f19", lookup, rows
    )

    combined = load_split("combined", "test")
    combined_train = load_split("combined", "train")
    combined_val = load_split("combined", "val")
    combined_features = f19_features(combined_train)
    tx, vx, tex, ty, vy, tey = clean_xy(
        combined_train, combined_val, combined, combined_features
    )
    dt_params = tune_decision_tree(tx, ty, vx, vy)
    dt = make_dt(dt_params)
    dt.fit(pd.concat([tx, vx], ignore_index=True), pd.concat([ty, vy], ignore_index=True))
    rf_params = tune_random_forest(tx, ty, vx, vy)
    rf = make_rf(rf_params)
    rf.fit(pd.concat([tx, vx], ignore_index=True), pd.concat([ty, vy], ignore_index=True))

    for model_name, model in (("decision_tree", dt), ("random_forest", rf)):
        pred = model.predict(tex)
        score = scores(model, tex)
        append_eval(rows, "E4-combined_F19", model_name, "test_whole", combined, pred, score=score)
        append_eval(rows, "E4-combined_F19", "port_heuristic", "test_whole", combined, None, lookup)
        for source, label in (("own", "test_own"), ("iscx", "test_iscx")):
            mask = combined["source"].eq(source).to_numpy()
            if mask.any():
                append_eval(
                    rows, "E4-combined_F19", model_name, label,
                    combined.iloc[mask], np.asarray(pred)[mask],
                    score=np.asarray(score)[mask],
                )
                if source == "own":
                    append_eval(
                        rows, "E4-combined_F19", "port_heuristic", label,
                        combined.iloc[mask], None, lookup,
                    )

    run_fixed_experiment("E5-cross_iscx_to_own", "cross_iscx_to_own", lookup, rows)
    run_fixed_experiment("E5-cross_own_to_iscx", "cross_own_to_iscx", lookup, rows)

    changed_core = load_split("changed_port_test", "test")
    own_full_test = load_split("own_full", "test")
    changed_ids = set(changed_core["row_id"])
    changed = own_full_test[own_full_test["row_id"].isin(changed_ids)].copy()
    changed = changed[changed["label"].eq(1)].copy()
    own_train = load_split("own_full", "train")
    own_val = load_split("own_full", "val")
    changed_features = own_full_features(own_train, own_val)
    medians = own_train[changed_features].median()
    train_x = own_train[changed_features].replace([np.inf, -np.inf], np.nan).fillna(medians)
    changed_x = changed[changed_features].replace([np.inf, -np.inf], np.nan).fillna(medians)
    e6_rf = make_rf(e1_rf_params)
    e6_rf.fit(train_x, own_train["label"].astype(int))
    e6_pred = e6_rf.predict(changed_x)
    e6_score = scores(e6_rf, changed_x)
    rows.append({
        **metric_row("E6-changed_port", "random_forest", "test_vpn_only", changed["label"].astype(int), e6_pred, e6_score),
        "recall_only": recall_score(changed["label"].astype(int), e6_pred, zero_division=0),
    })
    e6_port_pred = port_predictions(changed, lookup).to_numpy()
    rows.append({
        **metric_row("E6-changed_port", "port_heuristic", "test_vpn_only", changed["label"].astype(int), e6_port_pred, e6_port_pred),
        "recall_only": recall_score(changed["label"].astype(int), e6_port_pred, zero_division=0),
    })

    own_test = load_split("own_full", "test")
    c1_train = load_split("own_full", "train")
    c1_features = e1_features
    c1_medians = c1_train[c1_features].median()
    c1_train_x = c1_train[c1_features].replace([np.inf, -np.inf], np.nan).fillna(c1_medians)
    c1_test_x = own_test[c1_features].replace([np.inf, -np.inf], np.nan).fillna(c1_medians)
    shuffled = c1_train["label"].astype(int).to_numpy().copy()
    np.random.default_rng(SEED).shuffle(shuffled)
    c1_rf = make_rf(e1_rf_params)
    c1_rf.fit(c1_train_x, shuffled)
    c1_pred = c1_rf.predict(c1_test_x)
    c1_score = scores(c1_rf, c1_test_x)
    c1_row = metric_row("C1-label_shuffle", "random_forest", "test", own_test["label"].astype(int), c1_pred, c1_score)
    rows.append(c1_row)

    device_train = c1_train["device"].map({"laptop": 1, "mobile": 0}).to_numpy().reshape(-1, 1)
    device_test = own_test["device"].map({"laptop": 1, "mobile": 0}).to_numpy().reshape(-1, 1)
    c2_rf = make_rf(e1_rf_params)
    c2_rf.fit(device_train, c1_train["label"].astype(int))
    c2_pred = c2_rf.predict(device_test)
    c2_score = scores(c2_rf, device_test)
    c2_row = metric_row("C2-device_only", "random_forest", "test", own_test["label"].astype(int), c2_pred, c2_score)
    rows.append(c2_row)

    for name, df in (
        ("own_full_test", own_test),
        ("own_only_test", load_split("own_only", "test")),
        ("combined_test", combined),
        ("cross_iscx_to_own_test", load_split("cross_iscx_to_own", "test")),
        ("cross_own_to_iscx_test", load_split("cross_own_to_iscx", "test")),
        ("changed_port_test", load_split("changed_port_test", "test")),
    ):
        y = df["label"].astype(int).to_numpy()
        pred = np.zeros_like(y)
        rows.append(metric_row("CONTEXT", "predict_all_nonvpn", name, y, pred, np.zeros_like(y, dtype=float)))

    pd.DataFrame(rows).to_csv(RESULTS / "baseline_results.csv", index=False)

    importance_rows = []
    write_feature_importance(e1_rf, e1_features, "E1-own_full", importance_rows)
    write_feature_importance(e2_rf, e2_features, "E2-own_only_F19", importance_rows)
    pd.DataFrame(importance_rows).to_csv(RESULTS / "feature_importance_rf.csv", index=False)

    all_f1 = pd.DataFrame(rows)["f1"].dropna()
    high_f1_warning = bool((all_f1 > 0.99).any())
    c1_leak = not (
        c1_row["f1"] <= 0.30
        and 0.40 <= c1_row["roc_auc"] <= 0.60
    )
    c2_confound = c2_row["f1"] > 0.80

    main_df = pd.DataFrame([
        r for r in rows
        if r["experiment"] in {"E1-own_full", "E2-own_only_F19", "E4-combined_F19", "E5-cross_iscx_to_own", "E5-cross_own_to_iscx"}
        and r["model"] in {"decision_tree", "random_forest"}
        and r["split_breakdown"] in {"test", "test_whole", "test_own", "test_iscx"}
    ])

    def fmt(x):
        return "nan" if pd.isna(x) else f"{x:.3f}"

    table_lines = [
        "| Experiment | Model | Split | Precision | Recall | F1 | FPR | PR-AUC | Accuracy |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in main_df.iterrows():
        table_lines.append(
            f"| {r['experiment']} | {r['model']} | {r['split_breakdown']} | "
            f"{fmt(r['precision'])} | {fmt(r['recall'])} | {fmt(r['f1'])} | "
            f"{fmt(r['false_positive_rate'])} | {fmt(r['pr_auc'])} | {fmt(r['accuracy'])} |"
        )

    e6_rows = [r for r in rows if r["experiment"] == "E6-changed_port"]
    e6_table = "\n".join(
        f"- {r['model']}: recall={fmt(r['recall'])}"
        for r in e6_rows
    )
    cross_rows = [r for r in rows if r["experiment"].startswith("E5-cross") and r["model"] == "random_forest"]
    cross_gap = ", ".join(
        f"{r['experiment']} F1={fmt(r['f1'])}" for r in cross_rows
    )

    report = [
        "# Baseline Results",
        "",
        "## Main results",
        *table_lines,
        "",
        "## E6 changed-port recall",
        e6_table,
        "",
        "## Cross-dataset gap",
        cross_gap,
        "",
        "## Controls",
        f"- C1 label-shuffle: F1={fmt(c1_row['f1'])}, ROC-AUC={fmt(c1_row['roc_auc'])}. "
        + ("PASS near chance." if not c1_leak else "STOP: not near chance; possible label leakage."),
        f"- C2 device-only: F1={fmt(c2_row['f1'])}. "
        + ("Device confound detected." if c2_confound else "No strong device confound detected."),
        "",
        "## Limitations",
        "- ISCX chunk split leaks across chunks.",
        "- Own flows are not cut at 15 s like ISCX.",
        "- Device imbalance in train.",
        "- Few own VPN sessions.",
    ]
    if high_f1_warning:
        report.insert(3, "**Warning:** at least one F1 result exceeds 0.99 everywhere; this may indicate leakage, and is not presented as good news.")

    (RESULTS / "BASELINE_REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")

    context_rows = [r for r in rows if r["experiment"] == "CONTEXT"]
    for r in context_rows:
        print(f"ALL_NONVPN {r['split_breakdown']}: accuracy={fmt(r['accuracy'])}")

    print("\n".join(table_lines))
    print("\nE6 changed-port recall:")
    print(e6_table)
    print("\nCross-dataset gap:")
    print(cross_gap)
    print(f"\nC1: F1={fmt(c1_row['f1'])}, ROC-AUC={fmt(c1_row['roc_auc'])}")
    print(f"C2: F1={fmt(c2_row['f1'])}")
    if c1_leak:
        raise RuntimeError("C1 label-shuffle control is not near chance; stopping because of possible leakage.")


if __name__ == "__main__":
    main()
