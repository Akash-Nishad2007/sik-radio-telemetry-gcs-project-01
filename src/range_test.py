"""Capture and average fixed-distance SiK RSSI/noise readings into a CSV."""

import argparse
import csv
import glob
import os
import sys
import time
from pymavlink import mavutil


def detect_port():
    ports = sorted(glob.glob("/dev/ttyUSB*"))
    if not ports:
        sys.exit("No /dev/ttyUSB* radio detected. Plug in the SiK radio and retry.")
    return ports[0]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Average RADIO_STATUS readings at a fixed distance or location."
    )
    parser.add_argument("label", help="Spot label, e.g. 1m, 5m, or 1wall")
    parser.add_argument("--port", default=None, help="Serial device (auto-detects if omitted)")
    parser.add_argument("--baud", type=int, default=57600, help="Baud rate (default: 57600)")
    parser.add_argument("--samples", type=int, default=30, help="Target sample count (default: 30)")
    parser.add_argument("--timeout", type=int, default=60, help="Max test duration in seconds (default: 60)")
    parser.add_argument("--out", default="data/range.csv", help="Output CSV file (default: data/range.csv)")
    return parser.parse_args()


def main():
    args = parse_args()
    port = args.port if args.port else detect_port()
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)

    try:
        link = mavutil.mavlink_connection(port, baud=args.baud)
    except Exception as exc:
        sys.exit(f"Error opening {port}: {exc}")

    data = []
    last_beat = 0.0
    start = time.time()
    print(f"Sampling '{args.label}' on {port} (target: {args.samples} samples, timeout: {args.timeout}s)...")

    try:
        while len(data) < args.samples and (time.time() - start) < args.timeout:
            now = time.time()
            if now - last_beat >= 1.0:
                link.mav.heartbeat_send(
                    mavutil.mavlink.MAV_TYPE_GCS,
                    mavutil.mavlink.MAV_AUTOPILOT_INVALID,
                    0,
                    0,
                    0,
                )
                last_beat = now

            msg = link.recv_match(type="RADIO_STATUS", blocking=True, timeout=1)
            if msg:
                sample = (msg.rssi, msg.noise, msg.remrssi, msg.remnoise)
                data.append(sample)
                print(f"[{len(data):2d}/{args.samples}] raw={sample}")
    except KeyboardInterrupt:
        print("\nInterrupted early.")

    if not data:
        sys.exit("No RADIO_STATUS data received.")

    avg = [round(sum(col) / len(col) / 1.9 - 127.0, 1) for col in zip(*data)]
    write_header = not (os.path.isfile(args.out) and os.path.getsize(args.out) > 0)

    with open(args.out, "a", newline="") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(
                ["label", "samples", "rssi_dbm", "noise_dbm", "remrssi_dbm", "remnoise_dbm"]
            )
        writer.writerow([args.label, len(data)] + avg)

    print(f"Saved (dBm) to {args.out}: label={args.label}, n={len(data)}, values={avg}")


if __name__ == "__main__":
    main()
