#!/usr/bin/env python3
import csv
import ipaddress
import json
import os
import re
import sqlite3
import stat
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV_SITE = ROOT / "venv" / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
if VENV_SITE.exists():
    sys.path.insert(0, str(VENV_SITE))

import pandas as pd
from flask import Flask, jsonify, render_template, request

sys.path.insert(0, str(ROOT / "tools"))
from predict_flows import predict_dataframe


def load_config():
    values = {}
    path = ROOT / "config.yaml"
    if path.exists():
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or ":" not in line:
                continue
            key, value = line.split(":", 1)
            value = value.strip()
            if value.lower() in ("true", "false"):
                parsed = value.lower() == "true"
            else:
                try:
                    parsed = float(value) if "." in value else int(value)
                except ValueError:
                    parsed = value
            values[key.strip()] = parsed
    return values


CONFIG = load_config()
MODEL_DIR = (ROOT / str(CONFIG.get("model_dir", "models"))).resolve()
FLOWS_CSV = ROOT / str(CONFIG.get("flows_csv", "live/flows.csv"))
DB_PATH = ROOT / str(CONFIG.get("db_path", "live/detections.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
THRESHOLD = float(CONFIG.get("threshold", 0.5))
BANNER_COUNT = int(CONFIG.get("banner_count", 3))
BANNER_WINDOW = int(CONFIG.get("banner_window", 60))
REFRESH_SECONDS = float(CONFIG.get("refresh_seconds", 2))
INTERFACE = str(CONFIG.get("interface", ""))
CONTROL_HELPER = "/usr/local/sbin/intellivpn-ctl"
CAPTURE_PID = Path("/run/intellivpn/capture.pid")
INJECTOR_PID = Path("/run/intellivpn/injector.pid")
MOBILE_FIFO = Path("/tmp/mobile_pipe.pcap")
UI_STATE = ROOT / "live" / "ui_state.json"
CAPTURE_ACTION_LOCK = threading.Lock()
DEFAULT_FLOW_HEADER = (
    "src_ip,dst_ip,src_port,dst_port,protocol,timestamp,flow_duration,flow_byts_s,"
    "flow_pkts_s,fwd_pkts_s,bwd_pkts_s,tot_fwd_pkts,tot_bwd_pkts,totlen_fwd_pkts,"
    "totlen_bwd_pkts,fwd_pkt_len_max,fwd_pkt_len_min,fwd_pkt_len_mean,fwd_pkt_len_std,"
    "bwd_pkt_len_max,bwd_pkt_len_min,bwd_pkt_len_mean,bwd_pkt_len_std,pkt_len_max,"
    "pkt_len_min,pkt_len_mean,pkt_len_std,pkt_len_var,fwd_header_len,bwd_header_len,"
    "fwd_seg_size_min,fwd_act_data_pkts,flow_iat_mean,flow_iat_max,flow_iat_min,"
    "flow_iat_std,fwd_iat_tot,fwd_iat_max,fwd_iat_min,fwd_iat_mean,fwd_iat_std,"
    "bwd_iat_tot,bwd_iat_max,bwd_iat_min,bwd_iat_mean,bwd_iat_std,fwd_psh_flags,"
    "bwd_psh_flags,fwd_urg_flags,bwd_urg_flags,fin_flag_cnt,syn_flag_cnt,rst_flag_cnt,"
    "psh_flag_cnt,ack_flag_cnt,urg_flag_cnt,ece_flag_cnt,down_up_ratio,pkt_size_avg,"
    "init_fwd_win_byts,init_bwd_win_byts,active_max,active_min,active_mean,active_std,"
    "idle_max,idle_min,idle_mean,idle_std,fwd_byts_b_avg,fwd_pkts_b_avg,bwd_byts_b_avg,"
    "bwd_pkts_b_avg,fwd_blk_rate_avg,bwd_blk_rate_avg,fwd_seg_size_avg,bwd_seg_size_avg,"
    "cwr_flag_count,subflow_fwd_pkts,subflow_bwd_pkts,subflow_fwd_byts,"
    "subflow_bwd_byts,capture_interface"
)

app = Flask(__name__, template_folder=str(ROOT / "tools" / "templates"),
            static_folder=str(ROOT / "tools" / "static"))
UI_STATE_LOCK = threading.Lock()


def db_connect():
    try:
        con = sqlite3.connect(DB_PATH, timeout=5)
    except sqlite3.Error:
        con = sqlite3.connect(":memory:", timeout=5)
    con.row_factory = sqlite3.Row
    try:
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
        columns = {row[1] for row in con.execute("PRAGMA table_info(detections)").fetchall()}
        if "capture_interface" not in columns:
            con.execute("ALTER TABLE detections ADD COLUMN capture_interface TEXT")
        if "capture_mode" not in columns:
            con.execute("ALTER TABLE detections ADD COLUMN capture_mode TEXT")
        con.execute("CREATE INDEX IF NOT EXISTS idx_detection_time ON detections(timestamp)")
    except sqlite3.Error:
        pass
    return con


def init_db():
    with db_connect() as con:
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
        columns = {row[1] for row in con.execute("PRAGMA table_info(detections)").fetchall()}
        if "capture_interface" not in columns:
            con.execute("ALTER TABLE detections ADD COLUMN capture_interface TEXT")
        if "capture_mode" not in columns:
            con.execute("ALTER TABLE detections ADD COLUMN capture_mode TEXT")
        con.execute("CREATE INDEX IF NOT EXISTS idx_detection_time ON detections(timestamp)")


# Consume new flow rows and store predictions for the dashboard.
def predictor_loop():
    offset = 0
    header = None
    while True:
        try:
            FLOWS_CSV.parent.mkdir(parents=True, exist_ok=True)
            if not FLOWS_CSV.exists():
                FLOWS_CSV.touch()
                os.chmod(FLOWS_CSV, 0o666)
            size = FLOWS_CSV.stat().st_size
            if size < offset:
                offset = 0
                header = None
            with FLOWS_CSV.open("r", encoding="utf-8", newline="") as handle:
                handle.seek(offset)
                if offset == 0:
                    header = handle.readline().strip().split(",")
                    if not header or not header[0]:
                        offset = handle.tell()
                        time.sleep(REFRESH_SECONDS)
                        continue
                reader = csv.DictReader(handle, fieldnames=header)
                rows = list(reader)
                offset = handle.tell()
            if rows:
                frame = pd.DataFrame(rows)
                try:
                    output = predict_dataframe(frame, MODEL_DIR, THRESHOLD)
                except Exception as exc:
                    print(f"Prediction batch skipped: {exc}", file=sys.stderr)
                else:
                    wall_time = time.time()
                    with db_connect() as con:
                        for _, row in output.iterrows():
                            try:
                                raw_flow_start = str(row.get("timestamp", "")).strip()
                                try:
                                    flow_start = float(raw_flow_start)
                                except (TypeError, ValueError):
                                    flow_start = datetime.strptime(
                                        raw_flow_start, "%Y-%m-%d %H:%M:%S"
                                    ).timestamp()
                                src_port = int(float(row["src_port"])) if str(row.get("src_port", "")).strip() else None
                                dst_port = int(float(row["dst_port"])) if str(row.get("dst_port", "")).strip() else None
                                probability = float(row["vpn_probability"])
                                label = int(row["predicted_label"])
                                capture_interface = str(row.get("capture_interface", "")).strip()
                                mode_file = ROOT / "live" / "mode"
                                capture_mode = "REPLAY (demo)" if mode_file.exists() and mode_file.read_text(
                                    encoding="utf-8"
                                ).strip().startswith("REPLAY") else "LIVE"
                                con.execute(
                                    """INSERT INTO detections
                                    (timestamp, flow_start, src_ip, dst_ip, src_port, dst_port,
                                     protocol, capture_interface, capture_mode,
                                     vpn_probability, predicted_label)
                                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                                    (
                                        wall_time,
                                        flow_start,
                                        str(row.get("src_ip", "")),
                                        str(row.get("dst_ip", row.get("dest_ip", ""))),
                                        src_port,
                                        dst_port,
                                        str(row.get("protocol", "")),
                                        capture_interface,
                                        capture_mode,
                                        probability,
                                        label,
                                    ),
                                )
                            except Exception as exc:
                                print(f"Bad flow row skipped: {exc}", file=sys.stderr)
        except Exception as exc:
            print(f"Live predictor error: {exc}", file=sys.stderr)
        time.sleep(REFRESH_SECONDS)


@app.route("/")
def index():
    return render_template(
        "dashboard.html",
        refresh=int(REFRESH_SECONDS * 1000),
    )


def available_interfaces():
    try:
        return sorted(name for name in os.listdir("/sys/class/net") if name != "lo")
    except OSError:
        return []


def read_pidfile(path):
    try:
        pid = int(path.read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return None
    return pid if pid > 0 else None


def pidfile_running(path):
    pid = read_pidfile(path)
    if not pid:
        return False
    try:
        process_stat = Path("/proc", str(pid), "stat").read_text(encoding="ascii")
    except OSError:
        return False
    state = process_stat.rpartition(")")[2].strip().split(maxsplit=1)
    return bool(state and state[0] not in ("Z", "X"))


def saved_interface():
    try:
        state = json.loads(UI_STATE.read_text(encoding="utf-8"))
        iface = state.get("interface")
        if isinstance(iface, str) and iface in available_interfaces():
            return iface
    except (OSError, UnicodeError, ValueError, AttributeError):
        pass
    if INTERFACE in available_interfaces():
        return INTERFACE
    choices = available_interfaces()
    return choices[0] if choices else ""


def save_interface(iface):
    with UI_STATE_LOCK:
        UI_STATE.parent.mkdir(parents=True, exist_ok=True)
        temporary = UI_STATE.with_name(UI_STATE.name + ".tmp")
        temporary.write_text(json.dumps({"interface": iface}) + "\n", encoding="utf-8")
        os.chmod(temporary, 0o644)
        temporary.replace(UI_STATE)


def mobile_fifo_exists():
    try:
        return stat.S_ISFIFO(MOBILE_FIFO.lstat().st_mode)
    except OSError:
        return False


def ensure_mobile_fifo():
    try:
        os.mkfifo(MOBILE_FIFO, 0o666)
    except FileExistsError:
        if not mobile_fifo_exists():
            raise OSError(f"{MOBILE_FIFO} exists but is not a FIFO")
    os.chmod(MOBILE_FIFO, 0o666)


def ensure_live_files():
    FLOWS_CSV.parent.mkdir(parents=True, exist_ok=True)
    if not FLOWS_CSV.exists() or FLOWS_CSV.stat().st_size == 0:
        FLOWS_CSV.write_text(DEFAULT_FLOW_HEADER + "\n", encoding="utf-8")
    os.chmod(FLOWS_CSV, 0o666)
    init_db()
    mode_path = ROOT / "live" / "mode"
    mode_path.parent.mkdir(parents=True, exist_ok=True)
    mode_path.touch(exist_ok=True)
    os.chmod(mode_path, 0o666)


def call_helper(*args, timeout=12):
    try:
        result = subprocess.run(
            ["sudo", "-n", CONTROL_HELPER, *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        return False, "Run once: sudo bash tools/setup_sudo.sh"
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    output = (result.stdout or result.stderr).strip()
    if result.returncode == 0:
        return True, output or "Done."
    if "sudo:" in (result.stderr or "") or "a password is required" in (result.stderr or ""):
        return False, "Run once: sudo bash tools/setup_sudo.sh"
    return False, output or "The control helper failed."


@app.route("/api/status")
def api_status():
    interfaces = available_interfaces()
    return jsonify({
        "capture": {
            "running": pidfile_running(CAPTURE_PID),
            "iface": saved_interface(),
        },
        "mobile": {
            "iface_exists": Path("/sys/class/net/mobile0").exists(),
            "fifo_exists": mobile_fifo_exists(),
            "injector_running": pidfile_running(INJECTOR_PID),
        },
        "interfaces": interfaces,
    })


def action_result(ok, message, status=200):
    return jsonify({"ok": ok, "message": message}), status


@app.route("/api/interface", methods=["POST"])
def api_save_interface():
    payload = request.get_json(silent=True)
    iface = payload.get("iface", "") if isinstance(payload, dict) else ""
    if not isinstance(iface, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,15}", iface):
        return action_result(False, "Invalid interface.", 400)
    if iface not in available_interfaces():
        return action_result(False, "Interface is not available.", 400)
    try:
        save_interface(iface)
    except OSError as exc:
        return action_result(False, f"Could not save interface: {exc}", 500)
    return action_result(True, f"Selected interface {iface}.")


@app.route("/api/capture/start", methods=["POST"])
def api_capture_start():
    with CAPTURE_ACTION_LOCK:
        if pidfile_running(CAPTURE_PID):
            return action_result(False, "Capture is already running.", 409)
        payload = request.get_json(silent=True)
        iface = payload.get("iface", "") if isinstance(payload, dict) else ""
        if not isinstance(iface, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,15}", iface):
            return action_result(False, "Invalid interface.", 400)
        if iface not in available_interfaces():
            return action_result(False, "Interface is not available.", 400)
        try:
            ensure_live_files()
            save_interface(iface)
        except (OSError, sqlite3.Error) as exc:
            return action_result(False, f"Could not prepare live files: {exc}", 500)
        ok, message = call_helper("capture-start", iface)
        return action_result(ok, message, 200 if ok else 500)


@app.route("/api/capture/stop", methods=["POST"])
def api_capture_stop():
    ok, message = call_helper("capture-stop")
    return action_result(ok, message, 200 if ok else 500)


@app.route("/api/reset", methods=["POST"])
def api_reset():
    try:
        FLOWS_CSV.parent.mkdir(parents=True, exist_ok=True)
        header = ""
        if FLOWS_CSV.exists():
            with FLOWS_CSV.open("r", encoding="utf-8", newline="") as handle:
                header = handle.readline().strip()
        FLOWS_CSV.write_text((header or DEFAULT_FLOW_HEADER) + "\n", encoding="utf-8")
        os.chmod(FLOWS_CSV, 0o666)
        init_db()
        with db_connect() as con:
            con.execute("DELETE FROM detections")
    except (OSError, sqlite3.Error) as exc:
        return action_result(False, f"Could not reset live data: {exc}", 500)
    return action_result(True, "Live flows and detections reset.")


@app.route("/api/mobile/setup", methods=["POST"])
def api_mobile_setup():
    try:
        ensure_mobile_fifo()
    except OSError as exc:
        return action_result(False, f"Could not prepare mobile pipe: {exc}", 500)
    ok, message = call_helper("mobile-setup")
    return action_result(ok, message, 200 if ok else 500)


@app.route("/api/mobile/inject/start", methods=["POST"])
def api_inject_start():
    try:
        ensure_mobile_fifo()
    except OSError as exc:
        return action_result(False, f"Could not prepare mobile pipe: {exc}", 500)
    ok, message = call_helper("inject-start")
    return action_result(ok, message, 200 if ok else 500)


@app.route("/api/mobile/inject/stop", methods=["POST"])
def api_inject_stop():
    ok, message = call_helper("inject-stop")
    return action_result(ok, message, 200 if ok else 500)


@app.route("/api/mobile/check", methods=["POST"])
def api_mobile_check():
    ok, message = call_helper("mobile-check", timeout=10)
    return action_result(ok, message, 200 if ok else 500)


def remote_ip(row):
    dst = str(row["dst_ip"] or "")
    src = str(row["src_ip"] or "")
    try:
        if dst and not ipaddress.ip_address(dst).is_private:
            return dst
        if src and not ipaddress.ip_address(src).is_private:
            return src
    except ValueError:
        pass
    return dst or src


@app.route("/api/stats")
def api_stats():
    now = time.time()
    minute = now - 60
    five = now - 300
    buckets = []
    try:
        with db_connect() as con:
            total = con.execute("SELECT COUNT(*) FROM detections").fetchone()[0]
            flagged = con.execute("SELECT COUNT(*) FROM detections WHERE predicted_label = 1").fetchone()[0]
            last_60_total = con.execute(
                "SELECT COUNT(*) FROM detections WHERE timestamp >= ?", (minute,)
            ).fetchone()[0]
            last_60_flagged = con.execute(
                "SELECT COUNT(*) FROM detections WHERE timestamp >= ? AND predicted_label = 1",
                (minute,),
            ).fetchone()[0]
            latest_rows = con.execute(
                "SELECT dst_ip, src_ip FROM detections WHERE timestamp >= ? AND predicted_label = 1 LIMIT 1000",
                (minute,),
            ).fetchall()

            for start in range(int(now - 600), int(now) + 1, 10):
                end = start + 10
                counts = con.execute(
                    """SELECT COUNT(*) total,
                       SUM(CASE WHEN predicted_label = 1 THEN 1 ELSE 0 END) flagged
                       FROM detections WHERE timestamp >= ? AND timestamp < ?""",
                    (start, end),
                ).fetchone()
                buckets.append({
                    "time": start,
                    "total": counts["total"] or 0,
                    "flagged": counts["flagged"] or 0,
                })

            top_rows = con.execute(
                "SELECT dst_ip, src_ip, COUNT(*) count FROM detections "
                "WHERE timestamp >= ? AND predicted_label = 1 "
                "GROUP BY dst_ip, src_ip ORDER BY count DESC LIMIT 20",
                (five,),
            ).fetchall()
    except sqlite3.Error:
        total = flagged = last_60_total = last_60_flagged = 0
        latest_rows = top_rows = []
        buckets = [
            {"time": start, "total": 0, "flagged": 0}
            for start in range(int(now - 600), int(now) + 1, 10)
        ]

    top_counts = {}
    for row in top_rows:
        ip = remote_ip(row)
        top_counts[ip] = top_counts.get(ip, 0) + int(row["count"])

    recent_counts = {}
    for row in latest_rows:
        ip = remote_ip(row)
        recent_counts[ip] = recent_counts.get(ip, 0) + 1
    banner = sorted(recent_counts.items(), key=lambda item: item[1], reverse=True)
    banner_ip = banner[0][0] if banner and banner[0][1] >= BANNER_COUNT else None

    top = [{"ip": ip, "count": count} for ip, count in sorted(top_counts.items(), key=lambda x: x[1], reverse=True)[:10]]
    return jsonify({
        "total": total,
        "flagged": flagged,
        "overall_flagged_pct": round(100 * flagged / total, 2) if total else 0,
        "last60_flagged_pct": round(100 * last_60_flagged / last_60_total, 2) if last_60_total else 0,
        "flows_per_minute": last_60_total,
        "timeline": buckets,
        "top_flagged": top,
        "banner": banner_ip,
        "banner_count": BANNER_COUNT,
        "banner_window": BANNER_WINDOW,
    })


@app.route("/api/flows")
def api_flows():
    try:
        with db_connect() as con:
            rows = con.execute(
                """SELECT timestamp, flow_start, src_ip, dst_ip, src_port, dst_port,
                          protocol, capture_interface, vpn_probability, predicted_label
                   FROM detections ORDER BY id DESC LIMIT 50"""
            ).fetchall()
    except sqlite3.Error:
        rows = []
    return jsonify([dict(row) for row in rows])


init_db()
threading.Thread(target=predictor_loop, daemon=True).start()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
