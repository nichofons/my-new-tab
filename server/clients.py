"""Other devices on your network (a tablet, another PC) reading new-tab's data.

Off unless config.json has "lan": {"enabled": true}. Each device is a client with its own token, made with
`python -m server.clients add NAME`. Requests that don't come from this PC must carry that token (?token= or
"Authorization: Bearer"), may only read, and only see the widgets the client was given. Privacy mode still
applies: the client's profile decides whether it never gets the on-stream view ("everyday", the default),
follows OBS ("auto"), or always gets it ("stream").

Clients live in data/clients.json (git-ignored), so tokens never end up in config.json.
"""

from __future__ import annotations

import argparse
import hmac
import json
import re
import secrets
from pathlib import Path
from typing import Optional

from fastapi import Request
from pydantic import BaseModel, Field

from .config import DATA_DIR
from .privacy import PROFILES, Profile

CLIENTS_FILE = DATA_DIR / "clients.json"


class Client(BaseModel):
    name: str
    token: str
    profile: Profile = "everyday"  # off-stream by default: a device by your desk isn't on camera
    widgets: list[str] = []  # the widgets this client may read; empty means all of them
    origins: list[str] = []  # browser pages allowed to call from script (CORS), e.g. http://192.168.1.20:3000


class ClientList(BaseModel):
    clients: list[Client] = Field(default_factory=list)


_cache: tuple[Path, float, ClientList] | None = None


def load(path: Path | None = None) -> ClientList:
    """The saved clients, re-read only when the file changes."""
    global _cache
    path = path or CLIENTS_FILE
    try:
        mtime = path.stat().st_mtime
    except FileNotFoundError:
        return ClientList()
    if _cache and _cache[0] == path and _cache[1] == mtime:
        return _cache[2]
    data = ClientList.model_validate_json(path.read_text(encoding="utf-8"))
    _cache = (path, mtime, data)
    return data


def save(data: ClientList, path: Path | None = None) -> None:
    path = path or CLIENTS_FILE
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(data.model_dump_json(indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def token_of(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.query_params.get("token", "")


def find(token: str, data: ClientList | None = None) -> Optional[Client]:
    if not token:
        return None
    for c in (data or load()).clients:
        if hmac.compare_digest(c.token.encode(), token.encode()):
            return c
    return None


def any_origin(origin: str, data: ClientList | None = None) -> bool:
    return any(origin in c.origins for c in (data or load()).clients)


# What a client may call: reading only. Writes (tasks, settings, layout, privacy override) stay on this PC.
# No event stream: each one holds a connection open, and a browser allows only 6 per server, so a few tiles
# that reload (switching Touch Portal pages) used them all up and stalled. Clients poll /api/privacy instead.
_READ = [
    re.compile(r"^/api/health$"),
    re.compile(r"^/api/client$"),
    re.compile(r"^/api/privacy$"),
    re.compile(r"^/api/widgets/(?P<widget>[a-z_]+)$"),
    re.compile(r"^/api/twitch/(avatar|thumb)/[^/]+$"),
    re.compile(r"^/api/youtube/(avatar|thumb)/[^/]+$"),
    re.compile(r"^/api/news/image/[^/]+$"),
]
# The tablet pages themselves (/tp/...): static files with no data in them, so they load without a token.
# The data they show comes from /api/client, which needs one.
PAGE = re.compile(r"^/tp(/[A-Za-z0-9_.-]+)*/?$")


def is_page(method: str, path: str) -> bool:
    return method in ("GET", "HEAD") and bool(PAGE.match(path)) and ".." not in path


_IMAGE_WIDGET = {"twitch": "twitch", "youtube": "youtube", "news": "news"}


def allowed(client: Client, method: str, path: str) -> bool:
    if method not in ("GET", "HEAD"):
        return False
    for rx in _READ:
        m = rx.match(path)
        if not m:
            continue
        widget = m.groupdict().get("widget") or _IMAGE_WIDGET.get(path.split("/")[2])
        return widget is None or client_can_read(client, widget)
    return False


def client_can_read(client: Client, widget: str) -> bool:
    return not client.widgets or widget in client.widgets


# ----- command line: python -m server.clients -----

def _main() -> None:
    p = argparse.ArgumentParser(prog="python -m server.clients", description="Devices allowed to read new-tab over your network")
    sub = p.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add", help="add a client (or replace its settings) and print its token")
    add.add_argument("name")
    add.add_argument("--profile", choices=PROFILES, default="everyday",
                     help="everyday (default, never hidden), stream (always hidden) or auto (follows OBS)")
    add.add_argument("--widget", action="append", default=[], help="a widget it may read; repeat; none means all")
    add.add_argument("--origin", action="append", default=[], help="a web page origin allowed to call it from script")
    add.add_argument("--new-token", action="store_true", help="replace an existing client's token")
    sub.add_parser("list", help="list clients (without tokens)")
    rm = sub.add_parser("remove", help="remove a client; its token stops working")
    rm.add_argument("name")
    tok = sub.add_parser("token", help="print a client's token")
    tok.add_argument("name")
    args = p.parse_args()

    data = load()
    by_name = {c.name: c for c in data.clients}
    if args.cmd == "add":
        old = by_name.get(args.name)
        token = old.token if old and not args.new_token else secrets.token_urlsafe(24)
        by_name[args.name] = Client(name=args.name, token=token, profile=args.profile,
                                    widgets=args.widget, origins=args.origin)
        save(ClientList(clients=list(by_name.values())))
        print(token)
    elif args.cmd == "list":
        for c in data.clients:
            print(f"{c.name}: profile={c.profile} widgets={','.join(c.widgets) or 'all'} origins={','.join(c.origins) or '-'}")
    elif args.cmd == "remove":
        if args.name not in by_name:
            raise SystemExit(f"no client named {args.name!r}")
        del by_name[args.name]
        save(ClientList(clients=list(by_name.values())))
    elif args.cmd == "token":
        if args.name not in by_name:
            raise SystemExit(f"no client named {args.name!r}")
        print(by_name[args.name].token)


if __name__ == "__main__":
    _main()
