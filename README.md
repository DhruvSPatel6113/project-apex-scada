# Project Apex — Digital Twin SCADA & Automated Sorting System

An industrial **Hardware-in-the-Loop (HIL) / Software-in-the-Loop (SITL) Digital Twin SCADA** platform bridging **Factory I/O** 3D plant physics with a thread-safe **Python Modbus TCP/IP Master** and a real-time **Flask-SocketIO** operator dashboard.

---

## Architecture & Capabilities

- **Modbus TCP/IP Master (`pyModbusTCP`)**: Thread-locked (`threading.Lock`) 20 Hz polling loop (`50 ms` cycle) synchronizing discrete inputs, coils, input registers, and holding registers with Factory I/O on port `502`.
- **Bi-Directional Physical Panel & Web HMI Sync**:
  - Supports physical control panel buttons (`START`, `STOP`, `RESET`, `AUTO/MANUAL`, and Normally-Closed `E-STOP`) alongside WebSocket-driven remote overrides.
  - Drives physical indicator lamps (`LIGHT_START`, `LIGHT_STOP`, `LIGHT_RESET`) and live digital counters (`CNT_BLUE_HR`, `CNT_GREEN_HR`, `CNT_WASTE_HR`).
- **Automated Vision-Based Sorting Pipeline**:
  - Reads color IDs from the Factory I/O Vision Sensor (`VISION_SENSOR`) and dispatches non-blocking threaded diverter timers (`trigger_sorter`) for **Blue**, **Green**, and **Waste** lanes.
- **Safety-First NC Emergency Stop**:
  - Normally-Closed (`NC`) E-Stop monitoring immediately halts entry/exit conveyors, retracts all diverter coils (`S1_TURN`, `S1_BELT`, `S2_TURN`, `S2_BELT`), illuminates the fault lamp, and requires an explicit reset before restarting.
- **Live Telemetry & Dynamic Parameter Tuning**:
  - Real-time Socket.IO telemetry stream (`telemetry_update`) with uptime tracking, timestamped event logs, live conveyor speed tuning (`entry_speed`, `exit_speed`), and sorter travel delay calibration (`s1_delay`, `s2_delay`, `sorter_duration`).

---

## Modbus Register & Coil Map

| Signal | Type | Address | Description |
| :--- | :--- | :---: | :--- |
| `VISION_SENSOR` | Input Register | `0` | Detected part color ID (`1` = Blue, `4` = Green, other = Waste) |
| `ENTRY_CONV_HR` | Holding Register | `0` | Entry conveyor speed (`0–100%` scaled by `SPEED_SCALING_FACTOR`) |
| `EXIT_CONV_HR` | Holding Register | `1` | Exit conveyor speed (`0–100%` scaled by `SPEED_SCALING_FACTOR`) |
| `CNT_BLUE_HR` | Holding Register | `2` | Blue sorted counter display |
| `CNT_GREEN_HR` | Holding Register | `3` | Green sorted counter display |
| `CNT_WASTE_HR` | Holding Register | `4` | Waste part counter display |
| `BTN_START` | Discrete Input | `1` | Physical Start button |
| `BTN_RESET` | Discrete Input | `2` | Physical Reset / E-Stop clear button |
| `BTN_STOP` | Discrete Input | `3` | Physical Stop button (NC) |
| `BTN_ESTOP` | Discrete Input | `4` | Physical Emergency Stop (NC) |
| `SWITCH_AUTO` | Discrete Input | `5` | Auto (`True`) / Manual (`False`) selector |
| `S1_TURN` / `S1_BELT` | Coil | `3` / `4` | Sorter 1 diverter arm & belt |
| `S2_TURN` / `S2_BELT` | Coil | `5` / `6` | Sorter 2 diverter arm & belt |
| `LIGHT_START` / `RESET` / `STOP` | Coil | `9` / `10` / `11` | Control panel indicator lamps |

---

## Tech Stack

- **Backend & SCADA Master**: Python 3, Flask `3.0.0`, Flask-SocketIO `5.3.6`, pyModbusTCP `0.2.1`
- **Plant Simulation**: Factory I/O (Modbus TCP/IP Server on port `502`)
- **Frontend HMI**: HTML5 / JavaScript Socket.IO telemetry dashboard (`templates/index.html`)
- **Documentation**: `Project_Apex_Full_Report.docx`

---

## Quick Start

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
2. **Configure Factory I/O**:
   - Open the Sorting by Vision scene in Factory I/O and set the driver to **Modbus TCP/IP Server** (port `502`).
   - Update `SERVER_HOST` in `app.py` to match your Factory I/O host IP (e.g., `127.0.0.1` for local).
3. **Run the SCADA server**:
   ```bash
   python app.py
   ```
4. **Open the HMI**:
   Navigate to `http://localhost:5000` in your browser.

---

## Author
**Dhruv Patel** — B.Tech CSE, VIT Vellore (`2025–2029`)
