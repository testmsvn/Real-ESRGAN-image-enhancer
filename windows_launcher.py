"""Start the bundled Streamlit app and open it in the default browser."""

from __future__ import annotations

import os
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from streamlit.web import cli as stcli


HOST = "127.0.0.1"
PORT = 8501
URL = f"http://{HOST}:{PORT}"


def _open_browser_when_ready() -> None:
    health_url = f"{URL}/_stcore/health"
    for _ in range(90):
        try:
            with urllib.request.urlopen(health_url, timeout=1):
                webbrowser.open(URL)
                return
        except (OSError, urllib.error.URLError):
            time.sleep(1)


def main() -> None:
    if getattr(sys, "frozen", False):
        bundle_dir = Path(sys._MEIPASS)
        app_script = bundle_dir / "app.py"
        os.environ.setdefault("STREAMLIT_CONFIG_DIR", str(bundle_dir / ".streamlit"))
        os.chdir(Path(sys.executable).resolve().parent)
    else:
        bundle_dir = Path(__file__).resolve().parent
        app_script = bundle_dir / "app.py"

    os.environ.setdefault("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
    threading.Thread(target=_open_browser_when_ready, daemon=True).start()
    sys.argv = [
        "streamlit",
        "run",
        str(app_script),
        "--server.address=127.0.0.1",
        "--server.port=8501",
        "--server.portFallback=false",
        "--server.headless=true",
    ]
    raise SystemExit(stcli.main())


if __name__ == "__main__":
    main()
