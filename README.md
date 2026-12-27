# 📡 SiK Radio Telemetry Ground Station

A hardware-in-the-loop (HIL) telemetry pipeline where an **ArduPilot SITL simulated drone** transmits live MAVLink packets over **two real 433 MHz SiK radios**, and a custom **Python ground station** logs, visualizes, and characterizes the RF link in real time.

`ArduPilot SITL` · `MAVLink` · `SiK 433 MHz` · `Python` · `pymavlink` · `matplotlib` · `Ubuntu 22.04`

![Live dashboard](images/05_flight_dashboard.png)

*Full takeoff, 10 m hover, and landing telemetry received over the 433 MHz air interface, alongside local and remote RSSI/noise floors.*

> **Real vs. Simulated:** The 433 MHz SiK radios, wireless link, packet loss, and RSSI/noise measurements are **real hardware data**. The drone airframe, GPS, altitude, and battery are **simulated** in ArduPilot SITL. No physical drone was flown.

## Contents
[Architecture](#-architecture) · [Hardware & Software](#-hardware-and-software) · [Build & Workflow](#-build-and-workflow) · [Experimental Results](#-experimental-results) · [Troubleshooting](#-troubleshooting) · [Quick Start](#-quick-start) · [Limitations & Next Steps](#-limitations-and-next-steps)

---

## 🔁 Architecture

```mermaid
flowchart LR
    A[ArduPilot SITL<br/>ArduCopter 4.8.0-dev] -->|MAVLink over USB<br/>57,600 baud| B[SiK Radio 1<br/>433 MHz TX/RX]
    B -.->|433 MHz FHSS<br/>~8 dBm over air| C[SiK Radio 2<br/>433 MHz TX/RX]
    C -->|USB Serial| D[Python Ground Station<br/>pymavlink]
    D --> E[CSV Telemetry Logs]
    D --> F[Live Matplotlib Plots]
```

| Term | Meaning |
|---|---|
| **SITL** | Software In The Loop — runs real ArduPilot firmware on Ubuntu without physical flight hardware |
| **MAVLink** | Lightweight binary packet protocol with checksums and sequence tracking for UAV telemetry |
| **RSSI** | Received Signal Strength Indicator (converted to approximate dBm via `value / 1.9 - 127`) |
| **SNR** | Signal-to-Noise Ratio (`signal_dBm - noise_dBm`); higher margin means a more reliable link |

---

## 🧰 Hardware and Software

| Component | Details |
|---|---|
| **Telemetry Radios** | SimpliFly 433 MHz SiK telemetry pair (rated 100 mW) with dipole antennas |
| **Transmit Power** | Setting `8` (~8 dBm, roughly 6 mW) |
| **Serial Link** | `57,600` baud over `/dev/ttyUSB0` and `/dev/ttyUSB1` |
| **Host System** | Ubuntu 22.04 LTS, Python 3.10, `pymavlink`, `matplotlib`, `MAVProxy` |
| **Flight Simulator** | ArduPilot SITL (`ArduCopter 4.8.0-dev`) |
| **Remote Power (Range Test)** | Smartphone + USB Type-C cable powering the stationary far radio |

---

## 🪜 Build and Workflow

### 1. Fly the Simulated Drone (SITL)
Launch ArduCopter SITL and execute a 10 m guided takeoff and landing:

```bash
cd ~/ros2_ws/src/ardupilot/ArduCopter
../Tools/autotest/sim_vehicle.py -v ArduCopter --console --map
```

In the MAVProxy prompt: `mode guided` → `arm throttle` → `takeoff 10` → `mode land`.

![Simulator takeoff](images/01_simulator_takeoff.png)

### 2. Route MAVLink Over the 433 MHz SiK Link
Mirror SITL output to Radio 1 (`/dev/ttyUSB0`) and receive it on a second MAVProxy console via Radio 2 (`/dev/ttyUSB1`):

```bash
# Terminal 1: SITL forwarding to Radio 1
../Tools/autotest/sim_vehicle.py -v ArduCopter --console --map --out=/dev/ttyUSB0,57600

# Terminal 2: Verify reception on Radio 2
mavproxy.py --master=/dev/ttyUSB1,57600 --console
```

![Two consoles](images/02_radio_link.png)

*Left: direct SITL link (0% loss). Right: same flight received over 433 MHz radio — **16,410 packets received, 710 lost (4.1% loss)**.*

### 3. Custom Python Logger & Live Dashboard
MAVProxy on Radio 2 was replaced with custom `pymavlink` scripts:

- **[`src/logger.py`](src/logger.py)** — Sends a 1 Hz GCS `HEARTBEAT` (triggering SiK `RADIO_STATUS` injection), caches asynchronous `GLOBAL_POSITION_INT` (altitude) and `SYS_STATUS` (battery voltage) messages, and flushes synchronized rows to CSV.
- **[`src/dashboard.py`](src/dashboard.py)** — Polls the active CSV log at 1 Hz (or replays any saved CSV) and plots altitude plus local/remote signal and noise floors in dBm.

![Messages received](images/03_messages_received.png)
![Logger output](images/04_logger_output.png)

### 4. Indoor RF Link Profiling
With one radio powered remotely by a phone and the second attached to the laptop, two dedicated RF test utilities characterize indoor propagation:

- **[`src/range_test.py`](src/range_test.py)** — Collects up to 30 `RADIO_STATUS` samples at a fixed spot and appends averaged dBm readings to `data/range.csv`.
- **[`src/range_live.py`](src/range_live.py)** — Streams a real-time walk-test graph with Spacebar landmark markers and saves both the CSV log and plot on window close.

---

## 📊 Experimental Results

Full technical write-up available in **[`docs/project_report.pdf`](docs/project_report.pdf)**.

### Flight Link Observation
In the 350 s dashboard capture at the top, both radios sat stationary on a desk while SITL flew to 10 m and landed. Near `t = 250 s`, remote RSSI and noise briefly dropped to `-127 dBm`, which corresponds to a raw register value of `0` (an empty remote status report).

### Indoor Walk Test
![Walk test](images/06_walk_test.png)

| Metric | Near Start | Weakest Point (approx.) |
|---|---|---|
| **Signal at Laptop (Local)** | −41 dBm | −82 dBm |
| **Signal at Far Radio (Remote)** | −43 dBm | −86 dBm |
| **Minimum Laptop SNR** | ~53 dB | **14 dB** (`−82 − (−96)`) |

- Signal attenuated smoothly while walking away and recovered symmetrically on return; the link stayed up throughout.
- **EMI Observation:** The far radio's noise floor dropped by ~15 dB (from ~−98 dBm down to ~−114 dBm) as soon as the laptop moved away, pointing to likely near-field RF noise from the laptop electronics.

### Fixed-Distance Comparison

| Distance | Local Signal | Local Noise | SNR (`Signal − Noise`) |
|---|---|---|---|
| **1 m** | −58.7 dBm | −98.5 dBm | 39.8 dB |
| **5 m** | −66.4 dBm | −98.1 dBm | 31.7 dB |

Measured attenuation from 1 m to 5 m was **7.7 dB**, compared to the ideal Friis free-space prediction of $20 \log_{10}(5/1) \approx \mathbf{14.0\text{ dB}}$. Indoor multipath reflections, wall scattering, antenna orientation, and body shadowing account for the deviation (single run per distance).

---

## 🛠 Troubleshooting

| Problem | Root Cause | Fix |
|---|---|---|
| No MAVProxy console or map window | Missing `wx` GUI package | `sudo apt install python3-wxgtk4.0` |
| `land` command rejected in MAVProxy | Landing is a flight mode, not a standalone command | Use `mode land` |
| Only one `/dev/ttyUSB*` port listed | Loose USB enumeration on second radio | Unplug and reconnect radio |
| Python script never started | Editor held the foreground terminal | Launch editors in background (`gedit file.py &`) |

---

## ▶ Quick Start

**Prerequisites:** ArduPilot SITL installed, user added to `dialout` group (`sudo usermod -aG dialout $USER`), and **antennas screwed onto both radios before powering on**.

```bash
git clone https://github.com/Akash-Nishad2007/sik-radio-telemetry-gcs.git
cd sik-radio-telemetry-gcs
pip install -r requirements.txt
```

```bash
# Replay a saved flight log (no hardware required)
python3 src/dashboard.py data/log_150340.csv

# Live HIL flight logging (with SITL outputting to /dev/ttyUSB0)
python3 src/logger.py --port /dev/ttyUSB1
python3 src/dashboard.py

# Indoor RF tests (single radio plugged into laptop, far radio powered separately)
python3 src/range_test.py 5m
python3 src/range_live.py
```

> **RF Compliance Note:** Radio regulations vary by country. In India, licence-exempt operation in the 433 MHz band is restricted to low-power indoor use—verify local rules and keep TX power low during testing.

---

## 🚧 Limitations and Next Steps

- **Simulated airframe:** Replace SITL with a physical Pixhawk/ArduPilot flight controller for full hardware flight telemetry.
- **Unmarked walk distances & latency:** Repeat multi-run range sweeps with taped distance intervals and measure round-trip MAVLink latency.
- **Next milestone:** Stream simulated 2D range-sensor / indoor arena mapping points over this same 433 MHz telemetry link.

---
**Akash Nishad** · B.Tech ECE, NIT Agartala · Built with official ArduPilot/pymavlink documentation and AI-assisted coding.
