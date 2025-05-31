import subprocess
import time
import os

RELOAD_INTERVAL = int(os.getenv("RELOAD_INTERVAL", "10"))

while True:
    print("🔁 Запуск main.py")
    process = subprocess.Popen(["python", "main.py"])
    time.sleep(RELOAD_INTERVAL)
    print("♻️ Перезапуск main.py")
    process.terminate()
    process.wait()
