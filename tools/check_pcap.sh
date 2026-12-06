#!/bin/bash
f="$1"
port="$2"
command -v tshark >/dev/null || { echo "tshark install nahi hai"; exit 1; }
capinfos -t -c -u -a -e "$f"
echo "--- udp port $port ke ilawa packets:"
tshark -r "$f" -Y "not udp.port == $port" | wc -l
echo "--- udp port $port wale packets:"
tshark -r "$f" -Y "udp.port == $port" | wc -l
echo "--- UDP conversations:"
tshark -r "$f" -q -z conv,udp | head -20
