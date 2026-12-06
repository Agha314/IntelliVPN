conv() {
  local pcap="$1"
  local name; name=$(basename "$pcap" .pcap)
  local out="data/v2/${name}.csv"
  mkdir -p data/v2
  rm -f "$out"
  cicflowmeter -f "$pcap" -c "$out" &
  local pid=$! last=-1 stable=0 n
  while kill -0 "$pid" 2>/dev/null; do
    sleep 5
    n=$(wc -l < "$out" 2>/dev/null || echo 0)
    if [ "$n" -gt 0 ] && [ "$n" -eq "$last" ]; then stable=$((stable+5)); else stable=0; fi
    last=$n
    if [ "$stable" -ge 30 ]; then kill -INT "$pid"; break; fi
  done
  wait "$pid" 2>/dev/null
  echo "$name: $(( $(wc -l < "$out") - 1 )) flows -> $out"
}
