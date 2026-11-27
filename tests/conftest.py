from __future__ import annotations

import json
import pathlib
import socket
import threading
import time
from typing import Any, Iterator

import pytest
import uvicorn

from stylin_mcp import server as server_module
from stylin_mcp.catalog import CatalogCache

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "weekly-drop.json"


@pytest.fixture
def drop() -> dict[str, Any]:
    """A real weekly-drop export (2026-W47), as the catalog URL serves it."""
    return json.loads(FIXTURE.read_text())


@pytest.fixture
def offline_catalog(drop: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the server's catalog at the fixture instead of the network."""
    monkeypatch.setattr(server_module, "_cache", CatalogCache("fixture://", fetch=lambda _: drop))


@pytest.fixture
def live_server(offline_catalog: None) -> Iterator[str]:
    """The real ASGI app under uvicorn on a free port; yields its base URL."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    config = uvicorn.Config(server_module.build_app(), host="127.0.0.1", port=port, log_level="warning")
    srv = uvicorn.Server(config)
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not srv.started:
        if time.monotonic() > deadline:
            raise RuntimeError("uvicorn did not start")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True
    thread.join(timeout=5)
