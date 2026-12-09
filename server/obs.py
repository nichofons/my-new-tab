"""Watches OBS Studio over its built-in WebSocket server (protocol v5) and feeds PrivacyState.

OBS 28+ ships the server; turn it on under Tools → WebSocket Server Settings. Protocol reference:
https://github.com/obsproject/obs-websocket/blob/master/docs/generated/protocol.md

Flow: Hello (op 0) → Identify (op 1, with auth if OBS asks) → Identified (op 2) → ask for the current
stream/record/virtual-camera status (op 6/7) → listen for *StateChanged events (op 5).
Reconnects forever with backoff, so OBS can be started, closed and restarted at any time.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import json
import logging
import os
from typing import Optional

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidHandshake

from .config import ObsConfig, ObsTrigger
from .privacy import PrivacyState

log = logging.getLogger(__name__)

OP_HELLO, OP_IDENTIFY, OP_IDENTIFIED, OP_EVENT, OP_REQUEST, OP_RESPONSE = 0, 1, 2, 5, 6, 7
EVENTS_OUTPUTS = 1 << 6  # subscribe to output events only (stream, record, virtual cam, ...)

STATUS_REQUESTS: dict[str, ObsTrigger] = {
    "GetStreamStatus": "streaming",
    "GetRecordStatus": "recording",
    "GetVirtualCamStatus": "virtualcam",
}
STATE_EVENTS: dict[str, ObsTrigger] = {
    "StreamStateChanged": "streaming",
    "RecordStateChanged": "recording",
    "VirtualcamStateChanged": "virtualcam",
}

# Close codes OBS uses when it refuses us (protocol docs, WebSocketCloseCode).
CLOSE_AUTH_FAILED = 4009
CLOSE_UNSUPPORTED_RPC = 4010


def auth_string(password: str, salt: str, challenge: str) -> str:
    """OBS's challenge-response: base64(sha256(base64(sha256(password + salt)) + challenge))."""
    secret = base64.b64encode(hashlib.sha256((password + salt).encode()).digest()).decode()
    return base64.b64encode(hashlib.sha256((secret + challenge).encode()).digest()).decode()


def is_live(event_data: dict) -> bool:
    """Treat an output as live from the moment it starts *starting*, so the first frames are safe."""
    state = event_data.get("outputState", "")
    if state == "OBS_WEBSOCKET_OUTPUT_STARTING":
        return True
    if state == "OBS_WEBSOCKET_OUTPUT_STOPPED":
        return False
    return bool(event_data.get("outputActive"))  # STARTED, STOPPING, PAUSED, RECONNECTING, ...


class AuthError(Exception):
    pass


class ObsWatcher:
    def __init__(self, state: PrivacyState, config: ObsConfig, password: str):
        self.state = state
        self.config = config
        self.password = password
        self.uri = f"ws://{config.host}:{config.port}"
        self._last_status: tuple[bool, Optional[str]] | None = None

    def _report(self, connected: bool, error: Optional[str] = None) -> None:
        # Only tell PrivacyState (and so every open tab) when something actually changed.
        if self._last_status != (connected, error):
            self._last_status = (connected, error)
            self.state.set_obs_connection(connected, error)

    async def run(self) -> None:
        """Connect, watch, reconnect. Runs until cancelled."""
        delay = 2.0
        while True:
            try:
                await self._session()
                delay = 2.0  # clean disconnect (OBS closed): retry soon
                self._report(False, "OBS closed the connection")
            except asyncio.CancelledError:
                raise
            except AuthError as exc:
                self._report(False, str(exc))
                delay = 60.0  # a wrong password won't fix itself quickly
            except (OSError, TimeoutError, InvalidHandshake):
                self._report(False, "OBS isn't running, or its WebSocket server is turned off")
            except ConnectionClosed as exc:
                self._report(False, self._close_reason(exc))
            except Exception as exc:  # never let the watcher die
                log.exception("OBS watcher error")
                self._report(False, f"Unexpected error: {exc}")
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30.0)

    def _close_reason(self, exc: ConnectionClosed) -> str:
        code = exc.rcvd.code if exc.rcvd else None
        if code == CLOSE_AUTH_FAILED:
            return "OBS rejected the password: check OBS_WEBSOCKET_PASSWORD in .env"
        if code == CLOSE_UNSUPPORTED_RPC:
            return "This OBS version's WebSocket protocol isn't supported (needs OBS 28 or newer)"
        return "Lost the connection to OBS"

    async def _session(self) -> None:
        async with connect(self.uri, open_timeout=5, max_size=2**22) as ws:
            hello = json.loads(await asyncio.wait_for(ws.recv(), 5))
            if hello.get("op") != OP_HELLO:
                raise ConnectionError("unexpected first message from OBS")
            identify: dict = {"rpcVersion": 1, "eventSubscriptions": EVENTS_OUTPUTS}
            auth = hello["d"].get("authentication")
            if auth:
                if not self.password:
                    raise AuthError("OBS needs a password: set OBS_WEBSOCKET_PASSWORD in .env")
                identify["authentication"] = auth_string(self.password, auth["salt"], auth["challenge"])
            await ws.send(json.dumps({"op": OP_IDENTIFY, "d": identify}))

            try:
                identified = json.loads(await asyncio.wait_for(ws.recv(), 5))
            except ConnectionClosed as exc:
                if exc.rcvd and exc.rcvd.code == CLOSE_AUTH_FAILED:
                    raise AuthError(self._close_reason(exc)) from exc
                raise
            if identified.get("op") != OP_IDENTIFIED:
                raise ConnectionError("OBS didn't accept the identify message")

            log.info("connected to OBS at %s", self.uri)
            self._report(True)
            for request_type in STATUS_REQUESTS:
                await ws.send(json.dumps({"op": OP_REQUEST, "d": {
                    "requestType": request_type, "requestId": request_type}}))

            async for raw in ws:
                self._handle(json.loads(raw))

    def _handle(self, msg: dict) -> None:
        op, d = msg.get("op"), msg.get("d", {})
        if op == OP_RESPONSE and d.get("requestType") in STATUS_REQUESTS:
            if d.get("requestStatus", {}).get("result"):
                output = STATUS_REQUESTS[d["requestType"]]
                self.state.set_output(output, bool(d.get("responseData", {}).get("outputActive")))
        elif op == OP_EVENT and d.get("eventType") in STATE_EVENTS:
            output = STATE_EVENTS[d["eventType"]]
            live = is_live(d.get("eventData", {}))
            log.info("OBS %s → %s", output, "live" if live else "stopped")
            self.state.set_output(output, live)


def start_watcher(state: PrivacyState, config: ObsConfig, password: str) -> Optional[asyncio.Task]:
    """Start watching OBS, if it's enabled. Tests turn it off with NEWTAB_OBS=off."""
    if not config.enabled or os.environ.get("NEWTAB_OBS") == "off":
        return None
    return asyncio.create_task(ObsWatcher(state, config, password).run())


async def stop_watcher(task: Optional[asyncio.Task]) -> None:
    if task:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
