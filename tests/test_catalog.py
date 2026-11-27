from __future__ import annotations

from typing import Any

import pytest

from stylin_mcp.catalog import CatalogCache, CatalogUnavailable, normalise_look_id, parse, search


def _look(look_id: str, title: str, caption: str = "", items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        "id": look_id,
        "image": f"https://img.example/{look_id}.jpg",
        "alt": title,
        "caption": caption,
        "items": items
        if items is not None
        else [{"brand": "Zara", "name": "Wool coat", "price": 99.0, "image": "https://i/x.jpg", "url": "https://shop/x"}],
    }


def test_parses_the_real_export(drop: dict[str, Any]) -> None:
    catalog = parse(drop)
    assert catalog.week == "2026-W47"
    assert len(catalog.looks) == 10
    look = catalog.get("look_2397")
    assert look is not None and look.title == "The Softer Edge"
    assert all(i.url.startswith("https://") for i in look.items)
    assert look.total_price == pytest.approx(sum(i.price for i in look.items if i.price))


def test_drops_what_a_chat_cannot_show() -> None:
    catalog = parse(
        {
            "outfits": [
                _look("look_1", "No items", items=[]),
                _look("look_2", "Draft item only", items=[{"name": "x", "url": "pending://abc"}]),
                {**_look("look_3", "Bad image"), "image": "pending://img"},
                _look(
                    "look_4",
                    "Keeps the good item",
                    items=[
                        {"name": "ok", "price": "12.5", "url": "https://shop/ok", "image": "pending://i"},
                        {"name": "bad", "url": None},
                    ],
                ),
            ]
        }
    )
    assert [look.id for look in catalog.looks] == ["look_4"]
    (item,) = catalog.looks[0].items
    assert item.price == 12.5 and item.image == ""


@pytest.mark.parametrize("raw", ["look_2397", "2397", " LOOK_2397 "])
def test_look_ids_are_accepted_loosely(raw: str) -> None:
    assert normalise_look_id(raw) == "look_2397"


def test_search_ranks_by_shared_words_and_respects_budget() -> None:
    catalog = parse(
        {
            "outfits": [
                _look("look_1", "Beach day", "linen and sandals"),
                _look("look_2", "Winter office", "tailored blazer over a wool knit"),
                _look(
                    "look_3",
                    "Pricey office",
                    "tailored blazer",
                    items=[{"name": "blazer", "price": 900, "url": "https://shop/b"}],
                ),
            ]
        }
    )
    office = search(catalog, occasion="office", season="winter")
    assert office.matched and office.looks[0].id == "look_2"

    cheap = search(catalog, occasion="office", max_budget=200)
    assert [look.id for look in cheap.looks] == ["look_2"]


def test_search_falls_back_to_current_picks_when_nothing_matches(drop: dict[str, Any]) -> None:
    result = search(parse(drop), vibe="qwertyuiop", limit=3)
    assert not result.matched
    assert len(result.looks) == 3


def test_search_returns_nothing_when_budget_excludes_all(drop: dict[str, Any]) -> None:
    assert search(parse(drop), max_budget=1).looks == ()


def test_cache_refetches_after_ttl_and_keeps_last_good_copy(drop: dict[str, Any]) -> None:
    now = [0.0]
    calls: list[str] = []
    responses: list[Any] = [drop, RuntimeError("boom")]

    def fetch(url: str) -> dict[str, Any]:
        calls.append(url)
        result = responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    cache = CatalogCache("u", ttl_seconds=60, fetch=fetch, clock=lambda: now[0])
    first = cache.get()
    assert cache.get() is first and len(calls) == 1  # inside the TTL: no refetch

    now[0] = 61
    assert cache.get() is first and len(calls) == 2  # refresh failed: stale copy served


def test_cache_raises_when_there_is_nothing_to_serve() -> None:
    def fetch(_: str) -> dict[str, Any]:
        raise RuntimeError("offline")

    with pytest.raises(CatalogUnavailable):
        CatalogCache("u", fetch=fetch).get()
