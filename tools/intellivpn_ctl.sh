#!/bin/bash
set -euo pipefail

PROJECT_DIR=__PROJECT_DIR__
PROJECT_USER=__PROJECT_USER__
RUNTIME_DIR=/run/intellivpn
CAPTURE_PID="$RUNTIME_DIR/capture.pid"
INJECTOR_PID="$RUNTIME_DIR/injector.pid"

mkdir -p "$RUNTIME_DIR"
chmod 0755 "$RUNTIME_DIR"
exec 9>"$RUNTIME_DIR/control.lock"
flock -x 9

pid_running() {
  local path="$1"
  local pid
  local process_stat
  local process_state
  [[ -r "$path" ]] || return 1
  IFS= read -r pid < "$path" || return 1
  [[ "$pid" =~ ^[0-9]+$ && -r "/proc/$pid/stat" ]] || return 1
  process_stat="$(< "/proc/$pid/stat")"
  process_stat="${process_stat##*) }"
  process_state="${process_stat%% *}"
  [[ "$process_state" != Z && "$process_state" != X ]]
}

start_process() {
  local pidfile="$1"
  local logfile="$2"
  shift 2
  if pid_running "$pidfile"; then
    echo "Process is already running."
    return 1
  fi
  rm -f "$pidfile"
  setsid bash -c '
    exec 9>&-
    pidfile="$1"
    shift
    printf "%s\n" "$$" > "$pidfile"
    chmod 0644 "$pidfile"
    exec "$@"
  ' _ "$pidfile" "$@" >> "$logfile" 2>&1 &
  for _ in {1..30}; do
    if pid_running "$pidfile"; then
      sleep 0.1
      pid_running "$pidfile" && return 0
      break
    fi
    sleep 0.1
  done
  rm -f "$pidfile"
  echo "Process failed to start." >&2
  return 1
}

stop_process() {
  local pidfile="$1"
  local pid
  if ! pid_running "$pidfile"; then
    rm -f "$pidfile"
    echo "Process is already stopped."
    return 0
  fi
  IFS= read -r pid < "$pidfile"
  kill -INT -- "-$pid" 2>/dev/null || kill -INT "$pid" 2>/dev/null || true
  for _ in {1..80}; do
    pid_running "$pidfile" || break
    sleep 0.1
  done
  if pid_running "$pidfile"; then
    kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
    for _ in {1..30}; do
      pid_running "$pidfile" || break
      sleep 0.1
    done
  fi
  if pid_running "$pidfile"; then
    kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null || true
  fi
  rm -f "$pidfile"
  echo "Process stopped."
}

fix_live_ownership() {
  local project_group
  project_group="$(id -gn "$PROJECT_USER")"
  for path in "$PROJECT_DIR/live/flows.csv" "$PROJECT_DIR/live/detections.db" "$PROJECT_DIR/live/mode"; do
    if [[ -e "$path" ]]; then
      chown "$PROJECT_USER:$project_group" "$path"
    fi
  done
}

case "${1:-}" in
  mobile-setup)
    [[ $# -eq 1 ]] || { echo "Usage: mobile-setup" >&2; exit 2; }
    if [[ ! -e /sys/class/net/mobile0 ]]; then
      ip link add mobile0 type dummy
    fi
    ip link set mobile0 up
    echo "mobile0 is ready."
    ;;
  capture-start)
    [[ $# -eq 2 ]] || { echo "Usage: capture-start IFACE" >&2; exit 2; }
    iface="$2"
    [[ "$iface" =~ ^[A-Za-z0-9_.-]{1,15}$ ]] || { echo "Invalid interface." >&2; exit 2; }
    [[ -e "/sys/class/net/$iface" ]] || { echo "Interface does not exist." >&2; exit 2; }
    pid_running "$CAPTURE_PID" && { echo "Capture is already running." >&2; exit 1; }
    fix_live_ownership
    cd "$PROJECT_DIR"
    start_process "$CAPTURE_PID" "$PROJECT_DIR/live/capture.log" "$PROJECT_DIR/venv/bin/python" \
      "$PROJECT_DIR/tools/live_capture.py" --iface "$iface"
    fix_live_ownership
    echo "Capture started on $iface."
    ;;
  capture-stop)
    [[ $# -eq 1 ]] || { echo "Usage: capture-stop" >&2; exit 2; }
    stop_process "$CAPTURE_PID"
    ;;
  inject-start)
    [[ $# -eq 1 ]] || { echo "Usage: inject-start" >&2; exit 2; }
    [[ -e /sys/class/net/mobile0 ]] || { echo "mobile0 does not exist." >&2; exit 1; }
    flags="$(< /sys/class/net/mobile0/flags)"
    (( flags & 1 )) || { echo "mobile0 is not up." >&2; exit 1; }
    [[ -p /tmp/mobile_pipe.pcap ]] || { echo "/tmp/mobile_pipe.pcap is not a FIFO." >&2; exit 1; }
    pid_running "$INJECTOR_PID" && { echo "Injector is already running." >&2; exit 1; }
    start_process "$INJECTOR_PID" "$PROJECT_DIR/live/injector.log" \
      tcpreplay --intf1=mobile0 --topspeed /tmp/mobile_pipe.pcap
    echo "Injector started."
    ;;
  inject-stop)
    [[ $# -eq 1 ]] || { echo "Usage: inject-stop" >&2; exit 2; }
    stop_process "$INJECTOR_PID"
    ;;
  mobile-check)
    [[ $# -eq 1 ]] || { echo "Usage: mobile-check" >&2; exit 2; }
    output=""
    status=0
    output="$(timeout 8 tcpdump -i mobile0 -n -c 10 2>&1)" || status=$?
    if [[ -n "$output" ]]; then
      printf '%s\n' "$output"
    else
      echo "no packets on mobile0"
    fi
    exit "$status"
    ;;
  *)
    echo "Usage: intellivpn-ctl {mobile-setup|capture-start IFACE|capture-stop|inject-start|inject-stop|mobile-check}" >&2
    exit 2
    ;;
esac
