import time
import sys
import random

def main():
    pid = 4052
    print(f"INFO:     Started server process [{pid}]", flush=True)
    time.sleep(0.5)
    print("INFO:     Waiting for application startup.", flush=True)
    time.sleep(0.8)
    print("INFO:     Application startup complete.", flush=True)
    print("INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)", flush=True)
    
    paths = ["/api/v1/users", "/api/v1/metrics", "/api/v1/health", "/api/v1/auth/login", "/api/v1/data"]
    methods = ["GET", "POST", "PUT", "DELETE"]
    statuses = [200, 200, 200, 201, 404, 500]
    
    while True:
        time.sleep(random.uniform(1.0, 3.0))
        method = random.choice(methods)
        path = random.choice(paths)
        status = random.choice(statuses)
        ip = f"192.168.1.{random.randint(2, 254)}"
        ms = round(random.uniform(5.0, 150.0), 1)
        
        # Log in standard Uvicorn style
        print(f"INFO:     {ip}:0 - \"{method} {path} HTTP/1.1\" {status} OK ({ms}ms)", flush=True)
        
        # Simulate occasional backend database query log or warning
        if status == 500:
            print(f"ERROR:    Database connection timeout while processing {path}!", file=sys.stderr, flush=True)
        elif random.random() < 0.1:
            print(f"WARNING:  Slow query detected on GET {path} (duration: {ms}ms)", flush=True)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nINFO:     Shutting down", flush=True)
        print("INFO:     Waiting for application shutdown.", flush=True)
        print("INFO:     Application shutdown complete.", flush=True)
        print("INFO:     Finished server process [4052]", flush=True)
        sys.exit(0)
