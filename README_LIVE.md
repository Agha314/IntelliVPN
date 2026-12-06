# IntelliVPN live pipeline

Install the single-purpose privileged control helper once:

```bash
sudo bash tools/setup_sudo.sh
```

Start the dashboard as the project user:

```bash
venv/bin/python tools/dashboard.py
```

From the workstation, forward the dashboard port and open it locally:

```bash
ssh -p 2223 -L 5000:127.0.0.1:5000 <user>@<server>
```

Open <http://127.0.0.1:5000>. Use the interface dropdown and capture controls. For mobile replay, use **Setup mobile0**, select `mobile0`, start capture, start the injector, then run the Windows CMD sender command manually. Use **Check packets** to inspect mobile0 traffic and **Reset data** to empty the live data files while retaining their header/schema.

The dashboard only sees packets that pass through the selected capture interface. Stop capture and injector with their dashboard buttons; stop the dashboard with `Ctrl+C` in its terminal.

Offline demo (no root):

```bash
tools/run_live.sh pcap data/raw/s1_laptop_novpn_01.pcap
tools/run_live.sh pcap data/raw/s2_laptop_openvpn_01.pcap
tools/run_live.sh dashboard
```

Files: `live/flows.csv` (capture rows), `live/detections.db` (predictions), and `config.yaml` (model and pipeline settings). Model swaps require only changing `model_dir`; both `vpn_rf.joblib` and `feature_list.json` must exist in that folder.

Reset only the live scenario files while both capture and dashboard are stopped:

```bash
tools/reset_live.sh
```

SQLite database: table `detections`.

Columns: `id`, `timestamp`, `flow_start`, `src_ip`, `dst_ip`, `src_port`, `dst_port`, `protocol`, `capture_interface`, `capture_mode`, `vpn_probability`, `predicted_label`.

`timestamp` is wall-clock insertion time used to determine dashboard windows and capture stopped state. `flow_start` is the CICFlowMeter flow-start packet time. Therefore **"Flagged last 60 s" uses wall-clock `timestamp`**, not pcap flow time or `flow_start`.
