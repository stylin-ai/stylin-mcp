"""AWS Lambda entry point (API Gateway HTTP API, payload v2).

A new app per invocation: the MCP session manager can only be started once per
instance and Mangum runs the ASGI lifespan on every call. The catalog cache is
module-level in `server`, so warm invocations still skip the fetch.
"""

from __future__ import annotations

import logging
from typing import Any

from mangum import Mangum

from stylin_mcp.server import build_app

logging.getLogger().setLevel(logging.INFO)
# The SDK logs a line or two per request at INFO ("Terminating session: None");
# at ~1 KB a request that is half the log bill and none of the signal.
for noisy in ("mcp", "httpx", "httpx2", "mangum"):
    logging.getLogger(noisy).setLevel(logging.WARNING)


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    return Mangum(build_app(), lifespan="on")(event, context)
