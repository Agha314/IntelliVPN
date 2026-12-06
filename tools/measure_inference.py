#!/usr/bin/env python3
import argparse
import glob
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV_SITE = ROOT / "venv" / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
if VENV_SITE.exists():
    sys.path.insert(0, str(VENV_SITE))

import numpy as np
import pandas as pd

from predict_flows import _load_model, predict_dataframe


def load_own_flows():
    files = sorted(glob.glob(str(ROOT / "data" / "v2" / "*_labeled.csv")))
    if not files:
        raise SystemExit("No labeled CSV files found under data/v2")

    frames = [pd.read_csv(path) for path in files]
    flows = pd.concat(frames, ignore_index=True)
    if "label" not in flows.columns:
        raise SystemExit("Labeled data must contain a label column")
    if len(flows) < 1000:
        raise SystemExit(f"Need at least 1000 labeled flows; found {len(flows)}")
    return flows.sample(n=1000, random_state=0).reset_index(drop=True)


def measure():
    flows = load_own_flows()

    predict_dataframe(flows.iloc[[0]], ROOT / "models")

    model, manifest = _load_model(str(ROOT / "models"))
    model.set_params(n_jobs=1)
    features = manifest["feature_order"]
    medians = {
        item["name"]: item["missing_value_median"]
        for item in manifest["features"]
    }

    def prepared_row(row):
        frame = row.to_frame().T
        x = frame[features].replace([np.inf, -np.inf], np.nan)
        return x.fillna(pd.Series(medians))

    latencies_ms = []
    latencies_njobs1_ms = []
    for _, row in flows.iloc[:200].iterrows():
        start = time.perf_counter()
        predict_dataframe(row.to_frame().T, ROOT / "models")
        latencies_ms.append((time.perf_counter() - start) * 1000.0)

        start = time.perf_counter()
        model.predict_proba(prepared_row(row))[:, 1]
        latencies_njobs1_ms.append((time.perf_counter() - start) * 1000.0)

    batch = flows.iloc[:1000]
    start = time.perf_counter()
    predict_dataframe(batch, ROOT / "models")
    elapsed = time.perf_counter() - start
    throughput = len(batch) / elapsed

    median_ms = float(np.median(latencies_ms))
    p95_ms = float(np.percentile(latencies_ms, 95))
    median_njobs1_ms = float(np.median(latencies_njobs1_ms))
    p95_njobs1_ms = float(np.percentile(latencies_njobs1_ms, 95))
    return median_ms, p95_ms, median_njobs1_ms, p95_njobs1_ms, throughput


def detection_delay(since):
    db_path = ROOT / "live" / "detections.db"
    if not db_path.exists():
        return "detections.db not found"

    with sqlite3.connect(db_path) as con:
        tables = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        table = "detections" if ("detections",) in tables else None
        if table is None:
            return "No detections table found"

        columns = [
            row[1] for row in con.execute(
                "PRAGMA table_info(detections)"
            ).fetchall()
        ]
        timestamp_col = "timestamp" if "timestamp" in columns else None
        vpn_col = next(
            (name for name in (
                "predicted_label", "vpn_prediction", "prediction", "is_vpn"
            ) if name in columns),
            None,
        )
        if timestamp_col is None or vpn_col is None:
            return "Actual detections columns: " + ", ".join(columns)

        vpn_filter = f'"{vpn_col}" = ?'
        vpn_value = 1
        row = con.execute(
            f'SELECT "{timestamp_col}" FROM "{table}" '
            f'WHERE "{timestamp_col}" >= ? AND {vpn_filter} '
            f'ORDER BY "{timestamp_col}" ASC LIMIT 1',
            (since, vpn_value),
        ).fetchone()

    if row is None:
        return f"No VPN detection at or after epoch {since}"
    else:
        delay = float(row[0]) - since
        return f"First VPN detection delay: {delay:.3f} seconds"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Measure inference latency and throughput."
    )
    parser.add_argument("--since", type=float, metavar="epoch")
    return parser.parse_args()


def main():
    args = parse_args()
    median_ms, p95_ms, median_njobs1_ms, p95_njobs1_ms, throughput = measure()
    lines = [
        f"Batch 1 per-flow latency (200 flows): median={median_ms:.3f} ms, p95={p95_ms:.3f} ms",
        f"Batch 1 per-flow latency, n_jobs=1 (200 flows): median={median_njobs1_ms:.3f} ms, p95={p95_njobs1_ms:.3f} ms",
        f"Batch 1000 throughput: {throughput:.2f} flows/s",
    ]
    if args.since is not None:
        lines.append("Detection lookup:")

    print(lines[0])
    print(lines[1])
    print(lines[2])
    if args.since is not None:
        delay_line = detection_delay(args.since)
        print(delay_line)
        lines.append(delay_line)

    output = ROOT / "results" / "net" / "inference.txt"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Saved summary: {output}")


if __name__ == "__main__":
    main()
