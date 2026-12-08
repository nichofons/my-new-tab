"""The OBS watcher against a fake OBS WebSocket server speaking protocol v5."""

import asyncio
import json
import sqlite3

import pytest
from websockets.asyncio.server import serve

from server.config import ObsConfig, PrivacyConfig
from server.obs import ObsWatcher, auth_string, is_live
from server.privacy import PrivacyState

PASSWORD = "hunter2"
SALT, CHALLENGE = "c2FsdA==", "Y2hhbGxlbmdl"


class FakeObs:
    """Minimal OBS: asks for auth, answers status requests, and can push state events."""

    def __init__(self, streaming=False, require_auth=True):
        self.streaming = streaming
        self.require_auth = require_auth
        self.clients = []
        self.identified = asyncio.Event()

    async def handler(self, ws):
        hello = {"obsWebSocketVersion": "5.5.0", "rpcVersion": 1}
        if self.require_auth:
            hello["authentication"] = {"challenge": CHALLENGE, "salt": SALT}
        await ws.send(json.dumps({"op": 0, "d": hello}))
        identify = json.loads(await ws.recv())
        assert identify["op"] == 1 and identify["d"]["eventSubscriptions"] == 1 << 6
        if self.require_auth and identify["d"].get("authentication") != auth_string(PASSWORD, SALT, CHALLENGE):
            await ws.close(4009, "Authentication failed.")
            return
        await ws.send(json.dumps({"op": 2, "d": {"negotiatedRpcVersion": 1}}))
        self.clients.append(ws)
        self.identified.set()
        async for raw in ws:
            req = json.loads(raw)["d"]
            active = self.streaming if req["requestType"] == "GetStreamStatus" else False
            await ws.send(json.dumps({"op": 7, "d": {
                "requestType": req["requestType"], "requestId": req["requestId"],
                "requestStatus": {"result": True, "code": 100},
                "responseData": {"outputActive": active}}}))

    async def stream_event(self, state: str, active: bool):
        for ws in self.clients:
            await ws.send(json.dumps({"op": 5, "d": {
                "eventType": "StreamStateChanged", "eventIntent": 64,
                "eventData": {"outputActive": active, "outputState": state}}}))


async def wait_for(cond, timeout=3.0):
    async def poll():
        while not cond():
            await asyncio.sleep(0.02)
    await asyncio.wait_for(poll(), timeout)


@pytest.fixture
def state():
    return PrivacyState(sqlite3.connect(":memory:"), PrivacyConfig())


async def start(fake, state, password=PASSWORD):
    server = await serve(fake.handler, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    watcher = asyncio.create_task(ObsWatcher(state, ObsConfig(port=port), password).run())
    return server, watcher


async def stop(server, watcher):
    watcher.cancel()
    server.close()
    await server.wait_closed()


def test_auth_string_matches_obs_docs_algorithm():
    import base64, hashlib
    secret = base64.b64encode(hashlib.sha256(b"pw" + b"salt").digest())
    expected = base64.b64encode(hashlib.sha256(secret + b"chal").digest()).decode()
    assert auth_string("pw", "salt", "chal") == expected


def test_is_live_counts_starting_and_stopping():
    assert is_live({"outputState": "OBS_WEBSOCKET_OUTPUT_STARTING", "outputActive": False})
    assert is_live({"outputState": "OBS_WEBSOCKET_OUTPUT_STARTED", "outputActive": True})
    assert is_live({"outputState": "OBS_WEBSOCKET_OUTPUT_STOPPING", "outputActive": True})
    assert not is_live({"outputState": "OBS_WEBSOCKET_OUTPUT_STOPPED", "outputActive": False})


async def test_follows_stream_start_and_stop(state):
    fake = FakeObs()
    server, watcher = await start(fake, state)
    try:
        await wait_for(lambda: state.obs_connected and state.outputs["streaming"] is False)
        assert not state.active

        await fake.stream_event("OBS_WEBSOCKET_OUTPUT_STARTING", False)
        await wait_for(lambda: state.active)
        assert state.info().reason == "obs-live"

        await fake.stream_event("OBS_WEBSOCKET_OUTPUT_STOPPED", False)
        await wait_for(lambda: not state.active)
    finally:
        await stop(server, watcher)


async def test_already_live_when_connecting(state):
    server, watcher = await start(FakeObs(streaming=True), state)
    try:
        await wait_for(lambda: state.active)
    finally:
        await stop(server, watcher)


async def test_obs_closing_mid_stream_stays_private(state):
    fake = FakeObs(streaming=True)
    server, watcher = await start(fake, state)
    try:
        await wait_for(lambda: state.active and state.obs_connected)
        for ws in fake.clients:
            await ws.close()
        await wait_for(lambda: not state.obs_connected)
        assert state.active and state.info().reason == "obs-unconfirmed"
    finally:
        await stop(server, watcher)


async def test_wrong_password_is_reported(state):
    server, watcher = await start(FakeObs(), state, password="wrong")
    try:
        await wait_for(lambda: state.obs_error is not None)
        assert "password" in state.obs_error and not state.obs_connected
    finally:
        await stop(server, watcher)


async def test_missing_password_is_reported(state):
    server, watcher = await start(FakeObs(), state, password="")
    try:
        await wait_for(lambda: state.obs_error is not None)
        assert "OBS_WEBSOCKET_PASSWORD" in state.obs_error
    finally:
        await stop(server, watcher)


async def test_obs_not_running(state):
    # Nothing listening on this port.
    watcher = asyncio.create_task(ObsWatcher(state, ObsConfig(port=1), PASSWORD).run())
    try:
        await wait_for(lambda: state.obs_error is not None, timeout=8)
        assert "isn't running" in state.obs_error
    finally:
        watcher.cancel()


async def test_no_auth_needed(state):
    server, watcher = await start(FakeObs(require_auth=False), state, password="")
    try:
        await wait_for(lambda: state.obs_connected)
    finally:
        await stop(server, watcher)
