# IntelliVPN merged dataset report

## Step 0 findings

### Own files

- 24 labeled `_labeled.csv` files were used; 0 files contained `FAILED`.
- The own data has 83 columns in CICFlowMeter 0.4.2 format.
- Labels are `vpn` / `novpn`; protocol is numeric (6 TCP, 17 UDP).
- `s1_laptop_novpn_01_labeled.csv`: 998 rows, 83 columns, labels {'novpn': 998}, protocol {17: 601, 6: 397}
- `s1_laptop_novpn_02_labeled.csv`: 747 rows, 83 columns, labels {'novpn': 747}, protocol {17: 424, 6: 323}
- `s1_laptop_novpn_03_labeled.csv`: 2475 rows, 83 columns, labels {'novpn': 2475}, protocol {17: 1389, 6: 1086}
- `s2_laptop_openvpn_01_labeled.csv`: 55 rows, 83 columns, labels {'vpn': 55}, protocol {17: 55}
- `s2_laptop_openvpn_02_labeled.csv`: 56 rows, 83 columns, labels {'vpn': 56}, protocol {17: 56}
- `s2_laptop_openvpn_03_labeled.csv`: 57 rows, 83 columns, labels {'vpn': 57}, protocol {17: 57}
- `s2_laptop_openvpn_04_labeled.csv`: 84 rows, 83 columns, labels {'vpn': 84}, protocol {17: 84}
- `s2_laptop_openvpn_05_labeled.csv`: 78 rows, 83 columns, labels {'vpn': 78}, protocol {17: 78}
- `s2_laptop_wireguard_01_labeled.csv`: 63 rows, 83 columns, labels {'vpn': 63}, protocol {17: 63}
- `s2_laptop_wireguard_02_labeled.csv`: 53 rows, 83 columns, labels {'vpn': 53}, protocol {17: 53}
- `s3_mobile_novpn_01_labeled.csv`: 725 rows, 83 columns, labels {'novpn': 725}, protocol {17: 529, 6: 196}
- `s3_mobile_novpn_02_labeled.csv`: 324 rows, 83 columns, labels {'novpn': 324}, protocol {17: 212, 6: 112}
- `s3_mobile_novpn_03_labeled.csv`: 577 rows, 83 columns, labels {'novpn': 577}, protocol {6: 367, 17: 210}
- `s4_mobile_openvpn_01_labeled.csv`: 70 rows, 83 columns, labels {'vpn': 70}, protocol {17: 70}
- `s4_mobile_openvpn_02_labeled.csv`: 50 rows, 83 columns, labels {'vpn': 50}, protocol {17: 50}
- `s4_mobile_openvpn_03_labeled.csv`: 56 rows, 83 columns, labels {'vpn': 56}, protocol {17: 56}
- `s4_mobile_openvpn_04_labeled.csv`: 54 rows, 83 columns, labels {'vpn': 54}, protocol {17: 54}
- `s4_mobile_wireguard_01_labeled.csv`: 81 rows, 83 columns, labels {'vpn': 81}, protocol {17: 81}
- `s4_mobile_wireguard_02_labeled.csv`: 57 rows, 83 columns, labels {'vpn': 57}, protocol {17: 57}
- `s4_mobile_wireguard_03_labeled.csv`: 54 rows, 83 columns, labels {'vpn': 54}, protocol {17: 54}
- `s4_mobile_wireguard_04_labeled.csv`: 54 rows, 83 columns, labels {'vpn': 54}, protocol {17: 54}
- `s5_laptop_wireguard_port4443_01_labeled.csv`: 54 rows, 83 columns, labels {'vpn': 54}, protocol {17: 54}
- `s5_laptop_wireguard_port4443_02_labeled.csv`: 53 rows, 83 columns, labels {'vpn': 53}, protocol {17: 53}
- `s5_laptop_wireguard_port4443_03_labeled.csv`: 56 rows, 83 columns, labels {'vpn': 56}, protocol {17: 56}

### ISCX

- ISCX has 18,758 rows and 24 columns; source file is `TimeBasedFeatures-Dataset-15s-VPN.csv` (the 15-second timeout dataset).
- `class1` has exactly two values: 9,793 VPN and 8,965 Non-VPN.
- ISCX provides no application, capture, file, host, or source identifier.
- ISCX provides no explicit VPN technology/type, so its VPN rows are tagged `iscx_vpn` rather than OpenVPN or WireGuard.
- ISCX also provides no protocol column.

## Column alignment

After keeping semantically matching columns, 23 feature columns were retained:

`duration`, `total_fiat`, `total_biat`, `min_fiat`, `min_biat`, `max_fiat`, `max_biat`, `mean_fiat`, `mean_biat`, `flowPktsPerSecond`, `flowBytesPerSecond`, `min_flowiat`, `max_flowiat`, `mean_flowiat`, `std_flowiat`, `min_active`, `mean_active`, `max_active`, `std_active`, `min_idle`, `mean_idle`, `max_idle`, `std_idle`

ISCX duration and inter-arrival/active/idle columns are in microseconds. Own CICFlowMeter duration and IAT/active/idle columns are in seconds, so they were multiplied by 1,000,000. Packet and byte rates are already in the same per-second form and were not converted.

Dropped as identifiers or leaks: `src_ip`, `dst_ip`, `src_port`, `dst_port`, `timestamp`, `protocol`, and `label` (label was converted to metadata). No host, source port, destination port, or time feature remains.

`active_*` and `idle_*` have all-zero ranges in the own data for some sessions and positive microsecond values in ISCX, so they are retained with a source-distribution limitation.

## Cleaning

- Inf/-inf values replaced with NaN; per-feature inf counts: {'duration': 0, 'total_fiat': 0, 'total_biat': 0, 'min_fiat': 0, 'min_biat': 0, 'max_fiat': 0, 'max_biat': 0, 'mean_fiat': 0, 'mean_biat': 0, 'flowPktsPerSecond': 0, 'flowBytesPerSecond': 0, 'min_flowiat': 0, 'max_flowiat': 0, 'mean_flowiat': 0, 'std_flowiat': 0, 'min_active': 0, 'mean_active': 0, 'max_active': 0, 'std_active': 0, 'min_idle': 0, 'mean_idle': 0, 'max_idle': 0, 'std_idle': 0}
- The previous build dropped 11663 ISCX rows after treating every `-1` as missing; that build is preserved in `data/v3_old/`.
- Those previously dropped rows by label were: {'non-vpn': 6002, 'vpn': 5661}.
- ISCX `-1` values in active/idle columns are now converted to 0; other `-1` values remain missing.
- ISCX `-1` counts by column before conversion: {'duration': 0, 'total_fiat': 2641, 'total_biat': 3637, 'min_fiat': 2641, 'min_biat': 3637, 'max_fiat': 0, 'max_biat': 0, 'mean_fiat': 0, 'mean_biat': 0, 'flowPktsPerSecond': 0, 'flowBytesPerSecond': 0, 'min_flowiat': 581, 'max_flowiat': 532, 'mean_flowiat': 0, 'std_flowiat': 0, 'min_active': 11355, 'mean_active': 0, 'max_active': 11355, 'std_active': 0, 'min_idle': 11355, 'mean_idle': 0, 'max_idle': 11355, 'std_idle': 0}.
- Rows dropped for remaining NaN/inf values in the new build: 0.
- Rule: replace inf/-inf with NaN, convert active/idle -1 to 0, then drop only rows with remaining NaN.
- Exact duplicate rows removed inside each session: 757.
- Duplicate feature vectors appearing across different sessions: 49 groups; kept in place and counted below.
- Example cross-session duplicate groups:
  - 12 rows across ['iscx_nonvpn_chunk_0000', 'iscx_nonvpn_chunk_0001', 'iscx_nonvpn_chunk_0002', 'iscx_nonvpn_chunk_0004', 'iscx_nonvpn_chunk_0011', 'iscx_vpn_chunk_0000', 'iscx_vpn_chunk_0001', 'iscx_vpn_chunk_0002', 'iscx_vpn_chunk_0003', 'iscx_vpn_chunk_0004', 'iscx_vpn_chunk_0005', 'iscx_vpn_chunk_0007']
  - 6 rows across ['s1_laptop_novpn_01', 's1_laptop_novpn_02', 's1_laptop_novpn_03', 's3_mobile_novpn_01', 's3_mobile_novpn_03', 's4_mobile_wireguard_02']
  - 3 rows across ['iscx_nonvpn_chunk_0000', 'iscx_vpn_chunk_0001', 'iscx_vpn_chunk_0004']
  - 3 rows across ['iscx_nonvpn_chunk_0001', 'iscx_vpn_chunk_0000', 'iscx_vpn_chunk_0004']
  - 3 rows across ['iscx_nonvpn_chunk_0001', 'iscx_vpn_chunk_0004', 'iscx_vpn_chunk_0005']
  - 3 rows across ['iscx_nonvpn_chunk_0002', 'iscx_vpn_chunk_0000', 'iscx_vpn_chunk_0004']
  - 2 rows across ['iscx_nonvpn_chunk_0000', 'iscx_vpn_chunk_0001']
  - 2 rows across ['iscx_nonvpn_chunk_0000', 'iscx_vpn_chunk_0004']
  - 2 rows across ['iscx_nonvpn_chunk_0000', 'iscx_vpn_chunk_0004']
  - 2 rows across ['iscx_nonvpn_chunk_0000', 'iscx_vpn_chunk_0004']
  - 2 rows across ['iscx_nonvpn_chunk_0001', 'iscx_nonvpn_chunk_0002']
  - 2 rows across ['iscx_nonvpn_chunk_0001', 'iscx_nonvpn_chunk_0002']
  - 2 rows across ['iscx_nonvpn_chunk_0001', 'iscx_vpn_chunk_0000']
  - 2 rows across ['iscx_nonvpn_chunk_0001', 'iscx_vpn_chunk_0004']
  - 2 rows across ['iscx_nonvpn_chunk_0001', 'iscx_vpn_chunk_0004']
  - 2 rows across ['iscx_nonvpn_chunk_0001', 'iscx_vpn_chunk_0004']
  - 2 rows across ['iscx_nonvpn_chunk_0001', 'iscx_vpn_chunk_0004']
  - 2 rows across ['iscx_nonvpn_chunk_0001', 'iscx_vpn_chunk_0004']
  - 2 rows across ['iscx_nonvpn_chunk_0001', 'iscx_vpn_chunk_0004']
  - 2 rows across ['iscx_nonvpn_chunk_0001', 'iscx_vpn_chunk_0004']

## Split design

- All splits use `session_id`; seed 42.
- ISCX has no real capture/session identifier, so split groups are artificial contiguous 1,000-row chunks. Chunks are created separately within VPN and Non-VPN labels so each split contains both classes in similar proportions. This is the least leaky available grouping, not an origin-level session split.
- The three `s5_laptop_wireguard_port4443_*` sessions are excluded from every train/validation assignment and appear only in test assignments.

| Scenario | Split | Rows | VPN | No-VPN |
| --- | --- | --- | --- | --- |
| own_only | train | 3475 | 461 | 3014 |
| own_only | val | 1387 | 325 | 1062 |
| own_only | test | 1998 | 299 | 1699 |
| iscx_only | train | 11427 | 5898 | 5529 |
| iscx_only | val | 3440 | 1740 | 1700 |
| iscx_only | test | 3205 | 1740 | 1465 |
| combined | train | 14902 | 6359 | 8543 |
| combined | val | 4827 | 2065 | 2762 |
| combined | test | 5203 | 2039 | 3164 |
| cross_iscx_to_own | train | 18072 | 9378 | 8694 |
| cross_iscx_to_own | val | 0 | 0 | 0 |
| cross_iscx_to_own | test | 6860 | 1085 | 5775 |
| cross_own_to_iscx | train | 4862 | 786 | 4076 |
| cross_own_to_iscx | val | 0 | 0 | 0 |
| cross_own_to_iscx | test | 18072 | 9378 | 8694 |
| changed_port_test | train | 6532 | 757 | 5775 |
| changed_port_test | val | 165 | 165 | 0 |
| changed_port_test | test | 163 | 163 | 0 |
| own_full | train | 3499 | 461 | 3038 |
| own_full | val | 1394 | 325 | 1069 |
| own_full | test | 2009 | 299 | 1710 |

### Own full-feature split counts

| Scenario | Split | Rows | VPN | No-VPN |
| --- | --- | --- | --- | --- |
| own_full | train | 3499 | 461 | 3038 |
| own_full | val | 1394 | 325 | 1069 |
| own_full | test | 2009 | 299 | 1710 |

The own validation assignment adds standard-port VPN sessions `s2_laptop_openvpn_02` through `_05` and `s4_mobile_openvpn_02`, plus `s1_laptop_novpn_02` and `s3_mobile_novpn_02`, giving at least approximately 150 VPN validation flows while keeping all changed-port sessions test-only.

`own_full/` contains all numeric CICFlowMeter columns except identifiers (`src_ip`, `dst_ip`, `src_port`, `dst_port`, `timestamp`, flow-id variants) and the label. Its feature columns are:

`protocol`, `flow_duration`, `flow_byts_s`, `flow_pkts_s`, `fwd_pkts_s`, `bwd_pkts_s`, `tot_fwd_pkts`, `tot_bwd_pkts`, `totlen_fwd_pkts`, `totlen_bwd_pkts`, `fwd_pkt_len_max`, `fwd_pkt_len_min`, `fwd_pkt_len_mean`, `fwd_pkt_len_std`, `bwd_pkt_len_max`, `bwd_pkt_len_min`, `bwd_pkt_len_mean`, `bwd_pkt_len_std`, `pkt_len_max`, `pkt_len_min`, `pkt_len_mean`, `pkt_len_std`, `pkt_len_var`, `fwd_header_len`, `bwd_header_len`, `fwd_seg_size_min`, `fwd_act_data_pkts`, `flow_iat_mean`, `flow_iat_max`, `flow_iat_min`, `flow_iat_std`, `fwd_iat_tot`, `fwd_iat_max`, `fwd_iat_min`, `fwd_iat_mean`, `fwd_iat_std`, `bwd_iat_tot`, `bwd_iat_max`, `bwd_iat_min`, `bwd_iat_mean`, `bwd_iat_std`, `fwd_psh_flags`, `bwd_psh_flags`, `fwd_urg_flags`, `bwd_urg_flags`, `fin_flag_cnt`, `syn_flag_cnt`, `rst_flag_cnt`, `psh_flag_cnt`, `ack_flag_cnt`, `urg_flag_cnt`, `ece_flag_cnt`, `down_up_ratio`, `pkt_size_avg`, `init_fwd_win_byts`, `init_bwd_win_byts`, `active_max`, `active_min`, `active_mean`, `active_std`, `idle_max`, `idle_min`, `idle_mean`, `idle_std`, `fwd_byts_b_avg`, `fwd_pkts_b_avg`, `bwd_byts_b_avg`, `bwd_pkts_b_avg`, `fwd_blk_rate_avg`, `bwd_blk_rate_avg`, `fwd_seg_size_avg`, `bwd_seg_size_avg`, `cwr_flag_count`, `subflow_fwd_pkts`, `subflow_bwd_pkts`, `subflow_fwd_byts`, `subflow_bwd_byts`

`ports_lookup.csv` contains `row_id`, `src_port`, `dst_port`, and `protocol` for own rows only; these columns are intentionally excluded from the merged modeling features.

### Port audit

| Scenario | Split | changed_4443 rows |
| --- | --- | --- |
| own_only | train | 0 |
| own_only | val | 0 |
| own_only | test | 163 |
| iscx_only | train | 0 |
| iscx_only | val | 0 |
| iscx_only | test | 0 |
| combined | train | 0 |
| combined | val | 0 |
| combined | test | 163 |
| cross_iscx_to_own | train | 0 |
| cross_iscx_to_own | val | 0 |
| cross_iscx_to_own | test | 163 |
| cross_own_to_iscx | train | 0 |
| cross_own_to_iscx | val | 0 |
| cross_own_to_iscx | test | 0 |
| changed_port_test | train | 0 |
| changed_port_test | val | 0 |
| changed_port_test | test | 163 |
| own_full | train | 0 |
| own_full | val | 0 |
| own_full | test | 163 |

### Unit summary

`unit_summary.csv` contains median and 90th percentile values for every aligned feature, source, and label. Scale flags (p90 ratio over 100x, excluding zero p90 values): total_fiat (509.0x), total_biat (308.5x), min_biat (51113.4x).

## Source counts

- Own retained rows: 6860; ISCX retained rows: 18072; merged rows: 24932.

## Known limitations

- ISCX VPN subtypes cannot be identified; no explicit VPN/application/capture metadata exists.
- ISCX chunks are not true captures and may contain correlated flows that share an unknown origin; chunks of the same capture can leak across splits because the source has no capture identifier.
- Own and ISCX feature extraction may differ in implementation details despite aligned names and units.
- A zero or negative IAT value can reflect CICFlowMeter precision or missing-active-idle semantics; no source-specific value clipping was applied except ISCX -1 missing sentinels.
- `leave_one_group_out.json` is a helper config, not additional split CSVs.

## Reproduce

```bash
venv/bin/python tools/merge_iscx.py
venv/bin/python tools/check_splits.py
```
