import time
import threading
from datetime import datetime
from flask import Flask, render_template
from flask_socketio import SocketIO
from pyModbusTCP.client import ModbusClient

app = Flask(__name__)
app.config['SECRET_KEY'] = 'scada_secret!'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# --- SERVER CONNECTION ---
SERVER_HOST = "172.16.87.165"
SERVER_PORT = 502
c = ModbusClient(host=SERVER_HOST, port=SERVER_PORT, auto_open=True)
modbus_lock = threading.Lock() 

# --- ADDRESS MAPPING ---
VISION_SENSOR = 0  
ENTRY_CONV_HR = 0  
EXIT_CONV_HR = 1
CNT_BLUE_HR = 2
CNT_GREEN_HR = 3
CNT_WASTE_HR = 4
S1_TURN = 3        
S1_BELT = 4        
S2_TURN = 5        
S2_BELT = 6        
BTN_START = 1
BTN_RESET = 2
BTN_STOP = 3       
BTN_ESTOP = 4      
SWITCH_AUTO = 5
LIGHT_START = 9
LIGHT_RESET = 10
LIGHT_STOP = 11

SPEED_SCALING_FACTOR = 10

# --- SYSTEM STATES & SETTINGS ---
system_state = {
    "running": False,
    "mode": "AUTO",       
    "estop_active": False,
    "status_msg": "System Offline",
    "uptime": 0.0,    # Tracks active running seconds
    "logs": []        # Stores terminal events
}

system_settings = {
    "entry_speed": 100,   
    "exit_speed": 100,    
    "s1_delay": 1.8,       
    "s2_delay": 3.6,       
    "sorter_duration": 2.0 
}

sorted_count = {"blue": 0, "green": 0, "waste": 0, "total": 0}

# --- LOGGING HELPER ---
def log_event(msg, level="INFO"):
    """Adds a timestamped event to the system log."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    entry = f"[{timestamp}] [{level}] {msg}"
    system_state["logs"].insert(0, entry) # Insert at top
    if len(system_state["logs"]) > 40:    # Keep memory clean
        system_state["logs"].pop()

log_event("SCADA Server Initialized", "SYSTEM")

# --- Conversion Logic ---
def safe_write_coil(address, state):
    with modbus_lock:
        if c.is_open: c.write_single_coil(address, state)

def safe_write_raw_register(address, value):
    with modbus_lock:
        if c.is_open: c.write_single_register(address, int(value))

def safe_write_speed_register(address, speed_percentage):
    modbus_value = int((speed_percentage / 100.0) * SPEED_SCALING_FACTOR)
    with modbus_lock:
        if c.is_open: c.write_single_register(address, modbus_value)

def trigger_sorter(turn_coil, belt_coil, travel_time):
    time.sleep(travel_time)
    safe_write_coil(turn_coil, True) 
    safe_write_coil(belt_coil, True) 
    time.sleep(system_settings["sorter_duration"]) 
    safe_write_coil(turn_coil, False) 
    safe_write_coil(belt_coil, False) 

# --- MAIN FACTORY LOGIC LOOP ---
def factory_io_loop():
    global system_state, sorted_count
    previous_color = 0
    prev_panel = {"start": False, "reset": False, "stop": True, "estop": True, "auto": True}
    
    while True:
        if not c.is_open: c.open()

        if c.is_open:
            # 1. READ PHYSICAL PANEL
            with modbus_lock:
                panel_inputs = c.read_discrete_inputs(BTN_START, 5) 
            
            if panel_inputs:
                curr_start, curr_reset, curr_stop, curr_estop, curr_auto = panel_inputs

                if curr_start and not prev_panel["start"] and not system_state["estop_active"]:
                    system_state["running"] = True
                    system_state["status_msg"] = "Running (Panel)"
                    log_event("System Started via Physical Panel", "ACTION")
                
                if not curr_stop and prev_panel["stop"]:
                    system_state["running"] = False
                    system_state["status_msg"] = "Stopped (Panel)"
                    log_event("System Stopped via Physical Panel", "ACTION")
                
                if not curr_estop and prev_panel["estop"]:
                    system_state["estop_active"] = True
                    system_state["running"] = False
                    system_state["status_msg"] = "E-STOP TRIPPED"
                    log_event("EMERGENCY STOP TRIPPED AT PANEL", "CRITICAL")
                
                if curr_estop and not prev_panel["estop"]:
                    system_state["estop_active"] = False
                    system_state["status_msg"] = "E-STOP Cleared"
                    log_event("Emergency Stop Cleared", "INFO")
                
                if curr_reset and not prev_panel["reset"]:
                    sorted_count = {"blue": 0, "green": 0, "waste": 0, "total": 0}
                    system_state["uptime"] = 0
                    system_state["status_msg"] = "Counters Reset"
                    log_event("Factory Counters & Uptime Reset", "ACTION")
                
                if curr_auto != prev_panel["auto"]:
                    system_state["mode"] = "AUTO" if curr_auto else "MANUAL"
                    log_event(f"Mode Switched to {system_state['mode']}", "STATE")

                prev_panel = {"start": curr_start, "reset": curr_reset, "stop": curr_stop, "estop": curr_estop, "auto": curr_auto}

            # 2. UPDATE PHYSICAL LIGHTS & COUNTERS
            safe_write_coil(LIGHT_START, system_state["running"])
            safe_write_coil(LIGHT_STOP, not system_state["running"])
            safe_write_coil(LIGHT_RESET, system_state["estop_active"])
            safe_write_raw_register(CNT_BLUE_HR, sorted_count["blue"])
            safe_write_raw_register(CNT_GREEN_HR, sorted_count["green"])
            safe_write_raw_register(CNT_WASTE_HR, sorted_count["waste"])

            # 3. RUN FACTORY LOGIC
            if system_state["running"] and not system_state["estop_active"]:
                system_state["uptime"] += 0.05 # Track active seconds
                
                if system_state["mode"] == "AUTO":
                    safe_write_speed_register(ENTRY_CONV_HR, system_settings["entry_speed"])
                    safe_write_speed_register(EXIT_CONV_HR, system_settings["exit_speed"])
                    
                    with modbus_lock:
                        sensor_data = c.read_input_registers(VISION_SENSOR, 1)
                    
                    if sensor_data:
                        current_color = sensor_data[0]
                        
                        if current_color != 0 and previous_color == 0:
                            sorted_count["total"] += 1
                            if current_color == 1: 
                                sorted_count["blue"] += 1
                                log_event("Blue Raw Part Sorted (Sorter 1)", "PROCESS")
                                threading.Thread(target=trigger_sorter, args=(S1_TURN, S1_BELT, system_settings["s1_delay"])).start()
                            elif current_color == 4: 
                                sorted_count["green"] += 1
                                log_event("Green Raw Part Sorted (Sorter 2)", "PROCESS")
                                threading.Thread(target=trigger_sorter, args=(S2_TURN, S2_BELT, system_settings["s2_delay"])).start()
                            else: 
                                sorted_count["waste"] += 1
                                log_event(f"Waste Part (ID:{current_color}) Passed Main Belt", "PROCESS")
                        
                        previous_color = current_color

            elif not system_state["running"] or system_state["estop_active"]:
                safe_write_speed_register(ENTRY_CONV_HR, 0)
                safe_write_speed_register(EXIT_CONV_HR, 0)
                safe_write_coil(S1_TURN, False)
                safe_write_coil(S1_BELT, False)
                safe_write_coil(S2_TURN, False)
                safe_write_coil(S2_BELT, False)

        # Broadcast telemetry
        socketio.emit('telemetry_update', {
            'state': system_state,
            'counts': sorted_count,
            'settings': system_settings
        })
        time.sleep(0.05) 

# --- WEB SOCKET LISTENERS ---
@app.route('/')
def index(): return render_template('index.html')

@socketio.on('btn_start')
def handle_start():
    if not system_state["estop_active"]:
        system_state["running"] = True
        log_event("System Started via Web UI", "ACTION")

@socketio.on('btn_stop')
def handle_stop():
    system_state["running"] = False
    log_event("System Stopped via Web UI", "ACTION")

@socketio.on('btn_estop')
def handle_estop():
    system_state["running"] = False
    system_state["estop_active"] = True
    log_event("EMERGENCY STOP TRIPPED AT WEB UI", "CRITICAL")

@socketio.on('btn_reset')
def handle_reset():
    global sorted_count
    sorted_count = {"blue": 0, "green": 0, "waste": 0, "total": 0}
    system_state["estop_active"] = False 
    system_state["uptime"] = 0
    log_event("E-Stop Cleared & Counters Reset via Web UI", "ACTION")

@socketio.on('set_mode')
def handle_mode(data):
    system_state["mode"] = data['mode']
    log_event(f"Mode Switched to {data['mode']} via Web UI", "STATE")

@socketio.on('update_setting')
def handle_setting(data):
    system_settings[data['key']] = float(data['value'])
    # Optional: log_event(f"Parameter {data['key']} updated to {data['value']}", "TUNE")

if __name__ == '__main__':
    threading.Thread(target=factory_io_loop, daemon=True).start()
    socketio.run(app, host='0.0.0.0', port=5000, debug=False)
