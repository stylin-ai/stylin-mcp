"""AppsFlyer OneLink links, stamped with the directory the request came through.

Every result carries one of these. It is the whole funnel: the App Store if the
app isn't installed, the app if it is, with the media source set so AppsFlyer
can count installs and trials per assistant.
"""

from __future__ import annotations

from urllib.parse import urlencode

# The template every Stylin OneLink uses (the social bio links are its short links).
ONELINK_BASE = "https://stylin.onelink.me/WwWf"
CAMPAIGN = "connector"

# One path per directory; the path is the attribution, see server.SOURCE_PATHS.
SOURCES = ("chatgpt", "claude", "grok", "perplexity", "mistral", "gemini", "registry")
UNKNOWN_SOURCE = "direct"


def media_source(source: str | None) -> str:
    return f"mcp_{source if source in SOURCES else UNKNOWN_SOURCE}"


def try_on_link(look_id: str, *, source: str | None, tool: str) -> str:
    """A link that opens Stylin for this look.

    `deep_link_value` names the look; the app logs it today but does not route
    on it yet (useDeepLink / appsflyer.js only navigate share and redeem links),
    so a tap lands on the app's home. Attribution works either way.
    """
    params = {
        "pid": media_source(source),
        "c": CAMPAIGN,
        "af_sub1": tool,
        "deep_link_value": look_id,
    }
    return f"{ONELINK_BASE}?{urlencode(params)}"


def get_app_link(*, source: str | None, tool: str) -> str:
    params = {"pid": media_source(source), "c": CAMPAIGN, "af_sub1": tool}
    return f"{ONELINK_BASE}?{urlencode(params)}"
