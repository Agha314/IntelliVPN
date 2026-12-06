# Notes

## 2026-11-20

- Added `tools/merge_iscx.py` and `tools/check_splits.py`.
- Merged the usable own labeled CSVs with ISCX into `data/v3/merged_all.csv`.
- Added leak-free session/chunk-based split CSVs and `data/v3/split_manifest.json`.
- Rebuilt `data/v3` with active/idle `-1 -> 0` handling, label-stratified ISCX chunks, port audits, `own_full`, stable `row_id` values, `ports_lookup.csv`, and `unit_summary.csv`; the prior build is in `data/v3_old`.
- Reproduce with:
  - `venv/bin/python tools/merge_iscx.py`
  - `venv/bin/python tools/check_splits.py`

## 2026-11-21
- Trained lean v3 baselines with seed 42; data/v2, data/v3, data/v3_old, and data/raw were unchanged.
- Generated `tools/train_baselines.py`, `results/baseline_results.csv`, and `results/feature_importance_rf.csv`.
- C1 label shuffle passed near-chance control: F1=0.019, ROC-AUC=0.446.
- C2 device-only RF F1=0.148; no strong device confound detected.

## How to run
- Package the final detector: `venv/bin/python tools/package_final_detector.py`
- Predict a CICFlowMeter CSV: `venv/bin/python tools/predict_flows.py INPUT.csv --output predictions.csv --threshold 0.5`
- Required model files: `models/vpn_rf.joblib` and `models/feature_list.json`
- For live dashboard controls, run once: `sudo bash tools/setup_sudo.sh`; then start `venv/bin/python tools/dashboard.py` as the project user.
- Forward the dashboard with `ssh -p 2223 -L 5000:127.0.0.1:5000 <user>@<server>` and open `http://127.0.0.1:5000`. Use the dashboard buttons for capture/mobile controls; run the Windows CMD sender command manually.

## Live pipeline
- Live capture, replay, prediction, and dashboard code are under `tools/`; configuration is in `config.yaml`.
- The live exporter writes flow statistics to `live/flows.csv`; the dashboard tails it and stores bounded detection results in `live/detections.db`.
