"""Live (or replay) Matplotlib dashboard for SiK telemetry CSV logs."""

import argparse
import csv
import glob
import os
import sys
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation


def dbm(value):
    return float(value) / 1.9 - 127.0


def find_latest_log():
    candidates = glob.glob("data/log_*.csv") + glob.glob("log_*.csv")
    if not candidates:
        sys.exit(
            "No log_*.csv files found in data/ or current directory.\n"
            "Run src/logger.py first or pass a file path: python3 src/dashboard.py <file.csv>"
        )
    return max(candidates, key=os.path.getmtime)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Plot altitude and local/remote RSSI & noise from a logger CSV."
    )
    parser.add_argument(
        "csv_file",
        nargs="?",
        default=None,
        help="Optional CSV path (defaults to newest log_*.csv)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=1000,
        help="Refresh interval in milliseconds (default: 1000)",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    filename = args.csv_file if args.csv_file else find_latest_log()
    if not os.path.isfile(filename):
        sys.exit(f"File not found: {filename}")

    print(f"Visualizing: {filename}")
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    fig.suptitle(f"SiK Telemetry Dashboard ({os.path.basename(filename)})")

    def update(_frame):
        t, alt, rssi, noise, remrssi, remnoise = [], [], [], [], [], []
        with open(filename, newline="") as f:
            for row in csv.DictReader(f):
                try:
                    t.append(float(row["seconds"]))
                    alt.append(float(row["alt_m"]))
                    rssi.append(dbm(row["rssi"]))
                    noise.append(dbm(row["noise"]))
                    remrssi.append(dbm(row["remrssi"]))
                    remnoise.append(dbm(row["remnoise"]))
                except (KeyError, TypeError, ValueError):
                    continue

        if not t:
            return

        for ax in (ax1, ax2, ax3):
            ax.clear()
            ax.grid(True, alpha=0.3)

        ax1.plot(t, alt, linewidth=1.5)
        ax1.set_ylabel("Altitude (m)")

        ax2.plot(t, rssi, label="signal")
        ax2.plot(t, noise, label="noise")
        ax2.set_ylabel("Local (dBm)")
        ax2.legend(loc="upper left")

        ax3.plot(t, remrssi, label="signal")
        ax3.plot(t, remnoise, label="noise")
        ax3.set_ylabel("Remote (dBm)")
        ax3.set_xlabel("Time (s)")
        ax3.legend(loc="upper left")

        fig.tight_layout()

    _animation = FuncAnimation(
        fig, update, interval=args.interval, cache_frame_data=False
    )
    plt.show()


if __name__ == "__main__":
    main()
