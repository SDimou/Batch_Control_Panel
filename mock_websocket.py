import time
import sys
import random

def main():
    print("Initializing Python WebSocket Server...", flush=True)
    time.sleep(1.0)
    print("WebSocket Server starting on ws://localhost:8765...", flush=True)
    time.sleep(0.5)
    print("Server successfully listening. Waiting for connections...", flush=True)
    
    clients = []
    
    while True:
        time.sleep(random.uniform(1.5, 4.0))
        event = random.choice(["connect", "disconnect", "message", "ping"])
        
        if event == "connect":
            client_id = f"127.0.0.1:{random.randint(50000, 65000)}"
            clients.append(client_id)
            print(f"[WS] Client connected: {client_id} (Total clients: {len(clients)})", flush=True)
        elif event == "disconnect" and clients:
            client_id = clients.pop(random.randint(0, len(clients)-1))
            print(f"[WS] Client disconnected: {client_id} (Total clients: {len(clients)})", flush=True)
        elif event == "message" and clients:
            client_id = random.choice(clients)
            action = random.choice(["subscribe", "publish", "query"])
            print(f"[WS] Received from {client_id}: {{'action': '{action}', 'payload': 'data_{random.randint(100,999)}'}}", flush=True)
            print(f"[WS] Broadcasted confirmation to {client_id}", flush=True)
        else:
            print(f"[WS] Sending heartbeat ping to {len(clients)} connected clients...", flush=True)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nWebSocket Server stopped by user.", flush=True)
        sys.exit(0)
