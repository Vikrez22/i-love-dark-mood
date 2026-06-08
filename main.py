import socket
import threading
import webbrowser
import time
import argparse
import uvicorn

try:
    from app.server import app
except ModuleNotFoundError as exc:
    missing = exc.name or "a required package"
    print(f"\nMissing dependency: {missing}")
    print("Install the project dependencies, then run the app again:\n")
    print("  python -m pip install -r requirements.txt")
    print("  python main.py\n")
    raise SystemExit(1) from exc


def is_port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def find_port(start: int = 7412, attempts: int = 5) -> int:
    for i in range(attempts):
        port = start + i
        if is_port_free(port):
            return port
    raise RuntimeError(f"No free port found in range {start}–{start + attempts - 1}")


def open_browser(port: int):
    time.sleep(1.2)
    webbrowser.open(f"http://127.0.0.1:{port}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="i ❤️ dark mood — PDF Dark Mode Converter")
    parser.add_argument("--port", type=int, default=7412)
    args = parser.parse_args()

    port = find_port(args.port)

    print(f"\n  i ❤️ dark mood  ✦  http://127.0.0.1:{port}\n") 
    
    threading.Thread(target=open_browser, args=(port,), daemon=True).start()

    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
