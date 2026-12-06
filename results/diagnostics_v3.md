# v3 diagnostic report

Generated: 2026-11-20. Read-only diagnostic; no files under `data/` or `tools/` were modified.

## 1. ISCX row-count reconciliation

- Raw ISCX rows read: **18758**.
- Raw ISCX labels: VPN **9793**, Non-VPN **8965**.
- Exact duplicate rows removed inside label-pure 1000-row-equivalent artificial chunks: **686**.
  - VPN duplicates: **442**.
  - Non-VPN duplicates: **278**.
- Remaining rows after duplicate removal: **18,072**.
- Other rows removed in the current rebuild: **0**. Active/idle `-1` values were converted to 0; no inf values existed and no remaining NaN-based row was dropped.
- Reconciliation: 18,758 raw - 686 duplicate rows = **18,072 merged ISCX rows**.
- Cross-session duplicate feature vectors are retained; they do not explain this row-count change.

- Own: **6931** raw rows - **71** exact duplicate rows using the 23 aligned merge features = **6860** retained. VPN duplicates: 0; Non-VPN duplicates: 71.

## 2. Duration and invariants

All values are in microseconds.

### 2a. Percentiles

| source | label | feature | p50 | p90 | p99 | max |
| --- | --- | --- | --- | --- | --- | --- |
| iscx | novpn | duration | 13295541.000 | 14998628.400 | 108595150.110 | 303618407.000 |
| iscx | novpn | total_fiat | 84.000 | 103385.500 | 8471395.590 | 37680787.000 |
| iscx | novpn | total_biat | 11.000 | 71438.400 | 9615486.240 | 43002377.000 |
| iscx | novpn | min_fiat | 88475.500 | 7878603.000 | 100354093.780 | 303595747.000 |
| iscx | novpn | min_biat | 102546.500 | 7879706.900 | 13989051.770 | 132255240.000 |
| iscx | novpn | max_fiat | 20004.529 | 1323507.678 | 12200000.000 | 152000000.000 |
| iscx | novpn | max_biat | 20004.708 | 1149430.617 | 10707000.000 | 43000000.000 |
| iscx | vpn | duration | 10079067.500 | 14992108.300 | 20284335.390 | 601404954.000 |
| iscx | vpn | total_fiat | 55.000 | 1039757.200 | 10039858.000 | 20840916.000 |
| iscx | vpn | total_biat | 29.000 | 959483.700 | 10040030.230 | 16122675.000 |
| iscx | vpn | min_fiat | 961028.000 | 10038654.900 | 14635182.330 | 191316907.000 |
| iscx | vpn | min_biat | 961153.000 | 10038677.200 | 14498940.580 | 600109667.000 |
| iscx | vpn | max_fiat | 207010.906 | 3973280.500 | 10000000.000 | 27400000.000 |
| iscx | vpn | max_biat | 159520.667 | 3404193.925 | 10000000.000 | 40000000.000 |
| own | novpn | duration | 397363.000 | 53309430.800 | 108285838.760 | 247016056.000 |
| own | novpn | total_fiat | 307884.000 | 52619619.600 | 71916146.340 | 247016056.000 |
| own | novpn | total_biat | 85982.000 | 22041830.200 | 65095371.700 | 241870799.000 |
| own | novpn | min_fiat | 0.000 | 0.000 | 0.000 | 0.000 |
| own | novpn | min_biat | 0.000 | 196.400 | 117979.260 | 5751580.000 |
| own | novpn | max_fiat | 137502.000 | 51376820.400 | 70242197.520 | 239935970.000 |
| own | novpn | max_biat | 39656.000 | 18588991.200 | 60082913.780 | 239999479.000 |
| own | vpn | duration | 10245199.000 | 13329271.200 | 20498169.160 | 28210529.000 |
| own | vpn | total_fiat | 10130703.000 | 12887476.400 | 19713230.920 | 28210529.000 |
| own | vpn | total_biat | 10081387.000 | 12655507.800 | 18652758.480 | 26763529.000 |
| own | vpn | min_fiat | 0.000 | 0.000 | 0.000 | 0.000 |
| own | vpn | min_biat | 43.000 | 435.600 | 24348.520 | 287831.000 |
| own | vpn | max_fiat | 2129943.000 | 5175082.400 | 9958642.360 | 23192650.000 |
| own | vpn | max_biat | 2082016.000 | 5197577.800 | 9713435.760 | 11055954.000 |

### 2b-2d. Invariants

| source | label | rows | total_fiat>duration | total_biat>duration | min_fiat>max_fiat | min_biat>max_biat | duration>15m | duration>16m | duration max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| iscx | novpn | 8694 | 0.0000% | 0.0000% | 83.4023% | 80.9409% | 2.7720% | 2.6455% | 303618407.000 |
| iscx | vpn | 9378 | 0.0000% | 0.0000% | 81.6165% | 79.7078% | 1.3116% | 1.1943% | 601404954.000 |
| own | novpn | 5775 | 1.0909% | 0.0000% | 0.0000% | 0.0000% | 20.7100% | 19.7056% | 247016056.000 |
| own | vpn | 1085 | 0.0000% | 0.0922% | 0.0000% | 0.0000% | 5.6221% | 3.5945% | 28210529.000 |

- Own: **1257** rows exceed 15,000,000 us and **1177** exceed 16,000,000 us.
- Own no-VPN maximum is 247,016,056 us; own VPN maximum is 28,210,529 us.
- ISCX no-VPN maximum is 303,618,407 us; ISCX VPN maximum is 601,404,954 us. The 15-second timeout is not a strict invariant in exported ISCX rows.
- Own no-VPN `total_fiat>duration` is 1.091%; own VPN `total_biat>duration` is 0.092%. ISCX total-IAT greater-than-duration shares are 0.
- Both own min-IAT/max-IAT pairs are consistent. ISCX appears to violate min>max for 80-83% because raw `-1` sentinels remain in FIAT/BIAT minimum columns, not because of unit conversion.
- ISCX has no inf values.

## 3. Unit proof for own data

| raw CICFlowMeter column | median s | p90 s | p99 s | max s | applied factor | aligned feature |
| --- | --- | --- | --- | --- | --- | --- |
| flow_duration | 1.330732000 | 51.144421000 | 74.645444400 | 247.016056000 | ×1000000 | duration |
| fwd_iat_tot | 0.839489000 | 36.023799000 | 66.835014000 | 247.016056000 | ×1000000 | total_fiat |
| bwd_iat_tot | 0.342318000 | 16.380598000 | 62.246795000 | 241.870799000 | ×1000000 | total_biat |
| fwd_iat_min | 0.000000000 | 0.000000000 | 0.000000000 | 0.000000000 | ×1000000 | min_fiat |
| bwd_iat_min | 0.000000000 | 0.000279000 | 0.091470400 | 5.751580000 | ×1000000 | min_biat |

The raw own values are seconds. CICFlowMeter uses Scapy packet timestamps: `flow_duration = latest_packet_time - first_packet_time`, and IAT fields are differences between successive packet times.
The timestamp column is start-time wall-clock data at second resolution and cannot independently prove end timestamps for every flow. Every listed duration/IAT column is converted once to microseconds. Packet/byte rates are not converted.

## 4. Definition check

| ISCX feature | own mapped column | definition match |
| --- | --- | --- |
| total_fiat | fwd_iat_tot | Match: sum of forward-packet IATs for one flow. |
| total_biat | bwd_iat_tot | Match: sum of backward/reverse-packet IATs for one flow. |
| min_biat | bwd_iat_min | Match: minimum backward/reverse IAT for one flow, not mean or per-packet count. |

### 5 sample own rows


### OWN
| row_id | duration | total_fiat | total_biat | min_biat | label |
| --- | --- | --- | --- | --- | --- |
| own:s1_laptop_novpn_01:0 | 10392762.0 | 10280560.0 | 10338224.0 | 0.0 | 0 |
| own:s1_laptop_novpn_01:1 | 12839078.0 | 12839078.0 | 12692622.0 | 0.0 | 0 |
| own:s1_laptop_novpn_01:2 | 15140941.0 | 15140941.0 | 15116950.0 | 0.0 | 0 |
| own:s1_laptop_novpn_01:3 | 15045908.0 | 15045908.0 | 14090439.0 | 0.0 | 0 |
| own:s1_laptop_novpn_01:4 | 21147616.0 | 21147616.0 | 32411.000000000004 | 0.0 | 0 |

### ISCX
| row_id | duration | total_fiat | total_biat | min_biat | label |
| --- | --- | --- | --- | --- | --- |
| iscx:iscx_nonvpn_chunk_0000:0 | 9368711.0 | 16.0 | 4.0 | 1549373.0 | 0 |
| iscx:iscx_nonvpn_chunk_0000:1 | 7340238.0 | 18.0 | 4.0 | 1527893.0 | 0 |
| iscx:iscx_nonvpn_chunk_0000:2 | 4644225.0 | 29.0 | 15.0 | 1079974.0 | 0 |
| iscx:iscx_nonvpn_chunk_0000:3 | 4978735.0 | 19.0 | 8.0 | 2457286.0 | 0 |
| iscx:iscx_nonvpn_chunk_0000:4 | 11838189.0 | 19.0 | 10.0 | 3093543.0 | 0 |

## 5. Own flow cutoff

- The patched CICFlowMeter config uses `CLUMP_TIMEOUT=1`, `ACTIVE_TIMEOUT=5`, `PACKETS_PER_GC=10`, and `EXPIRED_UPDATE=240` seconds.
- This is not a strict 15-second timeout. 20.71% of own no-VPN and 5.62% of own VPN rows exceed 15 seconds.
- Own VPN median duration is 10.245 seconds, close to ISCX VPN 10.079 seconds. Own no-VPN has a much larger duration tail.

## 6. Split composition


### own_only

| split | session_id | device | vpn_protocol | port_tag | VPN/no-VPN |
| --- | --- | --- | --- | --- | --- |
| train | s1_laptop_novpn_03 | laptop | none | standard | 0/2443 |
| train | s2_laptop_wireguard_01 | laptop | wireguard | standard | 63/0 |
| train | s2_laptop_wireguard_02 | laptop | wireguard | standard | 53/0 |
| train | s3_mobile_novpn_03 | mobile | none | standard | 0/571 |
| train | s4_mobile_openvpn_01 | mobile | openvpn | standard | 70/0 |
| train | s4_mobile_openvpn_03 | mobile | openvpn | standard | 56/0 |
| train | s4_mobile_openvpn_04 | mobile | openvpn | standard | 54/0 |
| train | s4_mobile_wireguard_02 | mobile | wireguard | standard | 57/0 |
| train | s4_mobile_wireguard_03 | mobile | wireguard | standard | 54/0 |
| train | s4_mobile_wireguard_04 | mobile | wireguard | standard | 54/0 |
| val | s1_laptop_novpn_02 | laptop | none | standard | 0/738 |
| val | s2_laptop_openvpn_02 | laptop | openvpn | standard | 56/0 |
| val | s2_laptop_openvpn_03 | laptop | openvpn | standard | 57/0 |
| val | s2_laptop_openvpn_04 | laptop | openvpn | standard | 84/0 |
| val | s2_laptop_openvpn_05 | laptop | openvpn | standard | 78/0 |
| val | s3_mobile_novpn_02 | mobile | none | standard | 0/324 |
| val | s4_mobile_openvpn_02 | mobile | openvpn | standard | 50/0 |
| test | s1_laptop_novpn_01 | laptop | none | standard | 0/991 |
| test | s2_laptop_openvpn_01 | laptop | openvpn | standard | 55/0 |
| test | s3_mobile_novpn_01 | mobile | none | standard | 0/708 |
| test | s4_mobile_wireguard_01 | mobile | wireguard | standard | 81/0 |
| test | s5_laptop_wireguard_port4443_01 | laptop | wireguard | changed_4443 | 54/0 |
| test | s5_laptop_wireguard_port4443_02 | laptop | wireguard | changed_4443 | 53/0 |
| test | s5_laptop_wireguard_port4443_03 | laptop | wireguard | changed_4443 | 56/0 |
- Test coverage: laptop=True, mobile=True, OpenVPN=True, WireGuard=True.

### own_full

| split | session_id | device | vpn_protocol | port_tag | VPN/no-VPN |
| --- | --- | --- | --- | --- | --- |
| train | s1_laptop_novpn_03 | laptop | none | standard | 0/2463 |
| train | s2_laptop_wireguard_01 | laptop | wireguard | standard | 63/0 |
| train | s2_laptop_wireguard_02 | laptop | wireguard | standard | 53/0 |
| train | s3_mobile_novpn_03 | mobile | none | standard | 0/575 |
| train | s4_mobile_openvpn_01 | mobile | openvpn | standard | 70/0 |
| train | s4_mobile_openvpn_03 | mobile | openvpn | standard | 56/0 |
| train | s4_mobile_openvpn_04 | mobile | openvpn | standard | 54/0 |
| train | s4_mobile_wireguard_02 | mobile | wireguard | standard | 57/0 |
| train | s4_mobile_wireguard_03 | mobile | wireguard | standard | 54/0 |
| train | s4_mobile_wireguard_04 | mobile | wireguard | standard | 54/0 |
| val | s1_laptop_novpn_02 | laptop | none | standard | 0/745 |
| val | s2_laptop_openvpn_02 | laptop | openvpn | standard | 56/0 |
| val | s2_laptop_openvpn_03 | laptop | openvpn | standard | 57/0 |
| val | s2_laptop_openvpn_04 | laptop | openvpn | standard | 84/0 |
| val | s2_laptop_openvpn_05 | laptop | openvpn | standard | 78/0 |
| val | s3_mobile_novpn_02 | mobile | none | standard | 0/324 |
| val | s4_mobile_openvpn_02 | mobile | openvpn | standard | 50/0 |
| test | s1_laptop_novpn_01 | laptop | none | standard | 0/994 |
| test | s2_laptop_openvpn_01 | laptop | openvpn | standard | 55/0 |
| test | s3_mobile_novpn_01 | mobile | none | standard | 0/716 |
| test | s4_mobile_wireguard_01 | mobile | wireguard | standard | 81/0 |
| test | s5_laptop_wireguard_port4443_01 | laptop | wireguard | changed_4443 | 54/0 |
| test | s5_laptop_wireguard_port4443_02 | laptop | wireguard | changed_4443 | 53/0 |
| test | s5_laptop_wireguard_port4443_03 | laptop | wireguard | changed_4443 | 56/0 |
- Test coverage: laptop=True, mobile=True, OpenVPN=True, WireGuard=True.

### changed_port_test

| split | session_id | device | vpn_protocol | port_tag | VPN/no-VPN |
| --- | --- | --- | --- | --- | --- |
| train | s1_laptop_novpn_01 | laptop | none | standard | 0/991 |
| train | s1_laptop_novpn_02 | laptop | none | standard | 0/738 |
| train | s1_laptop_novpn_03 | laptop | none | standard | 0/2443 |
| train | s2_laptop_openvpn_01 | laptop | openvpn | standard | 55/0 |
| train | s2_laptop_openvpn_02 | laptop | openvpn | standard | 56/0 |
| train | s2_laptop_openvpn_03 | laptop | openvpn | standard | 57/0 |
| train | s2_laptop_openvpn_04 | laptop | openvpn | standard | 84/0 |
| train | s2_laptop_openvpn_05 | laptop | openvpn | standard | 78/0 |
| train | s2_laptop_wireguard_01 | laptop | wireguard | standard | 63/0 |
| train | s2_laptop_wireguard_02 | laptop | wireguard | standard | 53/0 |
| train | s3_mobile_novpn_01 | mobile | none | standard | 0/708 |
| train | s3_mobile_novpn_02 | mobile | none | standard | 0/324 |
| train | s3_mobile_novpn_03 | mobile | none | standard | 0/571 |
| train | s4_mobile_openvpn_01 | mobile | openvpn | standard | 70/0 |
| train | s4_mobile_openvpn_02 | mobile | openvpn | standard | 50/0 |
| train | s4_mobile_openvpn_03 | mobile | openvpn | standard | 56/0 |
| train | s4_mobile_openvpn_04 | mobile | openvpn | standard | 54/0 |
| train | s4_mobile_wireguard_01 | mobile | wireguard | standard | 81/0 |
| val | s4_mobile_wireguard_02 | mobile | wireguard | standard | 57/0 |
| val | s4_mobile_wireguard_03 | mobile | wireguard | standard | 54/0 |
| val | s4_mobile_wireguard_04 | mobile | wireguard | standard | 54/0 |
| test | s5_laptop_wireguard_port4443_01 | laptop | wireguard | changed_4443 | 54/0 |
| test | s5_laptop_wireguard_port4443_02 | laptop | wireguard | changed_4443 | 53/0 |
| test | s5_laptop_wireguard_port4443_03 | laptop | wireguard | changed_4443 | 56/0 |
- Test coverage: laptop=True, mobile=False, OpenVPN=False, WireGuard=True.

### Changed-port validation/test composition

- `changed_port_test/val`: 165 VPN, 0 no-VPN: `s4_mobile_wireguard_02`, `s4_mobile_wireguard_03`, `s4_mobile_wireguard_04`.
- `changed_port_test/test`: 163 VPN, 0 no-VPN: `s5_laptop_wireguard_port4443_01`, `s5_laptop_wireguard_port4443_02`, `s5_laptop_wireguard_port4443_03`.
- Both splits are VPN-only.

## 7. Conclusions

- `total_fiat`: **genuine difference (keep, use ablation)**. Unit and forward-IAT sum definitions match; gap is source/capture distribution.
- `total_biat`: **genuine difference (keep, use ablation)**. Unit and backward-IAT sum definitions match; gap is source/capture distribution.
- `min_biat`: **genuine difference (keep, use ablation)**. Semantically mapped to `bwd_iat_min`; retain and test ablation. ISCX `-1` cleaning may affect it.

## Proposed exact fixes

1. Keep the existing ×1,000,000 conversion for own duration/IAT/active/idle columns.
2. Do not convert packet/byte-rate columns.
3. Apply one consistent missing-value rule to ISCX `-1`: drop/impute, or convert active/idle only to 0 as an established convention.
4. Do not remove these three features solely from this unit audit.
5. Run source-stratified ablations.

## Decisions needed

1. Should ISCX `-1` be dropped, set to 0 only for active/idle, or set to NaN and consistently dropped/imputed?
2. Should own flows and ISCX rows over 15 seconds remain as genuine source differences or be filtered?
3. Should the three features remain in the default dataset and be tested by ablation?

