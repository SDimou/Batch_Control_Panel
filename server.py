import os
import sys
import json
import time
import asyncio
import threading
import subprocess
import shlex
from collections import deque
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import psutil

app = FastAPI(title="Batch Control Panel API")

# Configuration and state
CONFIG_FILE = "config.json"
services_config = []
services = {}
log_buffers = {}
websocket_clients = set()
main_loop = None

# Load config
def load_config():
    global services_config, services, log_buffers
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            services_config = data.get("services", [])
    except Exception as e:
        print(f"Error loading config.json: {e}")
        # Default fallback config
        services_config = [
            {"id": "websocket", "name": "Python WebSocket Server", "command": "python -u mock_websocket.py", "cwd": "."},
            {"id": "api", "name": "Python API (Uvicorn)", "command": "python -u mock_api.py", "cwd": "."},
            {"id": "fileserver", "name": "HTTP File Server", "command": "python -u mock_fileserver.py", "cwd": "."},
            {"id": "streamlit", "name": "Streamlit App", "command": "python -u mock_streamlit.py", "cwd": "."}
        ]

    for service in services_config:
        s_id = service["id"]
        services[s_id] = {
            "id": s_id,
            "name": service["name"],
            "command": service["command"],
            "cwd": service.get("cwd", "."),
            "status": "stopped",  # stopped, starting, running, stopping
            "process": None,
            "pid": None,
            "start_time": None
        }
        # Keep the last 1000 lines of logs in memory
        log_buffers[s_id] = deque(maxlen=1000)

load_config()

# Helper to send message to all WebSocket clients
async def broadcast_message(message: dict):
    if not websocket_clients:
        return
    
    # Create copy of set to avoid modification during iteration
    clients = list(websocket_clients)
    message_str = json.dumps(message)
    
    for client in clients:
        try:
            await client.send_text(message_str)
        except Exception:
            websocket_clients.discard(client)

# Thread-safe broadcast wrapper
def broadcast_from_thread(message: dict):
    if main_loop and main_loop.is_running():
        asyncio.run_coroutine_threadsafe(broadcast_message(message), main_loop)

# Log reader thread function
def stream_reader(service_id, stream, stream_type):
    """Reads lines from stdout/stderr and broadcasts/buffers them."""
    # stream is opened in text mode, read line by line
    for line in iter(stream.readline, ''):
        if not line:
            break
        
        line_stripped = line.rstrip('\r\n')
        log_entry = {
            "timestamp": time.time(),
            "text": line_stripped,
            "type": stream_type # "stdout" or "stderr"
        }
        
        # Append to buffer
        if service_id in log_buffers:
            log_buffers[service_id].append(log_entry)
            
        # Broadcast to connected sockets
        broadcast_from_thread({
            "type": "log",
            "service_id": service_id,
            "log": log_entry
        })
        
    stream.close()

# Process monitor thread
def monitor_process(service_id, process):
    """Waits for process exit and updates state."""
    exit_code = process.wait()
    
    # Check if the current registered process is the one that exited
    service = services.get(service_id)
    if service and service["process"] == process:
        service["status"] = "stopped"
        service["process"] = None
        service["pid"] = None
        service["start_time"] = None
        
        # Log the exit
        exit_log = {
            "timestamp": time.time(),
            "text": f"--- Process exited with code {exit_code} ---",
            "type": "system"
        }
        log_buffers[service_id].append(exit_log)
        
        # Broadcast status and exit log
        broadcast_from_thread({
            "type": "status",
            "service_id": service_id,
            "status": "stopped",
            "pid": None,
            "uptime": 0
        })
        broadcast_from_thread({
            "type": "log",
            "service_id": service_id,
            "log": exit_log
        })

# Kill process tree on Windows
def kill_process_tree(pid):
    try:
        # Use taskkill to cleanly terminate the process and all its children on Windows
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        print(f"Error executing taskkill: {e}")
        # Fallback to standard process terminate
        try:
            proc = psutil.Process(pid)
            for child in proc.children(recursive=True):
                child.kill()
            proc.kill()
        except Exception:
            pass

# API Endpoints
@app.get("/api/services")
def get_services():
    status_list = []
    for s_id, s in services.items():
        uptime = 0
        if s["start_time"] and s["status"] == "running":
            uptime = int(time.time() - s["start_time"])
            
        status_list.append({
            "id": s_id,
            "name": s["name"],
            "command": s["command"],
            "status": s["status"],
            "pid": s["pid"],
            "uptime": uptime
        })
    return {"services": status_list}

@app.post("/api/start/{service_id}")
def start_service(service_id: str):
    if service_id not in services:
        raise HTTPException(status_code=404, detail="Service not found")
        
    s = services[service_id]
    if s["status"] in ["running", "starting"]:
        return {"status": s["status"], "message": "Service is already active"}
        
    s["status"] = "starting"
    broadcast_from_thread({
        "type": "status",
        "service_id": service_id,
        "status": "starting"
    })
    
    # Run log notice
    start_log = {
        "timestamp": time.time(),
        "text": f"--- Launching process: {s['command']} ---",
        "type": "system"
    }
    log_buffers[service_id].append(start_log)
    broadcast_from_thread({"type": "log", "service_id": service_id, "log": start_log})

    try:
        # Resolve working directory
        cwd = s["cwd"]
        if cwd == ".":
            cwd = os.getcwd()
            
        # Parse command line. On Windows, passing string works perfectly, especially with shell=True.
        # However, to be able to kill subprocesses cleanly, shell=False with argument list is sometimes preferred.
        # But for batch commands or complex piping, shell=True is highly versatile. 
        # Since we use taskkill /T /F, shell=True is safe because it will kill the cmd shell AND the python process.
        process = subprocess.Popen(
            s["command"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            stdin=subprocess.PIPE, # Open stdin to avoid process block on read
            shell=True,
            cwd=cwd,
            text=True,
            bufsize=1, # Line buffered
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0
        )
        
        s["process"] = process
        s["pid"] = process.pid
        s["status"] = "running"
        s["start_time"] = time.time()
        
        # Start stdout/stderr reading threads
        t_stdout = threading.Thread(target=stream_reader, args=(service_id, process.stdout, "stdout"), daemon=True)
        t_stderr = threading.Thread(target=stream_reader, args=(service_id, process.stderr, "stderr"), daemon=True)
        t_stdout.start()
        t_stderr.start()
        
        # Start monitoring thread
        t_monitor = threading.Thread(target=monitor_process, args=(service_id, process), daemon=True)
        t_monitor.start()
        
        broadcast_from_thread({
            "type": "status",
            "service_id": service_id,
            "status": "running",
            "pid": process.pid,
            "uptime": 0
        })
        
        return {"status": "success", "pid": process.pid}
        
    except Exception as e:
        s["status"] = "stopped"
        s["process"] = None
        s["pid"] = None
        s["start_time"] = None
        
        error_log = {
            "timestamp": time.time(),
            "text": f"--- Failed to start process: {str(e)} ---",
            "type": "system"
        }
        log_buffers[service_id].append(error_log)
        broadcast_from_thread({"type": "log", "service_id": service_id, "log": error_log})
        
        broadcast_from_thread({
            "type": "status",
            "service_id": service_id,
            "status": "stopped"
        })
        
        raise HTTPException(status_code=500, detail=f"Failed to start: {str(e)}")

@app.post("/api/stop/{service_id}")
def stop_service(service_id: str):
    if service_id not in services:
        raise HTTPException(status_code=404, detail="Service not found")
        
    s = services[service_id]
    if s["status"] in ["stopped", "stopping"]:
        return {"status": s["status"], "message": "Service is already stopped"}
        
    s["status"] = "stopping"
    broadcast_from_thread({
        "type": "status",
        "service_id": service_id,
        "status": "stopping"
    })
    
    stop_log = {
        "timestamp": time.time(),
        "text": f"--- Stopping process (PID: {s['pid']}) ---",
        "type": "system"
    }
    log_buffers[service_id].append(stop_log)
    broadcast_from_thread({"type": "log", "service_id": service_id, "log": stop_log})

    try:
        pid = s["pid"]
        if pid:
            kill_process_tree(pid)
        return {"status": "stopping"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to stop: {str(e)}")

@app.get("/api/logs/{service_id}")
def get_logs(service_id: str):
    if service_id not in log_buffers:
        raise HTTPException(status_code=404, detail="Service not found")
    return {"logs": list(log_buffers[service_id])}

@app.post("/api/clear_logs/{service_id}")
def clear_logs(service_id: str):
    if service_id not in log_buffers:
        raise HTTPException(status_code=404, detail="Service not found")
    log_buffers[service_id].clear()
    return {"status": "success"}

# WebSocket handler for real-time dashboard updates
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    websocket_clients.add(websocket)
    
    try:
        # Send initial status of all services
        initial_status = []
        for s_id, s in services.items():
            uptime = 0
            if s["start_time"] and s["status"] == "running":
                uptime = int(time.time() - s["start_time"])
            initial_status.append({
                "id": s_id,
                "name": s["name"],
                "status": s["status"],
                "pid": s["pid"],
                "uptime": uptime
            })
            
        await websocket.send_json({
            "type": "init",
            "services": initial_status
        })
        
        # Keep websocket active
        while True:
            # Receive messages (can be used for ping-pong or actions if needed)
            data = await websocket.receive_text()
            # Simple heartbeat echo
            if data == "ping":
                await websocket.send_text("pong")
                
    except WebSocketDisconnect:
        websocket_clients.discard(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        websocket_clients.discard(websocket)

# Background task to stream metrics (CPU/RAM/Uptime) every 2 seconds
async def metrics_tracker():
    while True:
        await asyncio.sleep(2.0)
        for s_id, s in services.items():
            if s["status"] == "running" and s["pid"]:
                try:
                    pid = s["pid"]
                    proc = psutil.Process(pid)
                    
                    # Accumulate resources of process and all its children
                    cpu_percent = proc.cpu_percent()
                    memory_rss = proc.memory_info().rss
                    
                    for child in proc.children(recursive=True):
                        try:
                            cpu_percent += child.cpu_percent()
                            memory_rss += child.memory_info().rss
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            pass
                            
                    cpu_percent = round(cpu_percent, 1)
                    memory_mb = round(memory_rss / (1024 * 1024), 1)
                    uptime = int(time.time() - s["start_time"])
                    
                    await broadcast_message({
                        "type": "metrics",
                        "service_id": s_id,
                        "metrics": {
                            "cpu": cpu_percent,
                            "memory": memory_mb,
                            "uptime": uptime
                        }
                    })
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    # Process might have just terminated or is inaccessible
                    pass
                except Exception as e:
                    print(f"Error gathering metrics for {s_id}: {e}")

# Start the metrics tracker and autostart services on startup
@app.on_event("startup")
async def startup_event():
    global main_loop
    main_loop = asyncio.get_running_loop()
    asyncio.create_task(metrics_tracker())
    
    # Autostart configured services
    for s_id, s in services.items():
        cfg_item = next((item for item in services_config if item.get("id") == s_id), {})
        if cfg_item.get("autostart", False):
            print(f"Autostarting service on boot: {s_id}")
            try:
                start_service(s_id)
            except Exception as e:
                print(f"Failed to autostart service {s_id}: {e}")

# Serve index.html at root
@app.get("/")
async def get_index():
    if os.path.exists("static/index.html"):
        return FileResponse("static/index.html")
    return {"message": "Server running. Please create static/index.html"}

# Mount the static directory
app.mount("/static", StaticFiles(directory="static"), name="static")

if __name__ == "__main__":
    import uvicorn
    # Make sure static directory exists
    os.makedirs("static", exist_ok=True)
    uvicorn.run(app, host="127.0.0.1", port=8050)
