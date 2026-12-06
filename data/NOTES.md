
## Mobile sessions (phone via Windows 10 hotspot, capture: Wireshark on laptop, interface "Local Area Connection* 2")

### s3_mobile_novpn_01 (VPN OFF)
- Captured 2026-11-06, ~893 s. Phone IP 192.168.137.31. Capture filter: host <phone_ip>.
- First attempt failed (internet drop at ~447 s), kept as s3_mobile_novpn_01_FAILED_447s.pcap on the laptop only. Not used.
- Converted to microsecond pcap with tshark -F pcap (to match s4). Then 71 non-flow packets removed (all from the phone, no ports: IGMP 224.0.0.22 + others) with tcpdump 'host 192.168.137.31'. Original kept in data/raw/original/.
- Flows: 725 (UDP 529, TCP 196), median duration 10.1 s, 17.8% longer than 30 s.
- Apps/activity: TODO

### s4_mobile_openvpn_01 (OpenVPN ON)
- Captured 2026-11-07, ~863.7 s. Phone IP 192.168.137.31, phone VPN IP 10.8.0.4. Capture started before VPN connect (handshake included).
- Capture filter was NOT applied (196 non-udp-1194 packets in the file: all server->phone, no ports, probably IP fragments, not confirmed). Removed with tshark -Y "udp.port==1194" -F pcap. Clean file sha256 f789cb10e2f5aece6790b2195ff3efd3a8a0d92c00715af58d6edd753011ec42.
- Flows: 70, all UDP, port 1194 ratio 1.0, median 10.6 s, max 28.2 s.
- Phone Private DNS (DoT 1.1.1.1:853) was on during this session (seen in tun0). Same in s3: TODO.
- Apps/activity: TODO. OpenVPN Connect version: TODO. Phone model: TODO.

### Setup notes
- Server: OpenVPN UDP 1194, tls-crypt-v2, AES-128-GCM, SHA256; phone profile (phone.ovpn) made with openvpn-install.sh, remote 192.168.137.1 1194. phone.ovpn holds a private key: never commit.
- Path: phone -> hotspot 192.168.137.1:1194 -> VirtualBox NAT forward -> server VM.
- Windows firewall rule IntelliVPN-1194 (inbound UDP 1194) needed.

## WireGuard sessions (laptop, VPN ON, captured by teammate on client VM enp0s3)

### s2_laptop_wireguard_01 (WireGuard ON)
- Source: teammate's file laptop_wg_vpn_51820_browse_01.pcap. Captured 2026-11-03 13:43:29 to 13:55:30, 720.56 s, pcap format.
- Single UDP conversation 10.10.10.5:50439 <-> 10.10.10.4:51820. 39,923 packets, all UDP 51820, 0 packets outside it (checked with tools/check_pcap.sh).
- Converted with tshark -F pcap (packet count 39,923 before and after). Sent by scp (2223), sha256 matched on Windows and VM.
- Flows: 63, all UDP, port 51820 ratio 1.0, median 10.42 s, max 23.53 s, none longer than 30 s (tools/sanity_flows.py).
- Apps/activity: browsing, YouTube, idle (same as our OpenVPN/novpn sessions).
- Only 1 session so far. Teammate needs ~24 h for _02, _03, so we plan to capture our own WireGuard sessions.
- Teammate's novpn files (laptop_nonvpn_https_browse_01/02, TCP+QUIC port 443) NOT used yet. Merge decision pending.
###s4_mobile_wireguard_01 (WireGuard ON)
- Captured 11-11-2026, 900 s, 149k packets, pcap. Capture: <Wireshark on Local Area Connection* 2 / tcpdump on intellivpn VM enp0s8>, filter udp port 51820.
- Handshake file is included: yes. Tunnel capture ke end tak ON tha: yes.
- Flows: 81, all UDP, port 51820 ratio 1.0, median 10 s, max 18 s, 0 flows over 30 s.
- Apps/activity: whatsapp, youtube,facebook,insta,browsing. Phone Private DNS: Automatic, tunnel DNS 1.1.1.1 (mobile).
- sha256 753d8d5a0267681061a7ab123930a99b3ac8b4decf3606e256ca2bd81ac7b687
### s5_laptop_wireguard_port4443_01.pcap,s5_laptop_wireguard_port4443_02.pcap,s5_laptop_wireguard_port4443_03.pcap (WireGuard ON, laptop)
- Captured with tcpdump on intellivpn VM enp0s8, filter udp port 4443, 600s, pcap.
- Server port: 4443(changed). <Changed-port: TEST ONLY, not for training.>
- Flows: ~50, all UDP, port ratio 1.0, none over 30 s.
- Activity: browsing, YouTube, idle.
### s2_laptop_wireguard_01.pcap, s2_laptop_wireguard_02.pcap (WireGuard ON, laptop)
- Captured with tcpdump on intellivpn VM enp0s8, filter udp port 51820, 600s, pcap.
- Server port: 51829
- Flows: ~50, all UDP, port ratio 1.0, none over 30 s.
- Activity: browsing, YouTube, idle.
