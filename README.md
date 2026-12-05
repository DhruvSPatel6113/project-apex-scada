# Project Apex — Digital Twin SCADA & Automated Sorting System

An industrial **Hardware-in-the-Loop (HIL) / Software-in-the-Loop (SITL) Digital Twin SCADA** platform that bridges **Factory I/O** 3D plant simulation with a thread-safe **Python Modbus TCP/IP Master** and a real-time **Flask-SocketIO** web HMI dashboard.

---

## Table of Contents

1. [Project Overview (Non-Technical)](#project-overview-non-technical)
2. [Tech Stack & Dependencies](#tech-stack--dependencies)
3. [System Architecture & Data Flow](#system-architecture--data-flow)
4. [Complete Codebase Map (File-by-File Reference)](#complete-codebase-map-file-by-file-reference)
5. [Getting Started](#getting-started)
6. [Testing & Verification](#testing--verification)
7. [Developer Editing Guide](#developer-editing-guide)

---

## Project Overview (Non-Technical)

### Purpose & Problem Solved
In industrial automation, testing conveyor control logic, vision-based sorting, and emergency-stop safety interlocks directly on physical factory hardware is expensive and risky. **Project Apex** solves this by pairing a 3D physics-based virtual factory (**Factory I/O**) with a real industrial communication protocol (**Modbus TCP/IP**) and a live operator control room in the browser (**SCADA Web HMI**).

### What "HIL/SITL Digital Twin SCADA" Means
- **Digital Twin**: A virtual replica of a physical sorting station (conveyors, vision camera, diverter arms, physical push-buttons, indicator lamps, and digital counters) running in Factory I/O.
- **SITL / HIL (Software-in-the-Loop / Hardware-in-the-Loop)**: Instead of using a proprietary PLC inside the simulation, an external Python controller (`app.py`) acts as the real-time SCADA/PLC master over Modbus TCP/IP. Because the Python master speaks standard Modbus TCP/IP on port `502`, the same control logic can talk to a simulated plant or real industrial I/O.
- **SCADA (Supervisory Control and Data Acquisition)**: Operators can monitor live throughput, inspect colorized event logs, tune belt speeds and diverter timings on the fly, and start/stop/emergency-stop the line from either the **physical Factory I/O control panel** or the **web dashboard**.

### Key Features
- **Bi-Directional Control Sync**: Start, Stop, Emergency Stop (E-Stop), Reset, and Auto/Manual mode work seamlessly from both the Factory I/O panel buttons and the Web HMI, with physical indicator lamps (`LIGHT_START`, `LIGHT_STOP`, `LIGHT_RESET`) and digital displays (`CNT_BLUE_HR`, `CNT_GREEN_HR`, `CNT_WASTE_HR`) kept in sync.
- **Automated Vision-Based Sorting**: Reads part color IDs from the Factory I/O Vision Sensor (`VISION_SENSOR`) and routes **Blue** parts (`ID: 1`) to Sorter 1, **Green** parts (`ID: 4`) to Sorter 2, and all other parts as **Waste** down the main exit belt.
- **Safety-First Normally-Closed (NC) E-Stop**: Tripping E-Stop (from either the physical NC button or the Web UI) immediately zeroes entry/exit conveyor speeds, retracts both sorter diverters, illuminates the reset/fault lamp, and blocks restarting until explicitly cleared.
- **Live Telemetry & Dynamic Parameter Tuning**: Streams 20 Hz updates to the browser for animated conveyor visualizers, animated part boxes, a Chart.js production breakdown doughnut chart, per-minute/per-hour throughput calculation, timestamped terminal logs, and live sliders for belt speeds and sorter delays.

### Typical Operator Workflow
1. Launch Factory I/O with the **Sorting by Vision** scene configured as a **Modbus TCP/IP Server** on port `502`.
2. Start the Python SCADA server (`python app.py`) and open `http://localhost:5000` in a browser.
3. Ensure **AUTO** mode is selected and press **System Start** (Web UI) or **START** (Factory I/O panel).
4. Watch parts pass the vision sensor: Blue and Green parts are diverted at their calibrated travel delays (`s1_delay`, `s2_delay`), while Waste parts continue to the exit line.
5. Tune conveyor speeds (`entry_speed`, `exit_speed`) or sorter timings in real time if parts arrive too early or late at the diverters.
6. Use **System Stop** for a normal halt, **EMERGENCY STOP** for an immediate safety halt, and **Reset System / Reset Factory Logic** to clear an E-Stop and zero counters and uptime.

---

## Tech Stack & Dependencies

Exact runtime dependencies from [`requirements.txt`](file:///C:/Users/DSP/.gemini/antigravity/scratch/github_readmes/project-apex-scada/requirements.txt):

| Component | Package / Technology | Version | Purpose |
| :--- | :--- | :--- | :--- |
| Language | Python | Python 3 | Backend SCADA master and web server |
| Web Framework | `Flask` | `3.0.0` | Serves the HTML HMI template (`/` route) |
| Real-Time Transport | `Flask-SocketIO` | `5.3.6` | Bi-directional WebSocket telemetry and commands (`async_mode='threading'`) |
| Industrial Protocol | `pyModbusTCP` | `0.2.1` | Modbus TCP/IP client (`ModbusClient`) polling Factory I/O |
| Async Worker Support | `eventlet` | `0.33.3` | Listed in `requirements.txt` (note: `app.py` explicitly sets `async_mode='threading'`) |
| Frontend HMI | HTML5 / CSS3 / Vanilla JS | — | Operator dashboard in `templates/index.html` |
| Frontend Libraries (CDN) | Socket.IO JS | `4.0.1` | Browser WebSocket client (`cdnjs.cloudflare.com`) |
| Frontend Charts (CDN) | Chart.js | Latest CDN | Live Blue/Green/Waste doughnut chart (`cdn.jsdelivr.net`) |
| Plant Simulator | Factory I/O | — | External 3D plant simulation acting as Modbus TCP/IP Server (port `502`) |

---

## System Architecture & Data Flow

The system runs two concurrent execution paths inside [`app.py`](file:///C:/Users/DSP/.gemini/antigravity/scratch/github_readmes/project-apex-scada/app.py):
1. **Background SCADA Loop (`factory_io_loop` daemon thread)**: Runs every `50 ms` (`20 Hz`), acquires `modbus_lock` for thread-safe Modbus TCP/IP reads/writes to Factory I/O, executes sorting/safety logic, spawns per-part `trigger_sorter` timer threads, and broadcasts `telemetry_update` over Socket.IO.
2. **Flask-SocketIO Web Server (`socketio.run` on `0.0.0.0:5000`)**: Serves [`templates/index.html`](file:///C:/Users/DSP/.gemini/antigravity/scratch/github_readmes/project-apex-scada/templates/index.html) and handles incoming operator commands (`btn_start`, `btn_stop`, `btn_estop`, `btn_reset`, `set_mode`, `update_setting`).

```mermaid
flowchart LR
    subgraph FIO["Factory I/O (3D Plant Simulator)"]
        PANEL["Physical Panel\nDiscrete Inputs 1..5\nCoils 9..11"]
        SENSORS["Vision Sensor\nInput Register 0"]
        ACTUATORS["Conveyors and Counters\nHolding Registers 0..4\nSorter Coils 3..6"]
    end

    subgraph PY["Python SCADA Master (app.py)"]
        MODBUS["pyModbusTCP Client\nHost 172.16.87.165 Port 502\nthreading.Lock"]
        LOOP["factory_io_loop (20 Hz)\nPanel Sync, Safety, Sorting"]
        SORTER["trigger_sorter Threads\nTimed Diverter Coils"]
        STATE["Shared In-Memory State\nsystem_state, system_settings\nsorted_count"]
        WS["Flask-SocketIO Server\n0.0.0.0:5000 (threading)"]
    end

    subgraph HMI["Web Browser HMI (templates/index.html)"]
        UI["Smart Sorting Station UI\nControls, Sliders, Belts\nChart.js, Terminal Log"]
    end

    PANEL -- "Read Discrete Inputs" --> MODBUS
    SENSORS -- "Read Input Register" --> MODBUS
    MODBUS -- "Write Coils & Holding Regs" --> ACTUATORS

    MODBUS <--> LOOP
    LOOP --> SORTER
    SORTER -- "safe_write_coil" --> MODBUS
    LOOP <--> STATE
    STATE --> WS

    WS -- "telemetry_update (20 Hz)" --> UI
    UI -- "btn_start / btn_stop / btn_estop\nbtn_reset / set_mode / update_setting" --> WS
    WS -- "Updates" --> STATE
```

---

## Complete Codebase Map (File-by-File Reference)

### Directory Tree

```text
project-apex-scada/
├── .gitignore                   # Ignores __pycache__/, *.py[cod], .venv/, venv/, .env, OS metadata
├── Project_Apex_Full_Report.docx# Binary Word document with the full academic/project report
├── README.md                    # Project documentation (this file)
├── app.py                       # Flask-SocketIO server, Modbus TCP/IP master, and 20 Hz control loop
├── requirements.txt             # Pinned Python dependencies (Flask, Flask-SocketIO, pyModbusTCP, eventlet)
└── templates/
    └── index.html               # Web HMI dashboard (lines 1-435 commented legacy UI; lines 440-764 active UI)
```

---

### `app.py` — Backend SCADA Master & WebSocket Server

[`app.py`](file:///C:/Users/DSP/.gemini/antigravity/scratch/github_readmes/project-apex-scada/app.py) is the entire backend. Below is every constant, data structure, function, route, and Socket.IO event in the file.

#### 1. Connection & Threading Configuration
- `app`: `Flask(__name__)` with `SECRET_KEY = 'scada_secret!'`
- `socketio`: `SocketIO(app, cors_allowed_origins="*", async_mode='threading')`
- `SERVER_HOST`: `"172.16.87.165"` (hardcoded target IP for Factory I/O Modbus TCP/IP Server)
- `SERVER_PORT`: `502`
- `c`: `ModbusClient(host=SERVER_HOST, port=SERVER_PORT, auto_open=True)`
- `modbus_lock`: `threading.Lock()` guarding all `c.read_*` and `c.write_*` calls across `factory_io_loop` and `trigger_sorter` threads
- `SPEED_SCALING_FACTOR`: `10` (converts `0–100%` UI speed to `0–10` raw Modbus value via `int((speed_percentage / 100.0) * SPEED_SCALING_FACTOR)`)

#### 2. Complete Modbus Register & Coil Map

| Symbol | Modbus Type | Address | Direction (from Master) | Description |
| :--- | :--- | :---: | :--- | :--- |
| `VISION_SENSOR` | Input Register | `0` | Read (`read_input_registers`) | Color ID from vision sensor: `0` = none, `1` = Blue, `4` = Green, any other non-zero = Waste |
| `ENTRY_CONV_HR` | Holding Register | `0` | Write (`write_single_register`) | Entry conveyor speed (`0–100%` scaled by `SPEED_SCALING_FACTOR`) |
| `EXIT_CONV_HR` | Holding Register | `1` | Write (`write_single_register`) | Exit conveyor speed (`0–100%` scaled by `SPEED_SCALING_FACTOR`) |
| `CNT_BLUE_HR` | Holding Register | `2` | Write (`write_single_register`) | Blue sorted count sent to Factory I/O digital display |
| `CNT_GREEN_HR` | Holding Register | `3` | Write (`write_single_register`) | Green sorted count sent to Factory I/O digital display |
| `CNT_WASTE_HR` | Holding Register | `4` | Write (`write_single_register`) | Waste count sent to Factory I/O digital display |
| `BTN_START` | Discrete Input | `1` | Read (`read_discrete_inputs`) | Physical Start button (rising-edge triggered) |
| `BTN_RESET` | Discrete Input | `2` | Read (`read_discrete_inputs`) | Physical Reset button (rising-edge triggered; resets counts & uptime) |
| `BTN_STOP` | Discrete Input | `3` | Read (`read_discrete_inputs`) | Physical Stop button, **Normally-Closed (NC)** (falling-edge triggered) |
| `BTN_ESTOP` | Discrete Input | `4` | Read (`read_discrete_inputs`) | Physical Emergency Stop, **Normally-Closed (NC)** (trip on falling edge, clear on rising edge) |
| `SWITCH_AUTO` | Discrete Input | `5` | Read (`read_discrete_inputs`) | Physical Auto/Manual selector (`True` = `"AUTO"`, `False` = `"MANUAL"`) |
| `S1_TURN` | Coil | `3` | Write (`write_single_coil`) | Sorter 1 diverter arm (Blue lane) |
| `S1_BELT` | Coil | `4` | Write (`write_single_coil`) | Sorter 1 diverter belt (Blue lane) |
| `S2_TURN` | Coil | `5` | Write (`write_single_coil`) | Sorter 2 diverter arm (Green lane) |
| `S2_BELT` | Coil | `6` | Write (`write_single_coil`) | Sorter 2 diverter belt (Green lane) |
| `LIGHT_START` | Coil | `9` | Write (`write_single_coil`) | Physical Start indicator lamp (`system_state["running"]`) |
| `LIGHT_RESET` | Coil | `10` | Write (`write_single_coil`) | Physical Reset/Fault indicator lamp (`system_state["estop_active"]`) |
| `LIGHT_STOP` | Coil | `11` | Write (`write_single_coil`) | Physical Stop indicator lamp (`not system_state["running"]`) |

#### 3. In-Memory State Dictionaries
- `system_state`:
  - `"running"` (`bool`, default `False`): Whether the line is active.
  - `"mode"` (`str`, default `"AUTO"`): `"AUTO"` or `"MANUAL"`.
  - `"estop_active"` (`bool`, default `False`): Emergency stop latch state.
  - `"status_msg"` (`str`, default `"System Offline"`): Latest status text shown in the HMI.
  - `"uptime"` (`float`, default `0.0`): Accumulated active running seconds (`+= 0.05` per tick).
  - `"logs"` (`list[str]`, default `[]`): Newest-first list of up to `40` formatted log strings (`"[HH:MM:SS] [LEVEL] msg"`).
- `system_settings`:
  - `"entry_speed"` (`100`), `"exit_speed"` (`100`): Conveyor speed percentages (`0–100`).
  - `"s1_delay"` (`1.8`), `"s2_delay"` (`3.6`): Travel delay in seconds before actuating Sorter 1 / Sorter 2.
  - `"sorter_duration"` (`2.0`): Seconds that a sorter's `turn_coil` and `belt_coil` remain `True`.
- `sorted_count`:
  - `{"blue": 0, "green": 0, "waste": 0, "total": 0}`

#### 4. Functions & Control Loop
- `log_event(msg, level="INFO")`: Prepends `"[HH:MM:SS] [level] msg"` to `system_state["logs"]` and trims to `40` entries.
- `safe_write_coil(address, state)`: Acquires `modbus_lock` and calls `c.write_single_coil(address, state)` if `c.is_open`.
- `safe_write_raw_register(address, value)`: Acquires `modbus_lock` and calls `c.write_single_register(address, int(value))` if `c.is_open`.
- `safe_write_speed_register(address, speed_percentage)`: Scales percentage by `SPEED_SCALING_FACTOR / 100.0` and writes to holding register under `modbus_lock`.
- `trigger_sorter(turn_coil, belt_coil, travel_time)`: Sleeps `travel_time`, turns `turn_coil` and `belt_coil` on, sleeps `system_settings["sorter_duration"]`, then turns both off.
- `factory_io_loop()`: Infinite `20 Hz` (`time.sleep(0.05)`) loop:
  1. Reconnects `c.open()` if closed.
  2. Reads 5 discrete inputs (`BTN_START` through `SWITCH_AUTO`) and performs edge detection against `prev_panel`.
  3. Writes panel lights (`LIGHT_START`, `LIGHT_STOP`, `LIGHT_RESET`) and counter holding registers (`CNT_BLUE_HR`, `CNT_GREEN_HR`, `CNT_WASTE_HR`).
  4. If `running` and not `estop_active`: increments `uptime` by `0.05`; if `mode == "AUTO"`, writes conveyor speeds, reads `VISION_SENSOR`, edge-detects new parts (`current_color != 0 and previous_color == 0`), increments counters, logs, and spawns a `threading.Thread` running `trigger_sorter(...)` for Blue (`1`) or Green (`4`).
  5. Otherwise (stopped or E-Stop): writes `0` to `ENTRY_CONV_HR` and `EXIT_CONV_HR` and `False` to `S1_TURN`, `S1_BELT`, `S2_TURN`, `S2_BELT`.
  6. Emits `telemetry_update` with `{'state': system_state, 'counts': sorted_count, 'settings': system_settings}`.

#### 5. Flask Routes & Socket.IO Events
- `GET /` (`index()`): Renders `templates/index.html`.
- `@socketio.on('btn_start')` (`handle_start`): Sets `running = True` if `not estop_active`.
- `@socketio.on('btn_stop')` (`handle_stop`): Sets `running = False`.
- `@socketio.on('btn_estop')` (`handle_estop`): Sets `running = False` and `estop_active = True`.
- `@socketio.on('btn_reset')` (`handle_reset`): Resets `sorted_count` to zeros, `estop_active = False`, and `uptime = 0`.
- `@socketio.on('set_mode')` (`handle_mode(data)`): Sets `system_state["mode"] = data['mode']`.
- `@socketio.on('update_setting')` (`handle_setting(data)`): Sets `system_settings[data['key']] = float(data['value'])`.

---

### `templates/index.html` — Web HMI Dashboard

> **Important Structure Note**: Lines `1–435` of [`templates/index.html`](file:///C:/Users/DSP/.gemini/antigravity/scratch/github_readmes/project-apex-scada/templates/index.html) are commented out (`<!-- ... -->`) and contain two earlier UI drafts (*Smart Conveyor SCADA Dashboard* and *Apex Telemetry SCADA*). The active page rendered by browsers is lines **`440–764`** (*Smart Sorting Station*).

Active UI & JavaScript symbols (lines `440–764`):
- **System Controls**: Displays `#ui-state`, `#ui-mode`, Auto/Manual radio buttons (`setMode`), and buttons emitting `btn_start`, `btn_stop`, `btn_estop`, `btn_reset`.
- **Parameter Tuning**: Range sliders calling `updateSetting(key, value)` for `entry_speed`, `exit_speed`, `s1_delay`, `s2_delay`, and `sorter_duration`.
- **Live Belt Visualizers**: `#track-entry` / `#anim-entry` and `#track-exit` / `#anim-exit`.
  - `updateBeltAnimation(elementId, speedPercent, isRunning)` adjusts CSS `moveBelt` animation play state and duration (`100 / speedPercent` seconds).
  - `spawnProductBox(color, trackId, speedPercent)` spawns animated colored `.product-box` elements across the belt when `counts.blue`, `counts.green`, or `counts.waste` increases.
- **Production Efficiency**:
  - `calculateThroughput()` computes `(globalTotal / globalUptime) * multiplier` (`60` for Per Minute, `3600` for Per Hour).
  - `#cnt-blue`, `#cnt-green`, `#cnt-waste` counters and Chart.js doughnut chart (`pieChart`).
- **Factory Event Terminal**: Displays `#ui-msg` (`status_msg`) and colorizes `data.state.logs` inside `#terminal-log` by `[LEVEL]` (`INFO`, `ACTION`, `PROCESS`, `CRITICAL`, `STATE`).

---

### Other Repository Files
- [`requirements.txt`](file:///C:/Users/DSP/.gemini/antigravity/scratch/github_readmes/project-apex-scada/requirements.txt): Exact Python package pins (`Flask==3.0.0`, `Flask-SocketIO==5.3.6`, `pyModbusTCP==0.2.1`, `eventlet==0.33.3`).
- [`.gitignore`](file:///C:/Users/DSP/.gemini/antigravity/scratch/github_readmes/project-apex-scada/.gitignore): Standard Python, virtualenv, `.env`, and OS thumbnail exclusions.
- `Project_Apex_Full_Report.docx`: Binary Word document containing the full written project report.

---

## Getting Started

### Prerequisites
- **Python 3** (with `pip`)
- **Factory I/O** (or a compatible Modbus TCP/IP server simulator) with the **Sorting by Vision** scene

### Installation
```bash
pip install -r requirements.txt
```

### Configuration
`app.py` does not read environment variables or `.env` files; connection parameters are configured directly at the top of [`app.py`](file:///C:/Users/DSP/.gemini/antigravity/scratch/github_readmes/project-apex-scada/app.py#L13-L14):
1. In Factory I/O, set the driver to **Modbus TCP/IP Server** on port `502`, and map coils, discrete inputs, input registers, and holding registers to match the [Modbus Register & Coil Map](#2-complete-modbus-register--coil-map).
2. Update `SERVER_HOST` in `app.py` (currently `"172.16.87.165"`) to match the IP address of the machine running Factory I/O (e.g., `"127.0.0.1"` if running locally on the same machine).

### Running the Application
```bash
python app.py
```
Then open your browser to:
```text
http://localhost:5000
```
(The server binds to `0.0.0.0:5000`, so it is also reachable from other devices on the local network.)

---

## Testing & Verification

There are **no automated test suites** (`pytest`, `unittest`, etc.) in this repository. Verify the system manually:

1. **Syntax Check**:
   ```bash
   python -m py_compile app.py
   ```
2. **SCADA & HMI Smoke Test**:
   - Run `python app.py` and open `http://localhost:5000`.
   - Confirm the Web UI loads without console errors and receives `telemetry_update` events (`OFFLINE` / `STOPPED` state updates).
   - Click **System Start**, **System Stop**, **EMERGENCY STOP**, and **Reset Factory Logic** and verify the **Factory Event Terminal** logs each `[ACTION]` / `[CRITICAL]` event.
3. **End-to-End Factory I/O Verification**:
   - Start Factory I/O with Modbus TCP/IP Server active on `SERVER_HOST:502`.
   - Toggle physical panel buttons (`START`, `STOP`, `RESET`, `E-STOP`, `AUTO/MANUAL`) and confirm the Web UI state and radio buttons mirror the panel.
   - Run Blue, Green, and Waste parts past the Vision Sensor in `AUTO` mode and verify:
     - `CNT_BLUE_HR`, `CNT_GREEN_HR`, and `CNT_WASTE_HR` increment on both the Factory I/O displays and the Web UI counters/doughnut chart.
     - Sorter 1 (`S1_TURN` / `S1_BELT`) actuates for Blue (`1`) after `s1_delay`, and Sorter 2 (`S2_TURN` / `S2_BELT`) actuates for Green (`4`) after `s2_delay`.
     - Tripping E-Stop immediately halts conveyors and retracts all sorter coils.

---

## Developer Editing Guide

### 1. Add a New Sensor or Actuator (Modbus Coil / Register)
1. **Define the address constant** in [`app.py`](file:///C:/Users/DSP/.gemini/antigravity/scratch/github_readmes/project-apex-scada/app.py#L18-L36) (e.g., `S3_TURN = 7`).
2. **Read or write it inside `factory_io_loop()`** using `modbus_lock` (or `safe_write_coil` / `safe_write_raw_register` / `safe_write_speed_register`).
3. **Ensure safe shutdown**: If it is an actuator, add a reset/off write inside the `elif not system_state["running"] or system_state["estop_active"]:` block in `factory_io_loop()` so E-Stop and Stop always de-energize it.

### 2. Add a New Color / Sorting Lane
1. In `factory_io_loop()` inside `app.py`, locate the `if current_color != 0 and previous_color == 0:` block.
2. Add an `elif current_color == <ID>:` branch, update `sorted_count` (and `templates/index.html` counters/chart if you want a separate category), call `log_event(...)`, and spawn `threading.Thread(target=trigger_sorter, args=(...))`.
3. Add any new timing delay key to `system_settings` in `app.py` and add a matching `<input type="range">` slider in `templates/index.html` calling `updateSetting('<key>', this.value)`.

### 3. Add a New HMI Control or Telemetry Widget
1. **Always edit lines `440–764`** of [`templates/index.html`](file:///C:/Users/DSP/.gemini/antigravity/scratch/github_readmes/project-apex-scada/templates/index.html) (not the commented-out blocks in lines `1–435`).
2. For a **UI-to-backend command**: emit a new Socket.IO event in JS (`socket.emit('my_event', payload)`) and add a matching `@socketio.on('my_event')` handler in `app.py`.
3. For a **backend-to-UI telemetry field**: add the field to `system_state` (or the `telemetry_update` payload in `factory_io_loop()`), then read it inside `socket.on('telemetry_update', function(data) { ... })` in `templates/index.html`.

### Common Gotchas & Quirks to Know
- **Commented-out legacy HTML in `templates/index.html`**: Lines `1–435` are wrapped in `<!-- ... -->`. Searching for an element ID without checking line numbers may land you in the dead code.
- **Physical `SWITCH_AUTO` overrides Web UI mode only on change**: In `factory_io_loop()`, mode is updated when `curr_auto != prev_panel["auto"]`. If `BTN_START`..`SWITCH_AUTO` are read, toggling the physical switch will overwrite a Web UI mode change.
- **E-Stop clear behavior**: In the Web UI (`handle_reset`), clicking **Reset Factory Logic** clears `estop_active` *and* resets counters/uptime. On the physical panel, clearing the NC `BTN_ESTOP` clears `estop_active`, while `BTN_RESET` resets counters/uptime.
- **Hardcoded `SERVER_HOST`**: If Factory I/O fails to connect, check `SERVER_HOST = "172.16.87.165"` in `app.py`—it is not localhost by default.
- **`MANUAL` mode**: When `system_state["mode"] == "MANUAL"`, `factory_io_loop()` still updates `uptime`, panel lights, and counters while `running` is `True`, but skips writing conveyor speeds and reading `VISION_SENSOR`.

---

## Output & Screenshots

### Project Apex — Digital Twin SCADA Web HMI
Real-time Flask + Socket.IO Web HMI with conveyor visualizers, parameter tuning sliders, and factory event terminal.

![Project Apex — Digital Twin SCADA Web HMI](screenshots/output.png)
