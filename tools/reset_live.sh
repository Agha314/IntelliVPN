#!/bin/bash
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

mkdir -p "$ROOT/live"

if [ -f "$ROOT/live/flows.csv" ]; then
  flow_header="$(head -n 1 "$ROOT/live/flows.csv" | tr -d '\r')"
else
  flow_header=""
fi

if [ -n "$flow_header" ]; then
  printf '%s\n' "$flow_header" > "$ROOT/live/flows.csv"
else
  : > "$ROOT/live/flows.csv"
fi
chmod 0666 "$ROOT/live/flows.csv"

"$ROOT/venv/bin/python" - "$ROOT/live/detections.db" <<'PY'
import sqlite3
import sys

path = sys.argv[1]
with sqlite3.connect(path, timeout=5) as con:
    con.execute(
        """CREATE TABLE IF NOT EXISTS detections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp REAL NOT NULL,
            flow_start REAL,
            src_ip TEXT,
            dst_ip TEXT,
            src_port INTEGER,
            dst_port INTEGER,
            protocol TEXT,
            capture_interface TEXT,
            capture_mode TEXT,
            vpn_probability REAL,
            predicted_label INTEGER
        )"""
    )
    con.execute("DELETE FROM detections")
PY
echo "Reset live flows and detections database."
