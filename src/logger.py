"""Log MAVLink flight and SiK radio telemetry over a serial link to CSV."""

import argparse
import csv
import os
import sys
import time
from pymavlink import mavutil


def parse_args():
    parser = argparse.ArgumentParser(
        description="Log altitude, battery voltage, and SiK RADIO_STATUS to CSV."
    )
    parser.add_argument(
        "--port", default="/dev/ttyUSB1", help="Serial device (default: /dev/ttyUSB1)"
    )
    parser.add_argument(
        "--baud", type=int, default=57600, help="Baud rate (default: 57600)"
    )
    parser.add_argument(
        "--outdir", default="data", help="Output directory for CSV logs (default: data)"
    )
    return parser.parse_args()


def main():
    args = parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    try:
        link = mavutil.mavlink_connection(args.port, baud=args.baud)
    except Exception as exc:
        sys.exit(f"Error opening {args.port}: {exc}")

    filename = os.path.join(args.outdir, f"log_{time.strftime('%H%M%S')}.csv")
    start = time.time()
    last_beat = 0.0
    alt = 0.0
    volt = 0.0

    print(f"Listening on {args.port} @ {args.baud} baud -> {filename}")
    print("Press Ctrl+C to stop.")

    with open(filename, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            ["seconds", "alt_m", "volt_V", "rssi", "noise", "remrssi", "remnoise"]
        )

        try:
            while True:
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

                msg = link.recv_match(blocking=True, timeout=1)
                if msg is None:
                    continue

                msg_type = msg.get_type()

                if msg_type == "GLOBAL_POSITION_INT":
                    alt = msg.relative_alt / 1000.0
                elif msg_type == "SYS_STATUS":
                    volt = msg.voltage_battery / 1000.0
                elif msg_type == "RADIO_STATUS":
                    elapsed = round(time.time() - start, 1)
                    print(
                        f"t={elapsed:6.1f}s  alt={alt:5.1f} m  volt={volt:5.2f} V  "
                        f"rssi={msg.rssi:3d}  noise={msg.noise:3d}  "
                        f"remrssi={msg.remrssi:3d}  remnoise={msg.remnoise:3d}"
                    )
                    writer.writerow(
                        [
                            elapsed,
                            alt,
                            volt,
                            msg.rssi,
                            msg.noise,
                            msg.remrssi,
                            msg.remnoise,
                        ]
                    )
                    file.flush()
        except KeyboardInterrupt:
            print(f"\nStopped. Log saved to {filename}")


if __name__ == "__main__":
    main()
