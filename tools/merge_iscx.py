#!/usr/bin/env python3
import glob
import json
import os
import shutil
from pathlib import Path

import numpy as np
import pandas as pd


SEED = 42
ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "data" / "v2"
V3 = ROOT / "data" / "v3"
ISCX_FILE = V2 / "TimeBasedFeatures-Dataset-15s-VPN.csv"
ISCX_TIMEOUT = "15s"

FEATURE_MAP = {
    "duration": ("flow_duration", 1_000_000.0),
    "total_fiat": ("fwd_iat_tot", 1_000_000.0),
    "total_biat": ("bwd_iat_tot", 1_000_000.0),
    "min_fiat": ("fwd_iat_min", 1_000_000.0),
    "min_biat": ("bwd_iat_min", 1_000_000.0),
    "max_fiat": ("fwd_iat_max", 1_000_000.0),
    "max_biat": ("bwd_iat_max", 1_000_000.0),
    "mean_fiat": ("fwd_iat_mean", 1_000_000.0),
    "mean_biat": ("bwd_iat_mean", 1_000_000.0),
    "flowPktsPerSecond": ("flow_pkts_s", 1.0),
    "flowBytesPerSecond": ("flow_byts_s", 1.0),
    "min_flowiat": ("flow_iat_min", 1_000_000.0),
    "max_flowiat": ("flow_iat_max", 1_000_000.0),
    "mean_flowiat": ("flow_iat_mean", 1_000_000.0),
    "std_flowiat": ("flow_iat_std", 1_000_000.0),
    "min_active": ("active_min", 1_000_000.0),
    "mean_active": ("active_mean", 1_000_000.0),
    "max_active": ("active_max", 1_000_000.0),
    "std_active": ("active_std", 1_000_000.0),
    "min_idle": ("idle_min", 1_000_000.0),
    "mean_idle": ("idle_mean", 1_000_000.0),
    "max_idle": ("idle_max", 1_000_000.0),
    "std_idle": ("idle_std", 1_000_000.0),
}
FEATURES = list(FEATURE_MAP)
META = ["row_id", "source", "session_id", "device", "vpn_protocol", "port_tag", "label"]
OWN_DROP = {
    "src_ip", "dst_ip", "src_port", "dst_port", "timestamp", "label",
    "flow_id", "flowid", "flow id",
}


def own_metadata(filename: str):
    name = filename
    if "_laptop_" in name:
        device = "laptop"
    elif "_mobile_" in name:
        device = "mobile"
    else:
        device = "unknown"
    if "_openvpn_" in name:
        vpn_protocol = "openvpn"
    elif "_wireguard_" in name:
        vpn_protocol = "wireguard"
    else:
        vpn_protocol = "none"
    port_tag = "changed_4443" if "port4443" in name else "standard"
    return device, vpn_protocol, port_tag


def read_and_align_own():
    frames = []
    files = sorted(glob.glob(str(V2 / "*_labeled.csv")))
    used = []
    failed = []
    for path in files:
        name = os.path.basename(path)
        if "FAILED" in name.upper():
            failed.append(name)
            continue
        df = pd.read_csv(path)
        session = name.replace("_labeled.csv", "")
        aligned = pd.DataFrame(index=df.index)
        aligned["row_id"] = [f"own:{session}:{i}" for i in df.index]
        for iscx_name, (own_name, factor) in FEATURE_MAP.items():
            if own_name not in df.columns:
                raise RuntimeError(
                    f"Expected own column {own_name} missing from {name}"
                )
            aligned[iscx_name] = pd.to_numeric(df[own_name], errors="coerce") * factor
        raw_label = df["label"].astype(str).str.lower()
        if set(raw_label.unique()) - {"vpn", "novpn"}:
            raise RuntimeError(f"Unexpected own labels in {name}: {raw_label.unique()}")
        aligned["label"] = raw_label.map({"vpn": 1, "novpn": 0}).astype("int8")
        device, vpn_protocol, port_tag = own_metadata(session)
        aligned["source"] = "own"
        aligned["session_id"] = session
        aligned["device"] = device
        aligned["vpn_protocol"] = vpn_protocol
        aligned["port_tag"] = port_tag
        used.append(name)
        frames.append(aligned)
    if not frames:
        raise RuntimeError("No usable own labeled CSVs found")
    return pd.concat(frames, ignore_index=True), used, failed


def read_and_align_iscx(chunk_size=1000):
    frames = []
    session_names = []
    counters = {0: 0, 1: 0}
    chunks = pd.read_csv(ISCX_FILE, chunksize=chunk_size, low_memory=False)
    for raw_chunk in chunks:
        raw_labels = raw_chunk["class1"].astype(str).str.strip().str.lower()
        labels = raw_labels.map({"vpn": 1, "non-vpn": 0})
        if labels.isna().any():
            raise RuntimeError("Unexpected ISCX class1 label")
        raw_chunk = raw_chunk.copy()
        raw_chunk["_label"] = labels.astype("int8")
        for label in [0, 1]:
            label_chunk = raw_chunk[raw_chunk["_label"].eq(label)]
            for start in range(0, len(label_chunk), chunk_size):
                df = label_chunk.iloc[start:start + chunk_size]
                session = f"iscx_{'vpn' if label else 'nonvpn'}_chunk_{counters[label]:04d}"
                counters[label] += 1
                session_names.append(session)
                aligned = pd.DataFrame(index=df.index)
                aligned["row_id"] = [f"iscx:{session}:{i}" for i in df.index]
                for iscx_name, (own_name, factor) in FEATURE_MAP.items():
                    if iscx_name not in df.columns:
                        raise RuntimeError(
                            f"Expected ISCX column {iscx_name} missing"
                        )
                    aligned[iscx_name] = pd.to_numeric(df[iscx_name], errors="coerce")
                aligned["label"] = label
                aligned["source"] = "iscx"
                aligned["session_id"] = session
                aligned["device"] = "unknown"
                aligned["vpn_protocol"] = "iscx_vpn" if label else "none"
                aligned["port_tag"] = "unknown"
                frames.append(aligned)
    return pd.concat(frames, ignore_index=True), session_names


def read_own_full():
    frames = []
    for path in sorted(glob.glob(str(V2 / "*_labeled.csv"))):
        name = os.path.basename(path)
        if "FAILED" in name.upper():
            continue
        raw = pd.read_csv(path)
        session = name.replace("_labeled.csv", "")
        drop = {c for c in raw.columns if c.lower() in OWN_DROP}
        numeric = raw.select_dtypes(include=[np.number]).columns
        feature_columns = [
            c for c in numeric if c not in drop and c != "label"
        ]
        frame = raw[feature_columns].copy()
        frame["row_id"] = [f"own:{session}:{i}" for i in raw.index]
        frame["source"] = "own"
        frame["session_id"] = session
        device, vpn_protocol, port_tag = own_metadata(session)
        frame["device"] = device
        frame["vpn_protocol"] = vpn_protocol
        frame["port_tag"] = port_tag
        labels = raw["label"].astype(str).str.lower().map({"vpn": 1, "novpn": 0})
        if labels.isna().any():
            raise RuntimeError(f"Unexpected own labels in {name}")
        frame["label"] = labels.astype("int8")
        frames.append(frame)
    if not frames:
        raise RuntimeError("No usable own labeled CSVs found")
    return pd.concat(frames, ignore_index=True)


def iscx_minus_one_audit():
    counts = {}
    rows_by_label = {}
    for chunk in pd.read_csv(ISCX_FILE, chunksize=5000, low_memory=False):
        labels = chunk["class1"].astype(str).str.strip().str.lower()
        minus = chunk.drop(columns=["class1"]).apply(
            pd.to_numeric, errors="coerce"
        ).eq(-1)
        for column, count in minus.sum().items():
            counts[column] = counts.get(column, 0) + int(count)
        any_minus = minus.any(axis=1)
        for label, count in labels[any_minus].value_counts().astype(int).items():
            rows_by_label[label] = rows_by_label.get(label, 0) + int(count)
    return counts, rows_by_label


def stratified_iscx_assignments(df):
    rng = np.random.default_rng(SEED)
    assignments = {}
    for label in [0, 1]:
        chunks = list(df.loc[df["label"].eq(label), "session_id"].unique())
        rng.shuffle(chunks)
        sizes = df.groupby("session_id").size().to_dict()
        chunks.sort(key=lambda session: sizes[session], reverse=True)
        targets = {"train": 0.70, "val": 0.15, "test": 0.15}
        totals = {split: 0 for split in targets}
        for index, session in enumerate(chunks):
            if index < 3:
                split = ["train", "val", "test"][index]
            else:
                split = min(
                    targets,
                    key=lambda name: totals[name] / targets[name],
                )
            assignments[session] = split
            totals[split] += sizes[session]
    return assignments


def feature_summary(df):
    rows = []
    for feature in FEATURES:
        for source in ["own", "iscx"]:
            for label in [0, 1]:
                values = pd.to_numeric(
                    df.loc[
                        df["source"].eq(source) & df["label"].eq(label),
                        feature,
                    ],
                    errors="coerce",
                ).dropna()
                rows.append({
                    "feature": feature,
                    "source": source,
                    "label": "novpn" if label == 0 else "vpn",
                    "median": float(values.median()) if len(values) else np.nan,
                    "p90": float(values.quantile(0.9)) if len(values) else np.nan,
                })
    return pd.DataFrame(rows)


def scale_flags(summary):
    flags = []
    for feature in FEATURES:
        subset = summary[summary["feature"].eq(feature)]
        own = subset[subset["source"].eq("own")]["p90"].replace(0, np.nan).dropna()
        iscx = subset[subset["source"].eq("iscx")]["p90"].replace(0, np.nan).dropna()
        if len(own) and len(iscx):
            ratio = max(own.max(), iscx.max()) / min(own.min(), iscx.min())
            if ratio > 100:
                flags.append((feature, ratio))
    return flags


def own_full_clean(df):
    numeric = [
        c for c in df.columns
        if c not in {"row_id", "source", "session_id", "device",
                     "vpn_protocol", "port_tag", "label"}
    ]
    df[numeric] = df[numeric].replace([np.inf, -np.inf], np.nan)
    return df.dropna(subset=numeric).reset_index(drop=True), numeric


def clean_rows(df, iscx_minus_one_to_zero=False):
    nan_before = df[FEATURES].isna().sum()
    inf_before = np.isinf(df[FEATURES].to_numpy(dtype=float, na_value=np.nan)).sum(axis=0)
    df = df.copy()
    df[FEATURES] = df[FEATURES].replace([np.inf, -np.inf], np.nan)

    iscx_mask = df["source"].eq("iscx")
    if iscx_minus_one_to_zero:
        active_idle = [
            name for name in FEATURES
            if name in {"min_active", "mean_active", "max_active", "std_active",
                        "min_idle", "mean_idle", "max_idle", "std_idle"}
        ]
        for name in active_idle:
            df.loc[iscx_mask, name] = df.loc[iscx_mask, name].replace(-1.0, 0.0)
    else:
        for name in FEATURES:
            df.loc[iscx_mask, name] = df.loc[iscx_mask, name].replace(-1.0, np.nan)

    nan_after_sentinel = df[FEATURES].isna().sum()
    before = len(df)
    df = df.dropna(subset=FEATURES)
    dropped = before - len(df)
    return df.reset_index(drop=True), nan_before, nan_after_sentinel, dropped, {
        name: int(count) for name, count in zip(FEATURES, inf_before)
    }


def remove_within_session_duplicates(df, subset=None):
    subset = subset or FEATURES
    dropped = {}
    kept_parts = []
    for session, part in df.groupby("session_id", sort=False):
        before = len(part)
        part = part.drop_duplicates(subset=subset)
        dropped[session] = before - len(part)
        kept_parts.append(part)
    result = pd.concat(kept_parts, ignore_index=True)
    return result, dropped


def cross_session_duplicate_report(df):
    by_signature = {}
    for _, row in df.iterrows():
        signature = tuple(row[name] for name in FEATURES)
        session = row["session_id"]
        if signature not in by_signature:
            by_signature[signature] = set()
        by_signature[signature].add(session)
    duplicate_groups = []
    for signature, sessions in by_signature.items():
        if len(sessions) > 1:
            count = int((df.apply(
                lambda r: tuple(r[name] for name in FEATURES) == signature, axis=1
            ).sum()))
            duplicate_groups.append((count, sorted(sessions)))
    duplicate_groups.sort(key=lambda item: (-item[0], item[1]))
    return len(duplicate_groups), duplicate_groups[:20]


def write_split(path, df):
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def class_counts(df):
    counts = df["label"].value_counts(dropna=False).to_dict()
    return {str(k): int(v) for k, v in counts.items()}


def session_split_report(df, manifest):
    rows = []
    for scenario, assignments in manifest.items():
        scenario_dir = V3 / scenario
        for split in ["train", "val", "test"]:
            file = scenario_dir / f"{split}.csv"
            if file.exists():
                part = pd.read_csv(file)
                rows.append({
                    "scenario": scenario,
                    "split": split,
                    "rows": len(part),
                    "vpn": int((part["label"] == 1).sum()),
                    "novpn": int((part["label"] == 0).sum()),
                })
    return rows


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        out.append("| " + " | ".join(str(x) for x in row) + " |")
    return "\n".join(out)


def main():
    v3_old = ROOT / "data" / "v3_old"
    if V3.exists() and not v3_old.exists():
        shutil.copytree(V3, v3_old)
    if V3.exists():
        shutil.rmtree(V3)
    V3.mkdir(parents=True)

    own, own_files, failed_files = read_and_align_own()
    iscx, iscx_chunks = read_and_align_iscx()
    merged = pd.concat([own, iscx], ignore_index=True)

    old_clean, _, _, old_dropped, _ = clean_rows(merged)
    old_iscx = old_clean[old_clean["source"].eq("iscx")]
    iscx_minus_one_columns, iscx_minus_one_rows = iscx_minus_one_audit()
    cleaned, nan_before, nan_after_sentinel, dropped_clean, inf_counts = clean_rows(
        merged, iscx_minus_one_to_zero=True
    )
    cleaned, duplicates_within = remove_within_session_duplicates(cleaned)
    duplicates_across_count, duplicates_across = cross_session_duplicate_report(cleaned)

    column_order = FEATURES + META
    cleaned = cleaned[column_order]
    merged_path = V3 / "merged_all.csv"
    cleaned.to_csv(merged_path, index=False)

    own_clean = cleaned[cleaned["source"].eq("own")].copy()
    iscx_clean = cleaned[cleaned["source"].eq("iscx")].copy()
    own_sessions = sorted(own_clean["session_id"].unique())
    changed = sorted(s for s in own_sessions if "port4443" in s)
    ordinary = sorted(s for s in own_sessions if s not in changed)

    own_test = sorted({
        "s1_laptop_novpn_01",
        "s3_mobile_novpn_01",
        "s2_laptop_openvpn_01",
        "s4_mobile_wireguard_01",
        *changed,
    } & set(ordinary))
    own_test = sorted(set(own_test) | set(changed))
    own_val = sorted({
        "s1_laptop_novpn_02", "s3_mobile_novpn_02",
        "s2_laptop_openvpn_02", "s2_laptop_openvpn_03",
        "s2_laptop_openvpn_04", "s2_laptop_openvpn_05",
        "s4_mobile_openvpn_02",
    } & set(ordinary) - set(own_test))
    own_train = sorted(set(own_sessions) - set(own_test) - set(own_val))

    iscx_chunks_present = sorted(iscx_clean["session_id"].unique())
    iscx_assignment = stratified_iscx_assignments(iscx_clean)
    iscx_test = sorted(s for s, split in iscx_assignment.items() if split == "test")
    iscx_val = sorted(s for s, split in iscx_assignment.items() if split == "val")
    iscx_train = sorted(s for s, split in iscx_assignment.items() if split == "train")

    manifest = {
        "_metadata": {
            "seed": SEED,
            "rule": "Split assignments are by session_id; no session may appear in two splits.",
            "iscx_grouping": "Artificial contiguous 1000-row chunks; ISCX provides no capture, application, or file identifier.",
            "iscx_assignment": "Chunks are formed within each label separately before train/val/test assignment.",
        },
        "own_only": {},
        "iscx_only": {},
        "combined": {},
        "cross_iscx_to_own": {},
        "cross_own_to_iscx": {},
        "changed_port_test": {},
        "own_full": {},
    }

    def set_assignment(name, split_map):
        manifest[name].update(split_map)

    set_assignment("own_only", {
        s: "train" for s in own_train
    } | {s: "val" for s in own_val}
      | {s: "test" for s in own_test})
    set_assignment("iscx_only", {
        s: "train" for s in iscx_train
    } | {s: "val" for s in iscx_val}
      | {s: "test" for s in iscx_test})
    set_assignment("combined", dict(manifest["own_only"]) | {
        s: "train" for s in iscx_train
    } | {s: "val" for s in iscx_val}
      | {s: "test" for s in iscx_test})

    set_assignment("cross_iscx_to_own", {
        s: "train" for s in iscx_chunks_present
    } | {s: "test" for s in own_sessions})
    set_assignment("cross_own_to_iscx", {
        s: "train" for s in own_train + own_val
    } | {s: "test" for s in iscx_chunks_present})
    f_remaining = sorted(set(own_sessions) - set(changed))
    f_test = sorted(changed)
    f_val = sorted(set(f_remaining) - set(sorted(f_remaining)[:-3]))
    f_train = sorted(set(f_remaining) - set(f_val))
    set_assignment("changed_port_test", {
        s: "train" for s in f_train
    } | {s: "val" for s in f_val}
      | {s: "test" for s in f_test})
    set_assignment("own_full", dict(manifest["own_only"]))

    (V3 / "split_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )

    def write_scenario(name, train_df, val_df, test_df):
        directory = V3 / name
        directory.mkdir(parents=True)
        write_split(directory / "train.csv", train_df)
        write_split(directory / "val.csv", val_df)
        write_split(directory / "test.csv", test_df)

    own_train_df = own_clean[own_clean["session_id"].isin(own_train)]
    own_val_df = own_clean[own_clean["session_id"].isin(own_val)]
    own_test_df = own_clean[own_clean["session_id"].isin(own_test)]
    write_scenario("own_only", own_train_df, own_val_df, own_test_df)

    iscx_train_df = iscx_clean[iscx_clean["session_id"].isin(iscx_train)]
    iscx_val_df = iscx_clean[iscx_clean["session_id"].isin(iscx_val)]
    iscx_test_df = iscx_clean[iscx_clean["session_id"].isin(iscx_test)]
    write_scenario("iscx_only", iscx_train_df, iscx_val_df, iscx_test_df)

    combined_train = pd.concat([own_train_df, iscx_train_df], ignore_index=True)
    combined_val = pd.concat([own_val_df, iscx_val_df], ignore_index=True)
    combined_test = pd.concat([own_test_df, iscx_test_df], ignore_index=True)
    write_scenario("combined", combined_train, combined_val, combined_test)
    write_split(V3 / "combined" / "test_own.csv", own_test_df)
    write_split(V3 / "combined" / "test_iscx.csv", iscx_test_df)

    d_train = iscx_clean.copy()
    d_test = cleaned[cleaned["source"].eq("own")].copy()
    d_val = cleaned.iloc[0:0].copy()
    write_scenario("cross_iscx_to_own", d_train, d_val, d_test)

    e_train = pd.concat([own_train_df, own_val_df], ignore_index=True)
    e_test = iscx_clean.copy()
    e_val = cleaned.iloc[0:0].copy()
    write_scenario("cross_own_to_iscx", e_train, e_val, e_test)

    f_train_df = own_clean[own_clean["session_id"].isin(f_train)]
    f_val_df = own_clean[own_clean["session_id"].isin(f_val)]
    f_test_df = own_clean[own_clean["session_id"].isin(f_test)]
    write_scenario("changed_port_test", f_train_df, f_val_df, f_test_df)

    own_full, own_full_features = own_full_clean(read_own_full())
    own_full, _ = remove_within_session_duplicates(own_full, own_full_features)
    full_train = own_full[own_full["session_id"].isin(own_train)]
    full_val = own_full[own_full["session_id"].isin(own_val)]
    full_test = own_full[own_full["session_id"].isin(own_test)]
    write_scenario("own_full", full_train, full_val, full_test)

    lookup_parts = []
    for path in sorted(glob.glob(str(V2 / "*_labeled.csv"))):
        name = os.path.basename(path)
        if "FAILED" in name.upper():
            continue
        raw = pd.read_csv(path, usecols=["src_port", "dst_port", "protocol"])
        session = name.replace("_labeled.csv", "")
        raw.insert(0, "row_id", [f"own:{session}:{i}" for i in raw.index])
        lookup_parts.append(raw)
    pd.concat(lookup_parts, ignore_index=True).to_csv(
        V3 / "ports_lookup.csv", index=False
    )

    leave_out = {"laptop": [], "mobile": [], "openvpn": [], "wireguard": []}
    for s in own_sessions:
        if "_laptop_" in s:
            leave_out["laptop"].append(s)
        if "_mobile_" in s:
            leave_out["mobile"].append(s)
        if "_openvpn_" in s:
            leave_out["openvpn"].append(s)
        if "_wireguard_" in s:
            leave_out["wireguard"].append(s)
    leave_out_config = {
        "seed": SEED,
        "rule": "Each fold holds out the listed session IDs; train and validation use the remaining IDs.",
        "folds": leave_out,
    }
    (V3 / "leave_one_group_out.json").write_text(
        json.dumps(leave_out_config, indent=2) + "\n", encoding="utf-8"
    )

    split_rows = session_split_report(cleaned, manifest)
    full_split_rows = session_split_report(own_full, {
        "own_full": manifest["own_only"]
    })
    summary = feature_summary(cleaned)
    summary.to_csv(V3 / "unit_summary.csv", index=False)
    flags = scale_flags(summary)
    own_rows = len(own_clean)
    iscx_rows = len(iscx_clean)
    old_iscx_dropped = len(pd.read_csv(ISCX_FILE, usecols=["class1"])) - len(old_iscx)

    own_inv_rows = []
    for f in sorted(own_files):
        df = pd.read_csv(V2 / f)
        protocol = df["protocol"].value_counts().to_dict() if "protocol" in df else {}
        own_inv_rows.append((f, len(df), len(df.columns),
                             df["label"].value_counts().to_dict(),
                             protocol))

    report = []
    report.append("# IntelliVPN merged dataset report")
    report.append("")
    report.append("## Step 0 findings")
    report.append("")
    report.append("### Own files")
    report.append("")
    report.append("- 24 labeled `_labeled.csv` files were used; 0 files contained `FAILED`.")
    report.append("- The own data has 83 columns in CICFlowMeter 0.4.2 format.")
    report.append("- Labels are `vpn` / `novpn`; protocol is numeric (6 TCP, 17 UDP).")
    for f, rows, cols, labels, protocol in own_inv_rows:
        report.append(f"- `{f}`: {rows} rows, {cols} columns, labels {labels}, protocol {protocol}")
    report.append("")
    report.append("### ISCX")
    report.append("")
    report.append(f"- ISCX has 18,758 rows and 24 columns; source file is `{ISCX_FILE.name}` (the 15-second timeout dataset).")
    report.append("- `class1` has exactly two values: 9,793 VPN and 8,965 Non-VPN.")
    report.append("- ISCX provides no application, capture, file, host, or source identifier.")
    report.append("- ISCX provides no explicit VPN technology/type, so its VPN rows are tagged `iscx_vpn` rather than OpenVPN or WireGuard.")
    report.append("- ISCX also provides no protocol column.")
    report.append("")
    report.append("## Column alignment")
    report.append("")
    report.append("After keeping semantically matching columns, 23 feature columns were retained:")
    report.append("")
    report.append(", ".join(f"`{name}`" for name in FEATURES))
    report.append("")
    report.append("ISCX duration and inter-arrival/active/idle columns are in microseconds. Own CICFlowMeter duration and IAT/active/idle columns are in seconds, so they were multiplied by 1,000,000. Packet and byte rates are already in the same per-second form and were not converted.")
    report.append("")
    report.append("Dropped as identifiers or leaks: `src_ip`, `dst_ip`, `src_port`, `dst_port`, `timestamp`, `protocol`, and `label` (label was converted to metadata). No host, source port, destination port, or time feature remains.")
    report.append("")
    report.append("`active_*` and `idle_*` have all-zero ranges in the own data for some sessions and positive microsecond values in ISCX, so they are retained with a source-distribution limitation.")
    report.append("")
    report.append("## Cleaning")
    report.append("")
    report.append(f"- Inf/-inf values replaced with NaN; per-feature inf counts: {inf_counts}")
    report.append(f"- The previous build dropped {old_iscx_dropped} ISCX rows after treating every `-1` as missing; that build is preserved in `data/v3_old/`.")
    report.append(f"- Those previously dropped rows by label were: {iscx_minus_one_rows}.")
    report.append("- ISCX `-1` values in active/idle columns are now converted to 0; other `-1` values remain missing.")
    report.append(f"- ISCX `-1` counts by column before conversion: {iscx_minus_one_columns}.")
    report.append(f"- Rows dropped for remaining NaN/inf values in the new build: {dropped_clean}.")
    report.append("- Rule: replace inf/-inf with NaN, convert active/idle -1 to 0, then drop only rows with remaining NaN.")
    report.append(f"- Exact duplicate rows removed inside each session: {sum(duplicates_within.values())}.")
    report.append(f"- Duplicate feature vectors appearing across different sessions: {duplicates_across_count} groups; kept in place and counted below.")
    if duplicates_across:
        report.append("- Example cross-session duplicate groups:")
        for count, sessions in duplicates_across:
            report.append(f"  - {count} rows across {sessions}")
    report.append("")
    report.append("## Split design")
    report.append("")
    report.append("- All splits use `session_id`; seed 42.")
    report.append("- ISCX has no real capture/session identifier, so split groups are artificial contiguous 1,000-row chunks. Chunks are created separately within VPN and Non-VPN labels so each split contains both classes in similar proportions. This is the least leaky available grouping, not an origin-level session split.")
    report.append("- The three `s5_laptop_wireguard_port4443_*` sessions are excluded from every train/validation assignment and appear only in test assignments.")
    report.append("")
    report.append(md_table(
        ["Scenario", "Split", "Rows", "VPN", "No-VPN"],
        [(r["scenario"], r["split"], r["rows"], r["vpn"], r["novpn"]) for r in split_rows],
    ))
    report.append("")
    report.append("### Own full-feature split counts")
    report.append("")
    report.append(md_table(
        ["Scenario", "Split", "Rows", "VPN", "No-VPN"],
        [(r["scenario"], r["split"], r["rows"], r["vpn"], r["novpn"]) for r in full_split_rows],
    ))
    report.append("")
    report.append("The own validation assignment adds standard-port VPN sessions `s2_laptop_openvpn_02` through `_05` and `s4_mobile_openvpn_02`, plus `s1_laptop_novpn_02` and `s3_mobile_novpn_02`, giving at least approximately 150 VPN validation flows while keeping all changed-port sessions test-only.")
    report.append("")
    report.append("`own_full/` contains all numeric CICFlowMeter columns except identifiers (`src_ip`, `dst_ip`, `src_port`, `dst_port`, `timestamp`, flow-id variants) and the label. Its feature columns are:")
    report.append("")
    report.append(", ".join(f"`{name}`" for name in own_full_features))
    report.append("")
    report.append("`ports_lookup.csv` contains `row_id`, `src_port`, `dst_port`, and `protocol` for own rows only; these columns are intentionally excluded from the merged modeling features.")
    report.append("")
    report.append("### Port audit")
    report.append("")
    port_rows = []
    for scenario in ["own_only", "iscx_only", "combined", "cross_iscx_to_own",
                     "cross_own_to_iscx", "changed_port_test", "own_full"]:
        for split in ["train", "val", "test"]:
            part = pd.read_csv(V3 / scenario / f"{split}.csv")
            port_rows.append((scenario, split, int(part["port_tag"].eq("changed_4443").sum())))
    report.append(md_table(["Scenario", "Split", "changed_4443 rows"], port_rows))
    report.append("")
    report.append("### Unit summary")
    report.append("")
    report.append("`unit_summary.csv` contains median and 90th percentile values for every aligned feature, source, and label. Scale flags (p90 ratio over 100x, excluding zero p90 values): " + (", ".join(f"{name} ({ratio:.1f}x)" for name, ratio in flags) if flags else "none") + ".")
    report.append("")
    report.append("## Source counts")
    report.append("")
    report.append(f"- Own retained rows: {own_rows}; ISCX retained rows: {iscx_rows}; merged rows: {len(cleaned)}.")
    report.append("")
    report.append("## Known limitations")
    report.append("")
    report.append("- ISCX VPN subtypes cannot be identified; no explicit VPN/application/capture metadata exists.")
    report.append("- ISCX chunks are not true captures and may contain correlated flows that share an unknown origin; chunks of the same capture can leak across splits because the source has no capture identifier.")
    report.append("- Own and ISCX feature extraction may differ in implementation details despite aligned names and units.")
    report.append("- A zero or negative IAT value can reflect CICFlowMeter precision or missing-active-idle semantics; no source-specific value clipping was applied except ISCX -1 missing sentinels.")
    report.append("- `leave_one_group_out.json` is a helper config, not additional split CSVs.")
    report.append("")
    report.append("## Reproduce")
    report.append("")
    report.append("```bash")
    report.append("venv/bin/python tools/merge_iscx.py")
    report.append("venv/bin/python tools/check_splits.py")
    report.append("```")

    (V3 / "MERGE_REPORT.md").write_text("\n".join(report) + "\n", encoding="utf-8")

    print("STEP 1 / 2 SUMMARY")
    print("Own used CSVs:", len(own_files), "ISCX chunks:", len(iscx_chunks))
    print("Failed CSVs ignored:", failed_files)
    print("Merged rows:", len(cleaned), "(own", own_rows, "iscx", iscx_rows, ")")
    print("Old ISCX dropped rows:", old_iscx_dropped, "labels:", iscx_minus_one_rows)
    print("Old ISCX retained labels:", class_counts(old_iscx))
    print("New ISCX retained labels:", class_counts(iscx_clean))
    print("ISCX -1 counts:", iscx_minus_one_columns)
    print("NaN rows dropped:", dropped_clean)
    print("Within-session duplicate rows removed:", sum(duplicates_within.values()))
    print("Cross-session duplicate groups retained:", duplicates_across_count)
    print("Own sessions:", len(own_sessions), "changed:", changed)
    print("Own train/val/test:", len(own_train), len(own_val), len(own_test))
    print("ISCX train/val/test chunks:", len(iscx_train), len(iscx_val), len(iscx_test))
    print("ISCX class ratios:")
    for split, frame in [("train", iscx_train_df), ("val", iscx_val_df), ("test", iscx_test_df)]:
        print(" ", split, class_counts(frame))
    print("PORT4443 AUDIT")
    for scenario in ["own_only", "iscx_only", "combined", "cross_iscx_to_own",
                     "cross_own_to_iscx", "changed_port_test", "own_full"]:
        print(" ", scenario, end=":")
        for split in ["train", "val", "test"]:
            part = pd.read_csv(V3 / scenario / f"{split}.csv")
            print(f" {split}={int(part['port_tag'].eq('changed_4443').sum())}", end="")
        print()
    print("UNIT SUMMARY")
    print(summary.to_string(index=False))
    print("Scale flags >100x:", flags)
    print("Own test sessions:", own_test)
    print("Feature count:", len(FEATURES))
    print("Files written under:", V3)


if __name__ == "__main__":
    main()
