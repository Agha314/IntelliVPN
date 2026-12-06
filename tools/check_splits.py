#!/usr/bin/env python3
import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
V3 = ROOT / "data" / "v3"
SCENARIOS = [
    "own_only",
    "iscx_only",
    "combined",
    "cross_iscx_to_own",
    "cross_own_to_iscx",
    "changed_port_test",
    "own_full",
]
FEATURES = [
    "duration", "total_fiat", "total_biat", "min_fiat", "min_biat",
    "max_fiat", "max_biat", "mean_fiat", "mean_biat",
    "flowPktsPerSecond", "flowBytesPerSecond", "min_flowiat",
    "max_flowiat", "mean_flowiat", "std_flowiat", "min_active",
    "mean_active", "max_active", "std_active", "min_idle",
    "mean_idle", "max_idle", "std_idle",
]


def check(name, condition, details=""):
    print(f"{name}: {'PASS' if condition else 'FAIL'} {details}".rstrip())
    return bool(condition)


def main():
    ok = True
    manifest_path = V3 / "split_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    for scenario in SCENARIOS:
        scenario_dir = V3 / scenario
        split_sessions = {"train": set(), "val": set(), "test": set()}
        rows_by_split = {}
        for split in ("train", "val", "test"):
            path = scenario_dir / f"{split}.csv"
            if not path.exists():
                ok &= check(f"{scenario}/{split} exists", False)
                continue
            df = pd.read_csv(path)
            rows_by_split[split] = df
            split_sessions[split] = set(df["session_id"].astype(str).unique())

            feature_ok = df["label"].isin([0, 1]).all()
            ok &= check(
                f"{scenario}/{split} label 0/1",
                feature_ok,
                f"rows={len(df)}",
            )

            feature_columns = [
                c for c in df.columns
                if c not in {
                    "row_id", "source", "session_id", "device",
                    "vpn_protocol", "port_tag", "label",
                }
            ]
            missing_inf = (
                scenario != "own_full" and any(c not in df for c in FEATURES)
            )
            if not missing_inf:
                arr = df[feature_columns].select_dtypes(
                    include=[np.number]
                ).to_numpy(dtype=float)
                missing_inf = bool(pd.isna(arr).any() or np.isinf(arr).any())
            ok &= check(
                f"{scenario}/{split} no NaN/inf",
                not missing_inf,
                f"rows={len(df)}",
            )

        pair_overlap = (
            (split_sessions["train"] & split_sessions["val"])
            or (split_sessions["train"] & split_sessions["test"])
            or (split_sessions["val"] & split_sessions["test"])
        )
        ok &= check(
            f"{scenario} no session in multiple splits",
            not pair_overlap,
            f"overlap={sorted(pair_overlap)}",
        )

        for split, df in rows_by_split.items():
            counts = df["label"].value_counts().to_dict()
            print(f"{scenario}/{split} class counts: vpn={counts.get(1, 0)}, novpn={counts.get(0, 0)}")

    column_orders = {}
    for scenario in SCENARIOS:
        for split in ("train", "val", "test"):
            path = V3 / scenario / f"{split}.csv"
            if path.exists():
                cols = tuple(pd.read_csv(path, nrows=0).columns)
                column_orders.setdefault(
                    (scenario == "own_full", cols), []
                ).append(str(path.relative_to(V3)))
    order_counts = {
        group: len({key[1] for key in column_orders if key[0] == group})
        for group in (False, True)
    }
    ok &= check(
        "Core CSV column orders identical",
        order_counts[False] == 1,
        f"orders={order_counts[False]}",
    )
    ok &= check(
        "own_full CSV column orders identical",
        order_counts[True] == 1,
        f"orders={order_counts[True]}",
    )

    port_rows = []
    bad_port = []
    for scenario in SCENARIOS:
        for split in ("train", "val", "test"):
            path = V3 / scenario / f"{split}.csv"
            if path.exists():
                df = pd.read_csv(path)
                count = int(df["port_tag"].eq("changed_4443").sum())
                port_rows.append((scenario, split, count))
                if split != "test" and count:
                    bad_port.append((scenario, split, count))
                print(f"PORT4443 {scenario}/{split}: {count}")
    ok &= check(
        "port4443 only in test",
        not bad_port,
        f"bad={bad_port}",
    )
    test_port_rows = [count for _, split, count in port_rows if split == "test"]
    ok &= check(
        "changed-port rows present in test",
        bool(test_port_rows) and sum(test_port_rows) > 0,
        f"rows={sum(test_port_rows)}",
    )

    for scenario in SCENARIOS:
        scenario_dir = V3 / scenario
        for split in ("train", "val", "test"):
            path = scenario_dir / f"{split}.csv"
            if not path.exists():
                continue
            df = pd.read_csv(path)
            bad = sorted(set(df["session_id"]) - {
                s for s, assigned in manifest[scenario].items()
                if assigned == split
            })
            ok &= check(
                f"{scenario}/{split} matches manifest",
                not bad,
                f"unexpected={bad}",
            )

    print("OVERALL:", "PASS" if ok else "FAIL")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
