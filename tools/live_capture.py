#!/usr/bin/env python3
import argparse
import csv
import os
import threading
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
VENV_SITE = ROOT / "venv" / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
if VENV_SITE.exists():
    sys.path.insert(0, str(VENV_SITE))

from scapy.all import get_if_list
from scapy.sendrecv import AsyncSniffer
import cicflowmeter.flow_session as flow_session
from cicflowmeter.flow_session import FlowSession
from cicflowmeter import constants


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


class AppendingCSVWriter:
    def __init__(self, output_file):
        self.output_file = Path(output_file)
        self.output_file.parent.mkdir(parents=True, exist_ok=True)
        existed = self.output_file.exists() and self.output_file.stat().st_size > 0
        self.file = open(self.output_file, "a", newline="", buffering=1)
        os.chmod(self.output_file, 0o666)
        self.writer = csv.writer(self.file)
        self.write_header = not existed
        self.count = 0
        self.lock = threading.Lock()
        self.seen = set()

    def write(self, data):
        key = tuple(data.get(name) for name in (
            "timestamp", "src_ip", "dst_ip", "src_port", "dst_port", "protocol",
        ))
        with self.lock:
            if key in self.seen:
                return
            self.seen.add(key)
            if self.write_header:
                self.writer.writerow(data.keys())
                self.write_header = False
            self.writer.writerow(data.values())
            self.file.flush()
            os.fsync(self.file.fileno())
            self.count += 1

    def __del__(self):
        if hasattr(self, "file") and not self.file.closed:
            self.file.close()


# Live capture and PCAP replay share the configured flow output.
def main():
    config = load_config()
    parser = argparse.ArgumentParser(description="Live CICFlowMeter capture")
    parser.add_argument("--iface", "-i")
    parser.add_argument("--pcap", "-f", type=Path)
    parser.add_argument("--list-ifaces", action="store_true")
    args = parser.parse_args()

    if args.list_ifaces:
        print("Available interfaces:")
        for iface in get_if_list():
            print(iface)
        return

    if bool(args.iface) == bool(args.pcap):
        parser.error("Use exactly one of --iface or --pcap")

    if args.pcap:
        pcap = args.pcap if args.pcap.is_absolute() else ROOT / args.pcap
        if not pcap.exists():
            parser.error(f"PCAP not found: {pcap}")

    for name, attr in (
        ("clump_timeout", "CLUMP_TIMEOUT"),
        ("active_timeout", "ACTIVE_TIMEOUT"),
        ("expired_update", "EXPIRED_UPDATE"),
        ("bulk_bound", "BULK_BOUND"),
        ("packets_per_gc", "PACKETS_PER_GC"),
    ):
        setattr(constants, attr, config.get(name, getattr(constants, attr)))

    flow_session.EXPIRED_UPDATE = constants.EXPIRED_UPDATE
    flow_session.PACKETS_PER_GC = constants.PACKETS_PER_GC

    flows_path = ROOT / str(config.get("flows_csv", "live/flows.csv"))
    flows_path.parent.mkdir(parents=True, exist_ok=True)
    flows_path.write_text("", encoding="utf-8")
    os.chmod(flows_path, 0o666)

    mode_path = ROOT / "live" / "mode"
    mode_path.write_text("REPLAY (demo)" if args.pcap else "LIVE", encoding="utf-8")
    os.chmod(mode_path, 0o666)

    writer_holder = {}

    def writer_factory(output_mode, output):
        if "writer" not in writer_holder:
            writer_holder["writer"] = AppendingCSVWriter(output)
        return writer_holder["writer"]

    flow_session.output_writer_factory = writer_factory

    class InterfaceFlowSession(FlowSession):
        def __init__(self, capture_interface, *session_args, **session_kwargs):
            self.capture_interface = capture_interface
            super().__init__(*session_args, **session_kwargs)

        def garbage_collect(self, latest_time):
            for key in list(self.flows.keys()):
                flow = self.flows.get(key)
                if not flow or (
                    latest_time is not None
                    and latest_time - flow.latest_timestamp < constants.EXPIRED_UPDATE
                    and flow.duration < 10
                ):
                    continue
                data = flow.get_data(self.fields)
                data["capture_interface"] = self.capture_interface
                self.output_writer.write(data)
                del self.flows[key]

        def flush_flows(self):
            for flow in list(self.flows.values()):
                data = flow.get_data(self.fields)
                data["capture_interface"] = self.capture_interface
                self.output_writer.write(data)
            self.flows.clear()

    interfaces = []
    if args.pcap:
        interfaces = [f"pcap:{args.pcap.name}"]
    else:
        interfaces = [item.strip() for item in args.iface.split(",") if item.strip()]
        if not interfaces:
            parser.error("--iface has no interface names")

    sniffers = []
    sessions = []
    for interface in interfaces:
        session = InterfaceFlowSession(
            interface,
            output_mode="csv",
            output=str(flows_path),
            fields=None,
        )
        if args.pcap:
            sniffer = AsyncSniffer(
                offline=str(args.pcap),
                filter="ip and (tcp or udp)",
                prn=session.process,
                store=False,
            )
        else:
            sniffer = AsyncSniffer(
                iface=interface,
                filter="ip and (tcp or udp)",
                prn=session.process,
                store=False,
            )
        sniffers.append(sniffer)
        sessions.append(session)

    for sniffer in sniffers:
        sniffer.start()
    try:
        while any(sniffer.running for sniffer in sniffers):
            time.sleep(0.1)
    except KeyboardInterrupt:
        for sniffer in sniffers:
            sniffer.stop()
        for sniffer in sniffers:
            sniffer.join()
    finally:
        for session in sessions:
            session.flush_flows()

    writer = writer_holder.get("writer")
    print(f"Flows processed: {writer.count if writer else 0}")


if __name__ == "__main__":
    main()
