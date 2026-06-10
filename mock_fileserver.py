import time
import sys
import random

def main():
    print("Serving HTTP on 0.0.0.0 port 8080 (http://0.0.0.0:8080/) ...", flush=True)
    
    files = [
        "/index.html", "/static/css/style.css", "/static/js/main.js", 
        "/images/logo.png", "/downloads/report.pdf", "/api/data.json",
        "/favicon.ico", "/images/background.jpg", "/assets/vendor.js"
    ]
    
    while True:
        time.sleep(random.uniform(2.0, 5.0))
        requested_file = random.choice(files)
        ip = "127.0.0.1" if random.random() < 0.7 else f"10.0.0.{random.randint(2, 50)}"
        status = 200 if random.random() < 0.95 else random.choice([404, 304])
        size = random.randint(1024, 10485760) # 1KB to 10MB
        
        # Standard HTTP log format
        # 127.0.0.1 - - [09/Jun/2026 13:51:24] "GET /index.html HTTP/1.1" 200 -
        current_time = time.strftime("%d/%b/%Y %H:%M:%S")
        print(f"{ip} - - [{current_time}] \"GET {requested_file} HTTP/1.1\" {status} {size if status == 200 else '-'}", flush=True)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopping HTTP File Server...", flush=True)
        sys.exit(0)
