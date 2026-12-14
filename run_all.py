import os
import subprocess
import time
import sys

# Each process is started directly so shutdown signals reach the actual service.
services = [
    ("Soft-PLC", [sys.executable, "plc/soft_plc.py"]),
    ("Bridge", [sys.executable, "middleware/bridge.py"]),
    ("Battery Agent", [sys.executable, "-m", "agents.battery_agent"]),
    ("Solar Agent", [sys.executable, "-m", "agents.solar_agent"]),
    ("MOSES Engine", [sys.executable, "-m", "brain.moses_engine"]),
    ("SCADA Dashboard", [sys.executable, "-m", "demo.dashboard"]),
]

processes = []

try:
    print("🔋 Starting Necro-SCADA Stack...\n")
    
    for name, cmd in services:
        print(f"🚀 Starting {name}...")
        p = subprocess.Popen(cmd, cwd=os.path.dirname(os.path.abspath(__file__)))
        processes.append((name, p))
        time.sleep(2 if name == "Soft-PLC" else 1)
        if p.poll() is not None:
            raise RuntimeError(f"{name} exited during startup with code {p.returncode}")

    print("\n✅ All systems are LIVE!")
    print("🌐 Check the 'Ports' tab in Codespace and open port 8000 (Dashboard).")
    print("🛑 Press Ctrl+C at any time to shut everything down.\n")

    # Keep the script alive and monitor the processes
    while True:
        time.sleep(1)
        # If any service crashes, alert the user
        for name, p in processes:
            if p.poll() is not None:
                print(f"⚠️  ERROR: {name} stopped unexpectedly!")
                raise SystemExit(1)

except KeyboardInterrupt:
    print("\n\n🛑 Shutting down Necro-SCADA...")
    print("✅ All services stopped cleanly.")
finally:
    for _, process in reversed(processes):
        if process.poll() is None:
            process.terminate()
    for _, process in reversed(processes):
        if process.poll() is None:
            process.wait(timeout=5)