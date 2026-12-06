# Processed baseline data

These files come from the existing `data/v3/own_full` session split. `val.csv` is retained so baseline scripts can tune on validation and then refit on train plus validation, as `tools/train_baselines.py` does.

| File | Rows | Non-VPN | VPN | Purpose |
|---|---:|---:|---:|---|
| `train.csv` | 3499 | 3038 | 461 | Training split with model features and metadata. |
| `train_ports.csv` | 3499 | 3038 | 461 | Training labels and ports for the port heuristic only. |
| `val.csv` | 1394 | 1069 | 325 | Validation split used for hyperparameter selection. |
| `val_ports.csv` | 1394 | 1069 | 325 | Validation labels and ports for the port heuristic only. |
| `test.csv` | 2009 | 1710 | 299 | Held-out own_full test split. |
| `test_ports.csv` | 2009 | 1710 | 299 | Test labels and ports for the port heuristic only. |
| `changed_port_test.csv` | 163 | 0 | 163 | Changed-port VPN rows selected from the own_full test split. |
| `changed_port_test_ports.csv` | 163 | 0 | 163 | Changed-port labels and ports for the port heuristic only. |

`features.txt` is the ordered feature list read from `models/feature_list.json`. The feature CSVs exclude IP addresses, ports, and timestamps; missing and infinite values use train-split medians.
