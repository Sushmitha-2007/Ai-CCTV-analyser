"""
=============================================================================
  IQ_AI — Enterprise AI Surveillance Command Center Launcher
  Starts BOTH:
    1. FastAPI + WebSocket AI Backend  (http://127.0.0.1:8000)
    2. React + Tailwind Frontend       (http://localhost:5173)
  And automatically opens the Command Center in your default web browser.
=============================================================================
"""

import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser


def wait_and_open_browser(url="http://localhost:5173"):
    for _ in range(30):
        try:
            with urllib.request.urlopen(url, timeout=1) as resp:
                if resp.status < 500:
                    break
        except Exception:
            time.sleep(0.8)
    print(f"\n[IQ_AI] Opening Command Center in browser: {url}")
    webbrowser.open(url)


def ensure_env_file(root_dir: str):
    env_path = os.path.join(root_dir, ".env")
    env_example = os.path.join(root_dir, ".env.example")
    if not os.path.exists(env_path) and os.path.exists(env_example):
        shutil.copyfile(env_example, env_path)
        print("[IQ_AI] Created default .env from .env.example")


def main():
    root_dir = os.path.dirname(os.path.abspath(__file__))
    ensure_env_file(root_dir)
    frontend_dir = os.path.join(root_dir, "frontend")
    dist_index = os.path.join(frontend_dir, "dist", "index.html")
    node_modules = os.path.join(frontend_dir, "node_modules")
    npm_exe = shutil.which("npm.cmd") or shutil.which("npm")

    # Auto-install frontend packages once if Node/npm is present and node_modules missing
    if npm_exe and not os.path.exists(node_modules) and not os.path.exists(dist_index):
        print("[IQ_AI] Installing frontend packages (first run)...")
        subprocess.run([npm_exe, "install"], cwd=frontend_dir, shell=(os.name == "nt"), check=False)

    use_vite_dev = bool(npm_exe and os.path.exists(node_modules))
    ui_url = "http://localhost:5173" if use_vite_dev else "http://127.0.0.1:8000"

    print("\n" + "=" * 72)
    print("   EYE Q AI — ENTERPRISE AI SURVEILLANCE COMMAND CENTER (v2.0)")
    print("=" * 72)
    print(f"   Project Root : {root_dir}")
    print("   Backend API  : http://127.0.0.1:8000/docs")
    print(f"   Frontend UI  : {ui_url}" + (" (Vite Dev)" if use_vite_dev else " (Built-in Production UI)"))
    print("=" * 72 + "\n")

    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.api:app", "--host", "0.0.0.0", "--port", "8000"],
        cwd=root_dir,
    )

    frontend_proc = None
    if use_vite_dev:
        frontend_proc = subprocess.Popen(
            [npm_exe, "run", "dev", "--", "--port", "5173"],
            cwd=frontend_dir,
            shell=(os.name == "nt"),
        )

    threading.Thread(target=wait_and_open_browser, args=(ui_url,), daemon=True).start()

    try:
        while True:
            if backend_proc.poll() is not None:
                print("[IQ_AI] Backend process exited.")
                break
            if frontend_proc and frontend_proc.poll() is not None:
                print("[IQ_AI] Frontend process exited.")
                break
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[IQ_AI] Shutting down servers...")
    finally:
        for proc in (frontend_proc, backend_proc):
            if proc and proc.poll() is None:
                proc.terminate()


if __name__ == "__main__":
    main()
