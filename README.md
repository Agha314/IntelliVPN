# IntelliVPN: ML-based VPN traffic detection

IntelliVPN detects OpenVPN and WireGuard traffic from **flow statistics only** (packet sizes, timing, rates). It never inspects payload content. It was built as a Computer Networks term project.

## Why not just check the port?

A port rule fails as soon as the VPN moves to another port. We tested WireGuard on UDP 4443, which was never used in training.

| Method | Test F1 | Recall on port 4443 |
|---|---|---|
| Port heuristic | 0.625 | 0.000 |
| Decision Tree | 0.949 | 0.963 |
| **Random Forest** | **0.993** | **0.988** |

Test set: 2,009 flows (299 VPN, 1,710 non-VPN), split by capture session.

## How it works

```mermaid
flowchart LR
    C[Client VM or phone] -->|OpenVPN / WireGuard| S[VPN server VM]
    S --> I[Internet]
    C -. packets .-> F[CICFlowMeter + Scapy]
    F --> M[Random Forest]
    M --> D[Flask dashboard]
```

Phone traffic is captured on a Windows hotspot with TShark, streamed over SSH to the VM, and replayed with tcpreplay onto a dummy interface.

## Setup

Tested with Python 3.12 on Linux.

```bash
git clone https://github.com/Agha314/IntelliVPN.git
cd IntelliVPN
python3 -m venv venv
venv/bin/pip install -r requirements.txt
patch -p0 < tools/cicflowmeter_timeout.patch
```

The patch shortens CICFlowMeter's flow export timing. Without it, a long VPN tunnel produces very few flows.

## Usage

Run the dashboard:

```bash
sudo bash tools/setup_sudo.sh   # once; installs a restricted capture helper
venv/bin/python tools/dashboard.py
```

Open <http://127.0.0.1:5000>. Set the capture interface for your machine. Raw packet captures are not included in this repository.

Classify a CICFlowMeter CSV:

```bash
venv/bin/python tools/predict_flows.py input.csv --output predictions.csv
```

More details are in [README_LIVE.md](README_LIVE.md).

## Live tests

| Scenario | Flows | Flagged as VPN |
|---|---|---|
| Normal browsing, no VPN | 25 | 0 |
| OpenVPN | 29 | 28 |
| WireGuard, port 51820 | 22 | 22 |
| WireGuard, port 4443 | 23 | 23 |
| DNS over UDP, no VPN | 20 | 0 |
| Bulk UDP (iperf3), no VPN | 17 | 0 |

## Network overhead

Mean TCP throughput (iperf3, 3 runs): direct 379 Mbps, OpenVPN 15.5 Mbps, WireGuard 14.0 Mbps, WireGuard with monitoring 14.3 Mbps. Monitoring caused no measurable throughput loss. Under load, packet capture used about 67% of one CPU core. These numbers are specific to our VM lab.

## Data

- `data/v3/` holds the processed feature tables and train/validation/test splits. The final model uses `data/v3/own_full/`.
- `data/v3/merged_all.csv` combines our flows with rows from **ISCXVPN2016** (Canadian Institute for Cybersecurity, University of New Brunswick).

Citation: G. Draper-Gil, A. H. Lashkari, M. Mamun, A. A. Ghorbani, "Characterization of Encrypted and VPN Traffic Using Time-Related Features," ICISSP 2016.

The scripts that rebuild these splits need intermediate files that are not published.

## Limitations

- Small dataset from a single lab, with limited variety of non-VPN captures.
- Only two hard non-VPN UDP cases tested (DNS and iperf3). No QUIC or video calls in live tests.
- Only one live OpenVPN session.
- Adding ISCXVPN2016 did not help: a model trained on it performed poorly on our traffic.
- The model may rely on tunnel packet-size patterns.
- Only OpenVPN and WireGuard are covered.

## Team

- Muhammad Agha
- Jahangeer
