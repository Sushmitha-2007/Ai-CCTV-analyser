"""
IQ_AI - VS Code One-Click Runner
Run this file directly in VS Code (click the Play button or press F5)
to launch the Streamlit dashboard and automatically open it in your web browser.
"""

import sys
import os
import subprocess
import webbrowser
import threading
import time

def open_browser(url="http://localhost:8501"):
    time.sleep(1.8)
    print(f"\n[IQ_AI] Opening surveillance dashboard in your browser: {url} ...")
    webbrowser.open(url)

def main():
    app_dir = os.path.dirname(os.path.abspath(__file__))
    app_file = os.path.join(app_dir, "app.py")
    
    print("=" * 70)
    print("      🛡️ IQ_AI - SURVEILLANCE & FORENSIC INVESTIGATION PLATFORM")
    print("=" * 70)
    print(f"[IQ_AI] Target App: {app_file}")
    print("[IQ_AI] Starting Streamlit server...")

    # Spawn thread to open web browser
    threading.Thread(target=open_browser, daemon=True).start()

    # Launch Streamlit with automatic browser opening enabled
    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        app_file,
        "--server.headless=false",
        "--browser.gatherUsageStats=false",
        "--server.port=8501"
    ]
    try:
        subprocess.run(cmd, cwd=app_dir)
    except KeyboardInterrupt:
        print("\n[IQ_AI] Server stopped by user.")

if __name__ == "__main__":
    main()
