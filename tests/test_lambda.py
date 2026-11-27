"""The Lambda handler, fed API Gateway HTTP API (payload v2) events.

Calls it twice on purpose: a warm Lambda reuses the module, and the MCP session
manager refuses a second start, so this is the test that would catch a handler
that builds the app only once.
"""

from __future__ import annotations

import json
from typing import Any

from stylin_mcp.lambda_handler import handler


def _event(path: str, body: dict[str, Any], protocol_version: str | None = None) -> dict[str, Any]:
    headers = {
        "host": "mcp.stylinai.com",
        "content-type": "application/json",
        "accept": "application/json, text/event-stream",
    }
    if protocol_version:
        headers["mcp-protocol-version"] = protocol_version
    return {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": "",
        "headers": headers,
        "requestContext": {
            "http": {"method": "POST", "path": path, "protocol": "HTTP/1.1", "sourceIp": "1.2.3.4", "userAgent": "t"},
            "domainName": "mcp.stylinai.com",
            "stage": "$default",
        },
        "body": json.dumps(body),
        "isBase64Encoded": False,
    }


class _Context:
    function_name = "stylin-mcp"
    aws_request_id = "test"


def test_handler_serves_repeated_invocations(offline_catalog: None) -> None:
    init = handler(
        _event(
            "/chatgpt",
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}},
            },
        ),
        _Context(),
    )
    assert init["statusCode"] == 200, init
    assert json.loads(init["body"])["result"]["serverInfo"]["name"] == "stylin"

    for request_id in (2, 3):  # the second warm call is the one that would fail
        resp = handler(
            _event(
                "/chatgpt",
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "method": "tools/call",
                    "params": {"name": "find_outfits", "arguments": {"occasion": "winter", "limit": 1}},
                },
                protocol_version="2025-06-18",
            ),
            _Context(),
        )
        assert resp["statusCode"] == 200, resp
        result = json.loads(resp["body"])["result"]
        assert "pid=mcp_chatgpt" in result["structuredContent"]["outfits"][0]["stylin_app_url"]


def test_health(offline_catalog: None) -> None:
    event = _event("/health", {})
    event["requestContext"]["http"]["method"] = "GET"
    event["body"] = ""
    resp = handler(event, _Context())
    assert resp["statusCode"] == 200 and json.loads(resp["body"]) == {"ok": True}


def test_openai_domain_challenge(offline_catalog: None, monkeypatch) -> None:
    event = _event("/.well-known/openai-apps-challenge", {})
    event["requestContext"]["http"]["method"] = "GET"
    event["body"] = ""
    assert handler(event, _Context())["statusCode"] == 404  # no token configured

    monkeypatch.setenv("OPENAI_APPS_CHALLENGE", "abc123")
    resp = handler(event, _Context())
    assert resp["statusCode"] == 200 and resp["body"] == "abc123"
