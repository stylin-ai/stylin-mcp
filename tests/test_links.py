from urllib.parse import parse_qs, urlsplit

from stylin_mcp import links


def test_try_on_link_carries_the_source_tool_and_look() -> None:
    url = urlsplit(links.try_on_link("look_2397", source="grok", tool="find_outfits"))
    assert f"{url.scheme}://{url.netloc}{url.path}" == "https://stylin.onelink.me/WwWf"
    assert parse_qs(url.query) == {
        "pid": ["mcp_grok"],
        "c": ["connector"],
        "af_sub1": ["find_outfits"],
        "deep_link_value": ["look_2397"],
    }


def test_unknown_or_missing_source_counts_as_direct() -> None:
    assert links.media_source(None) == "mcp_direct"
    assert links.media_source("evil&pid=x") == "mcp_direct"
