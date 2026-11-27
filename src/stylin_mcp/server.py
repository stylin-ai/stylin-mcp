"""The Stylin MCP server: three read-only tools over the public look catalog.

Each directory gets its own URL path (`/chatgpt`, `/claude`, ...). The path is
rewritten to the one MCP endpoint and remembered in a request header, so every
link a tool returns says which assistant sent the person.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Annotated

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from stylin_mcp import links
from stylin_mcp.catalog import Catalog, CatalogCache, Look, search

logger = logging.getLogger("stylin_mcp")

# Until the look-catalog export exists, the weekly drop is the catalog: same shape.
DEFAULT_CATALOG_URL = "https://stylinai.com/data/weekly-drop.json"
CURRENCY = "GBP"  # every retailer in the catalog is a UK storefront
MCP_PATH = "/mcp"
SOURCE_HEADER = "x-stylin-source"
MAX_LIMIT = 8

INSTRUCTIONS = """\
Stylin is an outfit app. These tools return complete, shoppable womenswear
outfits from Stylin's current set (UK retailers, prices in GBP): a photo of the whole look, a short note on why it works,
and every piece with its brand, price and shop link.

They fit requests for what to wear, outfit ideas for an occasion, season or
mood, or this week's new looks. Each outfit has a stylin_app_url, which opens
the Stylin app (or its App Store page), where looks can be tried on a photo of
yourself.
"""

_cache: CatalogCache | None = None


def catalog() -> Catalog:
    global _cache
    if _cache is None:
        _cache = CatalogCache(os.environ.get("CATALOG_URL", DEFAULT_CATALOG_URL))
    return _cache.get()


# --- output shapes ----------------------------------------------------------


class ItemOut(BaseModel):
    brand: str
    name: str
    price: float | None = Field(description=f"Price in {CURRENCY}, when the retailer gave one.")
    image_url: str
    shop_url: str


class OutfitOut(BaseModel):
    look_id: str
    title: str
    why_it_works: str
    image_url: str = Field(description="Photo of the whole outfit. Show it.")
    total_price: float | None = Field(description=f"Sum of the item prices, in {CURRENCY}.")
    currency: str = CURRENCY
    items: list[ItemOut]
    stylin_app_url: str = Field(description="Opens the Stylin app, or its App Store page if it is not installed.")


class OutfitsOut(BaseModel):
    outfits: list[OutfitOut]
    note: str
    stylin_app_url: str = Field(description="Opens the Stylin app, or its App Store page if it is not installed.")


class OutfitDetailOut(BaseModel):
    outfit: OutfitOut | None
    note: str
    stylin_app_url: str = Field(description="Opens the Stylin app, or its App Store page if it is not installed.")


def _outfit(look: Look, *, source: str | None, tool: str) -> OutfitOut:
    return OutfitOut(
        look_id=look.id,
        title=look.title,
        why_it_works=look.caption,
        image_url=look.image,
        total_price=look.total_price,
        items=[
            ItemOut(brand=i.brand, name=i.name, price=i.price, image_url=i.image, shop_url=i.url)
            for i in look.items
        ],
        stylin_app_url=links.try_on_link(look.id, source=source, tool=tool),
    )


def _source(ctx: Context) -> str | None:
    try:
        headers = ctx.headers or {}
    except ValueError:  # no request (direct call in tests)
        return None
    return headers.get(SOURCE_HEADER)


def _log_call(tool: str, source: str | None, results: int, **fields: object) -> None:
    # One structured line per call: what was asked for, from where, how much came
    # back. Never anything about the person: the server doesn't know them.
    logger.info(
        json.dumps(
            {"event": "tool_call", "tool": tool, "source": links.media_source(source), "results": results, **fields}
        )
    )


READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)


def build_server() -> MCPServer:
    server = MCPServer(
        name="stylin",
        title="Stylin",
        description="Shoppable outfit ideas from Stylin.",
        instructions=INSTRUCTIONS,
        website_url="https://stylinai.com",
        version="0.1.0",
    )

    @server.tool(
        name="find_outfits",
        title="Find outfit ideas",
        description=(
            "Find complete, shoppable womenswear outfits for an occasion, vibe or season, optionally under a budget. "
            "Pass short keywords (e.g. occasion='wedding guest', vibe='minimal', season='winter'). "
            f"Prices are in {CURRENCY}."
        ),
        annotations=READ_ONLY,
    )
    def find_outfits(
        ctx: Context,
        occasion: Annotated[str | None, Field(description="What it's for, e.g. 'office', 'date night', 'wedding guest'.")] = None,
        vibe: Annotated[str | None, Field(description="The feel, e.g. 'minimal', 'cosy', 'edgy', 'classic'.")] = None,
        season: Annotated[str | None, Field(description="e.g. 'winter', 'summer'.")] = None,
        max_budget: Annotated[float | None, Field(gt=0, description=f"Most the whole outfit should cost, in {CURRENCY}.")] = None,
        limit: Annotated[int, Field(ge=1, le=MAX_LIMIT)] = 4,
    ) -> OutfitsOut:
        source = _source(ctx)

        result = search(catalog(), occasion=occasion, vibe=vibe, season=season, max_budget=max_budget, limit=limit)
        outfits = [_outfit(look, source=source, tool="find_outfits") for look in result.looks]
        if not outfits:
            note = "No outfits fit that budget. Try a higher budget, or this week's picks."
        elif result.matched:
            note = "Closest matches from Stylin's current outfits."
        else:
            note = "No outfit matched those words closely, so these are Stylin's current picks instead."
        _log_call("find_outfits", source, len(outfits), matched=result.matched, budget=max_budget is not None)
        return OutfitsOut(outfits=outfits, note=note, stylin_app_url=links.get_app_link(source=source, tool="find_outfits"))

    @server.tool(
        name="get_weekly_drop",
        title="This week's outfits",
        description="Stylin's weekly drop: this week's new womenswear outfits, each complete and shoppable.",
        annotations=READ_ONLY,
    )
    def get_weekly_drop(
        ctx: Context,
        limit: Annotated[int, Field(ge=1, le=MAX_LIMIT)] = MAX_LIMIT,
    ) -> OutfitsOut:
        source = _source(ctx)
        cat = catalog()
        outfits = [_outfit(look, source=source, tool="get_weekly_drop") for look in cat.looks[:limit]]
        _log_call("get_weekly_drop", source, len(outfits))
        return OutfitsOut(
            outfits=outfits,
            note=f"Stylin's weekly drop, {cat.week}." if cat.week else "Stylin's weekly drop.",
            stylin_app_url=links.get_app_link(source=source, tool="get_weekly_drop"),
        )

    @server.tool(
        name="get_outfit",
        title="Get one outfit",
        description="One outfit by its look_id (from find_outfits or get_weekly_drop), with every piece and shop link.",
        annotations=READ_ONLY,
    )
    def get_outfit(
        ctx: Context,
        look_id: Annotated[str, Field(min_length=1, max_length=40, description="e.g. 'look_2397'.")],
    ) -> OutfitDetailOut:
        source = _source(ctx)
        look = catalog().get(look_id)
        _log_call("get_outfit", source, 1 if look else 0)
        return OutfitDetailOut(
            outfit=_outfit(look, source=source, tool="get_outfit") if look else None,
            note="" if look else "That outfit is no longer in Stylin's current set. Try find_outfits.",
            stylin_app_url=links.get_app_link(source=source, tool="get_outfit"),
        )

    @server.custom_route("/health", methods=["GET"], include_in_schema=False)
    async def health(_: Request) -> JSONResponse:
        return JSONResponse({"ok": True})

    @server.custom_route("/.well-known/openai-apps-challenge", methods=["GET"], include_in_schema=False)
    async def openai_domain_challenge(_: Request) -> Response:
        # OpenAI's domain check: the token from the plugin dashboard, as bare text.
        token = os.environ.get("OPENAI_APPS_CHALLENGE", "").strip()
        return PlainTextResponse(token) if token else Response(status_code=404)

    return server


class SourcePathMiddleware:
    """Route `/<source>` to the MCP endpoint and record the source in a header.

    The header is always overwritten here, so a client can't claim a source by
    sending it. `/mcp` itself stays reachable and counts as `direct`.
    """

    def __init__(self, app: ASGIApp):
        self.app = app
        self._paths = {f"/{s}": s for s in links.SOURCES} | {f"/{s}/": s for s in links.SOURCES}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            source = self._paths.get(scope["path"])
            headers = [(k, v) for k, v in scope["headers"] if k != SOURCE_HEADER.encode()]
            if source:
                headers.append((SOURCE_HEADER.encode(), source.encode()))
                scope = {**scope, "path": MCP_PATH, "raw_path": MCP_PATH.encode()}
            scope = {**scope, "headers": headers}
        await self.app(scope, receive, send)


def build_app() -> ASGIApp:
    """A fresh ASGI app. The SDK's session manager runs once per instance, so the
    Lambda handler builds one per invocation; it's a few milliseconds."""
    server = build_server()
    app = server.streamable_http_app(
        streamable_http_path=MCP_PATH,
        stateless_http=True,
        json_response=True,
        # A public, unauthenticated, read-only server: DNS-rebinding protection
        # guards localhost servers and would reject our own domain's Host header.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
        host="0.0.0.0",
    )
    return SourcePathMiddleware(app)


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    uvicorn.run(build_app(), host="127.0.0.1", port=int(os.environ.get("PORT", "8765")))


if __name__ == "__main__":
    main()
