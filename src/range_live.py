"""Live indoor walk-test plotter with Spacebar landmark markers and CSV logging."""

import argparse
import csv
import glob
import os
import sys
import time
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from pymavlink import mavutil


def detect_port():
    ports = sorted(glob.glob("/dev/ttyUSB*"))
    if not ports:
        sys.exit("No /dev/ttyUSB* radio detected. Plug in the SiK radio and retry.")
    return ports[0]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Plot live local/remote RSSI and noise while walking."
    )
    parser.add_argument("--port", default=None, help="Serial device (auto-detects if omitted)")
    parser.add_argument("--baud", type=int, default=57600, help="Baud rate (default: 57600)")
    parser.add_argument("--outdir", default="data", help="Output folder for CSV/PNG (default: data)")
    return parser.parse_args()


def main():
    args = parse_args()
    port = args.port if args.port else detect_port()
    os.makedirs(args.outdir, exist_ok=True)

    try:
        link = mavutil.mavlink_connection(port, baud=args.baud)
    except Exception as exc:
        sys.exit(f"Error opening {port}: {exc}")

    stamp = time.strftime("%H%M%S")
    csv_path = os.path.join(args.outdir, f"walk_{stamp}.csv")
    png_path = os.path.join(args.outdir, f"walk_{stamp}.png")

    start = time.time()
    last_beat = 0.0
    mark = 0
    t = []
    values = [[], [], [], []]
    names = ["signal", "noise", "remote signal", "remote noise"]

    file = open(csv_path, "w", newline="")
    writer = csv.writer(file)
    writer.writerow(["seconds", "mark"] + names)

    fig, ax = plt.subplots(figsize=(10, 6))
    lines = [ax.plot([], [], label=n)[0] for n in names]
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("dBm")
    ax.set_ylim(-125, -25)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper right")
    fig.tight_layout()

    print(f"Live walk test on {port} -> {csv_path}")
    print("Press SPACE inside the plot window to drop a marker. Close window to save.")

    def on_key(event):
        nonlocal mark
        if event.key == " " and t:
            mark += 1
            ax.axvline(t[-1], color="gray", linestyle="--")
            ax.text(t[-1], -30, str(mark))

    def on_close(_event):
        fig.savefig(png_path, dpi=150)
        if not file.closed:
            file.close()
        print(f"Saved plot to {png_path} and CSV to {csv_path}")

    def update(_frame):
        nonlocal last_beat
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

        while True:
            msg = link.recv_match(blocking=False)
            if msg is None:
                break
            if msg.get_type() != "RADIO_STATUS":
                continue

            t.append(round(time.time() - start, 1))
            row = [
                round(v / 1.9 - 127.0, 1)
                for v in (msg.rssi, msg.noise, msg.remrssi, msg.remnoise)
            ]
            for store, val, line in zip(values, row, lines):
                store.append(val)
                line.set_data(t, store)

            writer.writerow([t[-1], mark] + row)
            file.flush()

        ax.relim()
        ax.autoscale_view(scaley=False)
        ax.set_ylim(-125, -25)

    fig.canvas.mpl_connect("key_press_event", on_key)
    fig.canvas.mpl_connect("close_event", on_close)
    _animation = FuncAnimation(fig, update, interval=200, cache_frame_data=False)
    plt.show()


if __name__ == "__main__":
    main()
