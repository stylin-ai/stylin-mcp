"""The public look catalog: load it, cache it, search it.

The catalog is a static JSON file the generation repo publishes each week. Its
shape is the weekly-drop export's (`collection_generation export-weekly-drop`):

    {"week": "2026-W47", "title": "...", "published_at": "...",
     "outfits": [{"id": "look_2397", "image": "...", "alt": "The Softer Edge",
                  "caption": "...", "item_count": 5,
                  "theme": "...",            # optional, look-catalog export only
                  "items": [{"brand", "name", "price", "image", "url"}]}]}

Nothing here touches the backend: the file is the whole data source.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import httpx

logger = logging.getLogger(__name__)

TTL_SECONDS = 3600
FETCH_TIMEOUT_SECONDS = 5.0

_WORD = re.compile(r"[a-z0-9]+")

# Words that carry no signal when matching an occasion or a vibe.
_STOPWORDS = frozenset(
    "a an and the for to of in on at with my me i some something what wear outfit outfits look looks "
    "style styled styling idea ideas please want need going".split()
)

# A few occasion words the catalog never says outright, mapped to words it does.
_RELATED = {
    "wedding": ("dress", "midi", "satin", "silk", "heels", "elegant"),
    "office": ("tailored", "blazer", "trousers", "shirt", "work", "loafers"),
    "work": ("tailored", "blazer", "trousers", "shirt", "office", "loafers"),
    "date": ("evening", "dress", "satin", "heels", "night"),
    "party": ("evening", "sequin", "satin", "night", "dress"),
    "casual": ("denim", "jeans", "trainers", "sneakers", "tee", "relaxed"),
    "weekend": ("denim", "jeans", "trainers", "relaxed", "knit"),
    "winter": ("coat", "knit", "wool", "boots", "jumper", "cosy", "cozy"),
    "autumn": ("coat", "knit", "boots", "leather", "jumper"),
    "fall": ("coat", "knit", "boots", "leather", "jumper"),
    "summer": ("linen", "sandals", "dress", "shorts", "light"),
    "spring": ("trench", "light", "loafers", "dress"),
    "holiday": ("evening", "sequin", "velvet", "satin", "festive"),
    "christmas": ("velvet", "sequin", "festive", "red", "knit"),
    "cosy": ("cozy", "knit", "wool", "chunky"),
    "cozy": ("cosy", "knit", "wool", "chunky"),
    "colour": ("color",),
    "color": ("colour",),
}


@dataclass(frozen=True)
class Item:
    brand: str
    name: str
    price: float | None
    image: str
    url: str


@dataclass(frozen=True)
class Look:
    id: str
    title: str
    caption: str
    image: str
    theme: str
    items: tuple[Item, ...]
    _words: frozenset[str] = field(repr=False, compare=False, default=frozenset())

    @property
    def total_price(self) -> float | None:
        prices = [i.price for i in self.items if i.price is not None]
        return round(sum(prices), 2) if prices else None


@dataclass(frozen=True)
class Catalog:
    week: str
    title: str
    published_at: str
    looks: tuple[Look, ...]

    def get(self, look_id: str) -> Look | None:
        wanted = normalise_look_id(look_id)
        return next((look for look in self.looks if look.id == wanted), None)


def normalise_look_id(look_id: str) -> str:
    """Accept `look_2397`, `2397` or ` LOOK_2397 `: the model passes ids back loosely."""
    raw = look_id.strip().lower()
    return raw if raw.startswith("look_") else f"look_{raw}"


def _words(*texts: str) -> frozenset[str]:
    return frozenset(w for t in texts for w in _WORD.findall(t.lower()))


def _price(value: Any) -> float | None:
    try:
        price = float(value)
    except (TypeError, ValueError):
        return None
    return price if price > 0 else None


def _is_web_url(value: Any) -> bool:
    return isinstance(value, str) and value.startswith(("https://", "http://"))


def parse(data: dict[str, Any]) -> Catalog:
    """Build a Catalog from the export, dropping anything a chat can't show.

    A look needs a web image and at least one item with a shop link; an item
    without a web URL (a `pending://` draft, say) is left out rather than shown
    broken.
    """
    looks = []
    for raw in data.get("outfits") or []:
        items = tuple(
            Item(
                brand=str(i.get("brand") or "").strip(),
                name=str(i.get("name") or "").strip(),
                price=_price(i.get("price")),
                image=i["image"] if _is_web_url(i.get("image")) else "",
                url=i["url"],
            )
            for i in raw.get("items") or []
            if _is_web_url(i.get("url"))
        )
        if not items or not _is_web_url(raw.get("image")) or not raw.get("id"):
            continue
        title = str(raw.get("alt") or "").strip()
        caption = str(raw.get("caption") or "").strip()
        theme = str(raw.get("theme") or "").strip()
        looks.append(
            Look(
                id=normalise_look_id(str(raw["id"])),
                title=title,
                caption=caption,
                image=raw["image"],
                theme=theme,
                items=items,
                _words=_words(title, caption, theme, *(f"{i.brand} {i.name}" for i in items)),
            )
        )
    return Catalog(
        week=str(data.get("week") or ""),
        title=str(data.get("title") or ""),
        published_at=str(data.get("published_at") or ""),
        looks=tuple(looks),
    )


def _query_terms(*parts: str | None) -> frozenset[str]:
    terms = {w for w in _words(*(p for p in parts if p)) if w not in _STOPWORDS}
    for term in list(terms):
        terms.update(_RELATED.get(term, ()))
    return frozenset(terms)


@dataclass(frozen=True)
class SearchResult:
    looks: tuple[Look, ...]
    matched: bool
    """False when nothing matched the words and these are fallback picks."""


def search(
    catalog: Catalog,
    *,
    occasion: str | None = None,
    vibe: str | None = None,
    season: str | None = None,
    max_budget: float | None = None,
    limit: int = 4,
) -> SearchResult:
    """Rank looks by how many query words they share, within the budget.

    Deliberately simple: we hand back a short list and the assistant does the
    choosing and explaining. When no look shares a word, return the first few
    affordable looks and say so, so the chat still has something to show.
    """
    pool = [
        look
        for look in catalog.looks
        if max_budget is None or (look.total_price is not None and look.total_price <= max_budget)
    ]
    terms = _query_terms(occasion, vibe, season)
    scored = [(len(terms & look._words), index, look) for index, look in enumerate(pool)]
    hits = sorted((s for s in scored if s[0] > 0), key=lambda s: (-s[0], s[1]))
    if hits:
        return SearchResult(looks=tuple(s[2] for s in hits[:limit]), matched=True)
    return SearchResult(looks=tuple(pool[:limit]), matched=False)


class CatalogCache:
    """One catalog per process, refetched once it is older than the TTL.

    A failed refresh keeps serving the last good copy: a stale week of outfits
    beats an error in someone's chat.
    """

    def __init__(
        self,
        url: str,
        ttl_seconds: float = TTL_SECONDS,
        fetch: Callable[[str], dict[str, Any]] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._url = url
        self._ttl = ttl_seconds
        self._fetch = fetch or _http_fetch
        self._clock = clock
        self._lock = threading.Lock()
        self._catalog: Catalog | None = None
        self._loaded_at = 0.0

    def get(self) -> Catalog:
        with self._lock:
            if self._catalog is not None and self._clock() - self._loaded_at < self._ttl:
                return self._catalog
            try:
                self._catalog = parse(self._fetch(self._url))
                self._loaded_at = self._clock()
            except Exception as exc:
                if self._catalog is None:
                    raise CatalogUnavailable(str(exc)) from exc
                logger.warning("catalog.refresh_failed", extra={"error": str(exc)})
            return self._catalog


class CatalogUnavailable(RuntimeError):
    """The catalog could not be loaded and there is no earlier copy to serve."""


def _http_fetch(url: str) -> dict[str, Any]:
    response = httpx.get(url, timeout=FETCH_TIMEOUT_SECONDS, follow_redirects=True)
    response.raise_for_status()
    return response.json()
