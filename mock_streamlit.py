import time
import sys
import random

def main():
    print("  Welcome to Streamlit!", flush=True)
    time.sleep(0.5)
    print("  You can now view your Streamlit app in your browser.", flush=True)
    print("  Local URL: http://localhost:8501", flush=True)
    print("  Network URL: http://192.168.1.100:8501", flush=True)
    print("", flush=True)
    
    users = ["user_alpha", "user_beta", "user_gamma", "admin_user"]
    
    while True:
        time.sleep(random.uniform(3.0, 7.0))
        user = random.choice(users)
        action = random.choice([
            "Opened dashboard", 
            "Selected dropdown option: 'Daily Summary'", 
            "Clicked 'Refresh Data' button",
            "Exported table to CSV",
            "Adjusted threshold slider to 75%"
        ])
        
        current_time = time.strftime("%H:%M:%S")
        print(f"[{current_time}] [Streamlit Session] {user} : {action}", flush=True)
        
        if random.random() < 0.15:
            # Simulate compilation or reloading
            print(f"[{current_time}] [Streamlit] Source code change detected. Reloading app components...", flush=True)
            time.sleep(1.2)
            print(f"[{current_time}] [Streamlit] App reloaded successfully in 0.8s.", flush=True)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStreamlit Server stopped.", flush=True)
        sys.exit(0)
