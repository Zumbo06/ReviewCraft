"""Metadata search services – IGDB (games), TMDB (movies), Open Library (books), Rawg (fallback)."""

from __future__ import annotations

import time
import httpx
from dataclasses import dataclass
from typing import Optional

from models import ReviewDomain

# ---------------------------------------------------------------------------
# Result data structure returned by every search provider
# ---------------------------------------------------------------------------

@dataclass
class SearchResult:
    title: str
    year: str
    thumbnail_url: str
    extra: dict  # domain-specific fields (e.g. director, developer, …)


# ---------------------------------------------------------------------------
# Base
# ---------------------------------------------------------------------------

class MetadataProvider:
    """Abstract base."""

    async def search(self, query: str) -> list[SearchResult]:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# IGDB – Video Games (via Twitch OAuth)
# ---------------------------------------------------------------------------

class IgdbProvider(MetadataProvider):
    """
    IGDB API v4 – requires a Twitch Client ID + Client Secret.
    Authenticates via client_credentials grant, caches the token.
    """

    TOKEN_URL = "https://id.twitch.tv/oauth2/token"
    BASE = "https://api.igdb.com/v4"
    IMG_BASE = "https://images.igdb.com/igdb/image/upload"

    _cached_token: Optional[str] = None
    _token_expires: float = 0

    def __init__(self, client_id: str = "", client_secret: str = ""):
        self.client_id = client_id
        self.client_secret = client_secret

    async def _get_token(self) -> str:
        now = time.time()
        if IgdbProvider._cached_token and now < IgdbProvider._token_expires - 60:
            return IgdbProvider._cached_token

        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(self.TOKEN_URL, params={
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "grant_type": "client_credentials",
            })
            resp.raise_for_status()
            data = resp.json()

        IgdbProvider._cached_token = data["access_token"]
        IgdbProvider._token_expires = now + data.get("expires_in", 3600)
        return IgdbProvider._cached_token

    def _cover_url(self, image_id: str, size: str = "t_cover_big") -> str:
        return f"{self.IMG_BASE}/{size}/{image_id}.jpg"

    async def search(self, query: str) -> list[SearchResult]:
        if not self.client_id or not self.client_secret:
            return []

        token = await self._get_token()
        headers = {
            "Client-ID": self.client_id,
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        }
        body = (
            f'search "{query}"; '
            f"fields name,cover.image_id,first_release_date,"
            f"involved_companies.company.name,"
            f"involved_companies.developer,involved_companies.publisher,"
            f"platforms.name,summary,slug; "
            f"where version_parent = null; "
            f"limit 10;"
        )

        async with httpx.AsyncClient(timeout=8) as client:
            resp = await client.post(
                f"{self.BASE}/games",
                headers=headers,
                content=body,
            )
            resp.raise_for_status()
            data = resp.json()

        results: list[SearchResult] = []
        for item in data:
            name = item.get("name", "")
            cover = item.get("cover")
            thumb = self._cover_url(cover["image_id"]) if cover and cover.get("image_id") else ""

            frd = item.get("first_release_date")
            year = ""
            release_date = ""
            if frd:
                import datetime as _dt
                dt = _dt.datetime.utcfromtimestamp(frd)
                year = str(dt.year)
                release_date = dt.strftime("%Y-%m-%d")

            developers = []
            publishers = []
            for ic in item.get("involved_companies", []):
                company = ic.get("company", {})
                cname = company.get("name", "") if isinstance(company, dict) else ""
                if ic.get("developer"):
                    developers.append(cname)
                if ic.get("publisher"):
                    publishers.append(cname)

            platforms = ", ".join(
                p.get("name", "") for p in item.get("platforms", []) if isinstance(p, dict)
            )

            results.append(SearchResult(
                title=name,
                year=year,
                thumbnail_url=thumb,
                extra={
                    "release_date": release_date,
                    "Developer": ", ".join(developers),
                    "Platform": platforms,
                    "summary": item.get("summary", ""),
                    "igdb_slug": item.get("slug", ""),
                },
            ))
        return results


# ---------------------------------------------------------------------------
# TMDB – Movies
# ---------------------------------------------------------------------------

class TmdbProvider(MetadataProvider):

    BASE = "https://api.themoviedb.org/3"
    IMG_BASE = "https://image.tmdb.org/t/p/w300"

    def __init__(self, api_key: str = ""):
        self.api_key = api_key

    async def search(self, query: str) -> list[SearchResult]:
        if not self.api_key:
            return []
        params = {"api_key": self.api_key, "query": query, "page": 1}
        async with httpx.AsyncClient(timeout=6) as client:
            resp = await client.get(f"{self.BASE}/search/movie", params=params)
            resp.raise_for_status()
            data = resp.json()

        results: list[SearchResult] = []
        for item in data.get("results", [])[:10]:
            poster = f"{self.IMG_BASE}{item['poster_path']}" if item.get("poster_path") else ""
            rd = item.get("release_date", "")
            year = rd[:4] if rd else ""
            results.append(SearchResult(
                title=item.get("title", ""),
                year=year,
                thumbnail_url=poster,
                extra={
                    "release_date": rd,
                    "overview": item.get("overview", ""),
                    "tmdb_id": item.get("id"),
                },
            ))
        return results

    async def get_credits(self, tmdb_id: int) -> dict:
        if not self.api_key:
            return {}
        async with httpx.AsyncClient(timeout=6) as client:
            resp = await client.get(
                f"{self.BASE}/movie/{tmdb_id}/credits",
                params={"api_key": self.api_key},
            )
            resp.raise_for_status()
            data = resp.json()
        directors = [c["name"] for c in data.get("crew", []) if c.get("job") == "Director"]
        cast = [c["name"] for c in data.get("cast", [])[:5]]
        return {"Director": ", ".join(directors), "Cast": ", ".join(cast)}


# ---------------------------------------------------------------------------
# Rawg.io – Video Games (fallback if IGDB keys not provided)
# ---------------------------------------------------------------------------

class RawgProvider(MetadataProvider):

    BASE = "https://api.rawg.io/api"

    def __init__(self, api_key: str = ""):
        self.api_key = api_key

    async def search(self, query: str) -> list[SearchResult]:
        if not self.api_key:
            return []
        params = {"key": self.api_key, "search": query, "page_size": 10}
        async with httpx.AsyncClient(timeout=6) as client:
            resp = await client.get(f"{self.BASE}/games", params=params)
            resp.raise_for_status()
            data = resp.json()

        results: list[SearchResult] = []
        for item in data.get("results", []):
            released = item.get("released", "")
            year = released[:4] if released else ""
            platforms = ", ".join(
                p["platform"]["name"] for p in item.get("platforms", []) if p.get("platform")
            )
            results.append(SearchResult(
                title=item.get("name", ""),
                year=year,
                thumbnail_url=item.get("background_image", ""),
                extra={
                    "release_date": released,
                    "Platform": platforms,
                    "rawg_slug": item.get("slug", ""),
                },
            ))
        return results

    async def get_details(self, slug: str) -> dict:
        if not self.api_key:
            return {}
        async with httpx.AsyncClient(timeout=6) as client:
            resp = await client.get(f"{self.BASE}/games/{slug}", params={"key": self.api_key})
            resp.raise_for_status()
            data = resp.json()
        devs = ", ".join(d["name"] for d in data.get("developers", []))
        return {"Developer": devs}


# ---------------------------------------------------------------------------
# Open Library – Books
# ---------------------------------------------------------------------------

class OpenLibraryProvider(MetadataProvider):

    BASE = "https://openlibrary.org"

    async def search(self, query: str) -> list[SearchResult]:
        params = {
            "q": query, "limit": 10,
            "fields": "key,title,author_name,first_publish_year,cover_i,number_of_pages_median,subject,publisher",
        }
        async with httpx.AsyncClient(timeout=8) as client:
            resp = await client.get(f"{self.BASE}/search.json", params=params)
            resp.raise_for_status()
            data = resp.json()

        results: list[SearchResult] = []
        for doc in data.get("docs", []):
            cover_id = doc.get("cover_i")
            thumb = f"https://covers.openlibrary.org/b/id/{cover_id}-M.jpg" if cover_id else ""
            year = str(doc.get("first_publish_year", ""))
            authors = ", ".join(doc.get("author_name", []))
            subjects = doc.get("subject", [])
            genre = ", ".join(subjects[:3]) if subjects else ""
            publishers = doc.get("publisher", [])
            publisher = publishers[0] if publishers else ""
            results.append(SearchResult(
                title=doc.get("title", ""),
                year=year,
                thumbnail_url=thumb,
                extra={
                    "Author": authors,
                    "Genre": genre,
                    "Page Count": str(doc.get("number_of_pages_median", "")),
                    "Pacing": "",
                    "release_date": year,
                    "publisher": publisher,
                },
            ))
        return results


# ---------------------------------------------------------------------------
# Google Books – Books (free, no API key required)
# ---------------------------------------------------------------------------

class GoogleBooksProvider(MetadataProvider):
    """Google Books API – free tier, no API key needed for basic search."""

    BASE = "https://www.googleapis.com/books/v1"

    async def search(self, query: str) -> list[SearchResult]:
        params = {"q": query, "maxResults": 10}
        async with httpx.AsyncClient(timeout=8) as client:
            resp = await client.get(f"{self.BASE}/volumes", params=params)
            resp.raise_for_status()
            data = resp.json()

        results: list[SearchResult] = []
        for item in data.get("items", []):
            info = item.get("volumeInfo", {})
            title = info.get("title", "")
            subtitle = info.get("subtitle", "")
            if subtitle:
                title = f"{title}: {subtitle}"

            authors = ", ".join(info.get("authors", []))
            published = info.get("publishedDate", "")
            year = published[:4] if published else ""
            
            # Get thumbnail
            images = info.get("imageLinks", {})
            thumb = images.get("thumbnail", images.get("smallThumbnail", ""))
            # Google returns http:// URLs, upgrade to https://
            if thumb and thumb.startswith("http://"):
                thumb = "https://" + thumb[7:]

            categories = info.get("categories", [])
            genre = ", ".join(categories[:3]) if categories else ""
            page_count = info.get("pageCount", "")
            publisher = info.get("publisher", "")
            description = info.get("description", "")

            results.append(SearchResult(
                title=title,
                year=year,
                thumbnail_url=thumb,
                extra={
                    "Author": authors,
                    "Genre": genre,
                    "Page Count": str(page_count) if page_count else "",
                    "Pacing": "",
                    "release_date": published,
                    "publisher": publisher,
                    "description": description,
                },
            ))
        return results


# ---------------------------------------------------------------------------
# Combined Book Provider – tries Google Books first, falls back to Open Library
# ---------------------------------------------------------------------------

class CombinedBookProvider(MetadataProvider):
    """Searches Google Books first, falls back to Open Library if needed."""

    async def search(self, query: str) -> list[SearchResult]:
        # Try Google Books first (richer data, covers, descriptions)
        try:
            results = await GoogleBooksProvider().search(query)
            if results:
                return results
        except Exception:
            pass
        
        # Fall back to Open Library
        try:
            return await OpenLibraryProvider().search(query)
        except Exception:
            return []


# ---------------------------------------------------------------------------
# Unified dispatcher
# ---------------------------------------------------------------------------

def get_provider(
    domain: ReviewDomain,
    *,
    tmdb_key: str = "",
    rawg_key: str = "",
    igdb_client_id: str = "",
    igdb_client_secret: str = "",
) -> MetadataProvider:
    if domain == ReviewDomain.MOVIE:
        return TmdbProvider(tmdb_key)
    elif domain == ReviewDomain.VIDEO_GAME:
        # Prefer IGDB when credentials are available, fall back to Rawg
        if igdb_client_id and igdb_client_secret:
            return IgdbProvider(igdb_client_id, igdb_client_secret)
        return RawgProvider(rawg_key)
    elif domain == ReviewDomain.BOOK:
        return CombinedBookProvider()
    else:
        # Tech Hardware / Other – no suitable free database API exists
        return MetadataProvider()
