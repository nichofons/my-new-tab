"""Run the server:  python -m server   (add --reload while developing)."""

import argparse
import logging
import logging.handlers
import sys

import uvicorn

from .config import DATA_DIR, HOST, PORT, load_config


def setup_logging() -> None:
    fmt = "%(asctime)s %(levelname)s %(name)s: %(message)s"
    if sys.stderr is None:
        # Started hidden with pythonw.exe (autostart): there is no console, so log to a file.
        DATA_DIR.mkdir(exist_ok=True)
        handler: logging.Handler = logging.handlers.RotatingFileHandler(
            DATA_DIR / "server.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    else:
        handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(fmt))
    logging.basicConfig(level=logging.INFO, handlers=[handler])


def main() -> None:
    parser = argparse.ArgumentParser(description="My New Tab local server")
    parser.add_argument("--reload", action="store_true", help="restart on code changes (development)")
    args = parser.parse_args()
    setup_logging()
    # Bound to 127.0.0.1 only, unless "lan" is enabled in config.json: then other devices can reach it,
    # but only with a client token (server/clients.py).
    lan = load_config().lan
    uvicorn.run("server.app:app", host=lan.bind if lan.enabled else HOST, port=PORT, reload=args.reload,
                reload_dirs=["server"] if args.reload else None,
                log_config=None,  # use the logging set up above
                # Open event streams (/api/events) would otherwise hold up Ctrl+C and reloads.
                timeout_graceful_shutdown=2)


if __name__ == "__main__":
    main()
