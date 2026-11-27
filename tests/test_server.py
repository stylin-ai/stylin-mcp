"""End to end over real HTTP: the SDK client, and a raw handshake-era client.

Directory clients (ChatGPT, Claude, Grok...) don't all speak the newest MCP
revision, so the raw test pins an older protocolVersion and walks the classic
initialize -> tools/list -> tools/call sequence by hand.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from mcp import Client

EXPECTED_TOOLS = {"find_outfits", "get_weekly_drop", "get_outfit"}


def _pid(url: str) -> str:
    return parse_qs(urlsplit(url).query)["pid"][0]


@pytest.mark.anyio
async def test_sdk_client_lists_and_calls_tools(live_server: str) -> None:
    async with Client(f"{live_server}/chatgpt") as client:
        tools = (await client.list_tools()).tools
        assert {t.name for t in tools} == EXPECTED_TOOLS
        for tool in tools:
            assert tool.annotations is not None
            assert tool.annotations.read_only_hint is True
            assert tool.annotations.destructive_hint is False

        result = await client.call_tool("find_outfits", {"occasion": "office", "limit": 2})
        assert not result.is_error
        data = result.structured_content
        assert len(data["outfits"]) == 2
        outfit = data["outfits"][0]
        assert outfit["image_url"].startswith("https://")
        assert outfit["items"] and outfit["items"][0]["shop_url"].startswith("https://")
        assert _pid(outfit["stylin_app_url"]) == "mcp_chatgpt"
        assert _pid(data["stylin_app_url"]) == "mcp_chatgpt"


@pytest.mark.anyio
async def test_each_directory_path_is_attributed_separately(live_server: str) -> None:
    async with Client(f"{live_server}/claude") as client:
        drop = (await client.call_tool("get_weekly_drop", {"limit": 1})).structured_content
    assert _pid(drop["outfits"][0]["stylin_app_url"]) == "mcp_claude"

    async with Client(f"{live_server}/mcp") as client:
        one = (await client.call_tool("get_outfit", {"look_id": "2397"})).structured_content
    assert one["outfit"]["look_id"] == "look_2397"
    assert _pid(one["outfit"]["stylin_app_url"]) == "mcp_direct"


@pytest.mark.anyio
async def test_a_client_cannot_claim_a_source_by_header(live_server: str) -> None:
    async with httpx.AsyncClient() as http:
        body = await _raw_session(http, f"{live_server}/mcp", headers={"x-stylin-source": "grok"})
    assert _pid(body["outfits"][0]["stylin_app_url"]) == "mcp_direct"


@pytest.mark.anyio
async def test_unknown_look_is_a_clean_answer_not_an_error(live_server: str) -> None:
    async with Client(f"{live_server}/grok") as client:
        result = await client.call_tool("get_outfit", {"look_id": "look_1"})
    assert not result.is_error
    assert result.structured_content["outfit"] is None


@pytest.mark.anyio
@pytest.mark.parametrize("protocol_version", ["2025-06-18", "2025-11-25"])
async def test_handshake_era_client(live_server: str, protocol_version: str) -> None:
    async with httpx.AsyncClient() as http:
        body = await _raw_session(http, f"{live_server}/perplexity", protocol_version=protocol_version)
    assert body["outfits"] and _pid(body["outfits"][0]["stylin_app_url"]) == "mcp_perplexity"


async def _raw_session(
    http: httpx.AsyncClient,
    url: str,
    *,
    protocol_version: str = "2025-06-18",
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    base = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json", **(headers or {})}

    init = await http.post(
        url,
        headers=base,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": protocol_version,
                "capabilities": {},
                "clientInfo": {"name": "raw-test", "version": "0"},
            },
        },
    )
    assert init.status_code == 200, init.text
    assert init.json()["result"]["serverInfo"]["name"] == "stylin"

    with_version = {**base, "MCP-Protocol-Version": protocol_version}
    note = await http.post(url, headers=with_version, json={"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert note.status_code in (200, 202), note.text

    listed = await http.post(url, headers=with_version, json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert {t["name"] for t in listed.json()["result"]["tools"]} == EXPECTED_TOOLS

    called = await http.post(
        url,
        headers=with_version,
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "get_weekly_drop", "arguments": {"limit": 2}},
        },
    )
    result = called.json()["result"]
    assert result.get("isError") is not True, result
    text = result["content"][0]["text"]
    return result.get("structuredContent") or json.loads(text)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
