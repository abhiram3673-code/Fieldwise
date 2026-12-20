import webbrowser, threading, uvicorn
from pathlib import Path
import os

if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    from app import app

    url = "http://127.0.0.1:8000"
    print("Opening " + url + "   •   Ctrl+C to stop")
    threading.Timer(1, webbrowser.open, args=[url]).start()
    uvicorn.run(app, host="127.0.0.1", port=8000)
