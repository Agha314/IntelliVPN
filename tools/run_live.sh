#!/bin/bash
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

case "${1:-}" in
  capture)
    shift
    sudo "$ROOT/venv/bin/python" "$ROOT/tools/live_capture.py" "$@"
    ;;
  pcap)
    shift
    "$ROOT/venv/bin/python" "$ROOT/tools/live_capture.py" --pcap "$@"
    ;;
  dashboard)
    "$ROOT/venv/bin/python" "$ROOT/tools/dashboard.py"
    ;;
  *)
    echo "Usage: $0 capture [--iface NAME | --list-ifaces]"
    echo "       $0 pcap FILE"
    echo "       $0 dashboard"
    exit 2
    ;;
esac
