"""Desktop launcher entrypoint for Eikairon (starts Uvicorn and opens browser)."""

import threading
import time
import webbrowser

import uvicorn

from social_studio.app import app


def _open_browser_later(url: str, delay: float = 1.5) -> None:
    time.sleep(delay)
    webbrowser.open(url)


def main() -> None:
    host = "127.0.0.1"
    port = 8000
    url = f"http://{host}:{port}"
    threading.Thread(target=_open_browser_later, args=(url,), daemon=True).start()
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
