"""M01 Media Discovery: Real public archive connectors, local scanner, and manual-import descriptors."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import httpx

from backend.security.paths import validate_safe_path
from backend.security.prompt_defense import sanitize_untrusted_text

logger = logging.getLogger("dsai.discovery")

MEDIA_EXTENSIONS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".wav", ".flac", ".mp3", ".aac", ".m4a"}

MANUAL_IMPORT_CONNECTORS: dict[str, dict[str, str]] = {
    "us_national_archives": {
        "name": "US National Archives (NARA)",
        "portal_url": "https://catalog.archives.gov",
        "instructions": "Search NARA Catalog, verify Public Domain / Federal Record status, and import the authorized download URL or local file.",
    },
    "dvids": {
        "name": "DVIDS",
        "portal_url": "https://www.dvidshub.net",
        "instructions": "DVIDS programmatic API requires a DVIDS API key. Download authorized Public Domain DoD media and import locally.",
    },
    "noaa_ocean": {
        "name": "NOAA Ocean Exploration",
        "portal_url": "https://oceanexplorer.noaa.gov",
        "instructions": "Verify NOAA federal public domain credit requirement and import authorized file or direct URL.",
    },
    "usgs": {
        "name": "USGS Media",
        "portal_url": "https://www.usgs.gov/media",
        "instructions": "Verify USGS credit requirement and import authorized file or direct URL.",
    },
    "federal_reserve": {
        "name": "Federal Reserve",
        "portal_url": "https://www.federalreserve.gov",
        "instructions": "Download official hearings/educational media and record exact Federal Reserve provenance URL.",
    },
    "fdic": {"name": "FDIC", "portal_url": "https://www.fdic.gov", "instructions": "Import official FDIC consumer education media with provenance URL."},
    "cfpb": {"name": "CFPB", "portal_url": "https://www.consumerfinance.gov", "instructions": "Import official CFPB educational media with provenance URL."},
    "ftc": {"name": "FTC", "portal_url": "https://www.ftc.gov", "instructions": "Import official FTC consumer protection media with provenance URL."},
    "fbi_videos": {"name": "FBI Video Repository", "portal_url": "https://www.fbi.gov/video-repository", "instructions": "Import authorized federal educational media with source URL."},
    "nist": {"name": "NIST Media", "portal_url": "https://www.nist.gov", "instructions": "Import authorized NIST science/cybersecurity media and check third-party notices."},
    "nih_videocast": {"name": "NIH VideoCast", "portal_url": "https://videocast.nih.gov", "instructions": "Verify speaker/slide third-party permissions before commercial reuse."},
    "cms": {"name": "CMS", "portal_url": "https://www.cms.gov", "instructions": "Import official Medicare educational recordings with source URL."},
}


def _classify_license_hint(license_url: str, rights_text: str) -> str:
    combined = f"{license_url} {rights_text}".lower()
    if "publicdomain/mark" in combined or "public domain" in combined or "no known copyright" in combined:
        return "VERIFIED_PUBLIC_DOMAIN"
    if "publicdomain/zero" in combined or "cc0" in combined:
        return "VERIFIED_CC0"
    if "by-nc" in combined or "noncommercial" in combined:
        return "NONCOMMERCIAL_ONLY"
    if "by-nd" in combined or "noderivs" in combined:
        return "NO_DERIVATIVES"
    if "licenses/by-sa" in combined or "cc-by-sa" in combined:
        return "VERIFIED_CC_BY_SA"
    if "licenses/by/" in combined or "cc-by" in combined:
        return "VERIFIED_CC_BY"
    return "RIGHTS_UNKNOWN"


def search_internet_archive(
    query: str,
    *,
    collection: str | None = None,
    page: int = 1,
    rows: int = 15,
    year_from: int | None = None,
    year_to: int | None = None,
    timeout: float = 12.0,
) -> dict[str, Any]:
    """Query the live Internet Archive Advanced Search API (supports Prelinger & FedFlix collections)."""
    q_parts = [f"({query})", "mediatype:(movies OR audio)"]
    if collection:
        q_parts.append(f"collection:({collection})")
    if year_from or year_to:
        yf = year_from or 1900
        yt = year_to or 2030
        q_parts.append(f"year:[{yf} TO {yt}]")
    params = {
        "q": " AND ".join(q_parts),
        "fl[]": ["identifier", "title", "creator", "date", "year", "mediatype", "licenseurl", "rights", "runtime", "format", "collection"],
        "rows": min(max(rows, 1), 50),
        "page": max(page, 1),
        "output": "json",
    }
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": "DocumentaryStudioAI/1.0"}) as client:
            resp = client.get("https://archive.org/advancedsearch.php", params=params)
            resp.raise_for_status()
            payload = resp.json()
    except Exception as exc:
        return {
            "connector": collection or "internet_archive",
            "status": "ERROR",
            "error": f"Internet Archive request failed: {exc}",
            "total": 0,
            "items": [],
        }

    response_block = payload.get("response", {})
    docs = response_block.get("docs", [])
    items: list[dict[str, Any]] = []
    for doc in docs:
        ident = str(doc.get("identifier", ""))
        if not ident:
            continue
        lic_url = str(doc.get("licenseurl", "") or "")
        rights_str = str(doc.get("rights", "") or "")
        creator = doc.get("creator", "")
        if isinstance(creator, list):
            creator = ", ".join(str(c) for c in creator)
        items.append({
            "external_id": ident,
            "connector": collection or "internet_archive",
            "title": sanitize_untrusted_text(str(doc.get("title", ident)), 300),
            "creator": sanitize_untrusted_text(str(creator), 200),
            "source_organization": "Internet Archive" + (f" ({collection})" if collection else ""),
            "date": str(doc.get("date", doc.get("year", "")) or ""),
            "runtime": str(doc.get("runtime", "") or ""),
            "media_type": "audio" if doc.get("mediatype") == "audio" else "video",
            "original_url": f"https://archive.org/details/{ident}",
            "metadata_url": f"https://archive.org/metadata/{ident}",
            "license_url": lic_url,
            "rights_statement": sanitize_untrusted_text(rights_str, 500),
            "suggested_classification": _classify_license_hint(lic_url, rights_str),
            "requires_human_rights_review": True,
            "download_available": True,
        })

    return {
        "connector": collection or "internet_archive",
        "status": "OK",
        "total": int(response_block.get("numFound", len(items))),
        "page": page,
        "rows": rows,
        "items": items,
    }


def search_nasa_media(query: str, *, page: int = 1, media_type: str = "video", timeout: float = 12.0) -> dict[str, Any]:
    """Query the official NASA Image and Video Library API."""
    params = {"q": query, "media_type": media_type, "page": max(page, 1)}
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": "DocumentaryStudioAI/1.0"}) as client:
            resp = client.get("https://images-api.nasa.gov/search", params=params)
            resp.raise_for_status()
            payload = resp.json()
    except Exception as exc:
        return {"connector": "nasa_media", "status": "ERROR", "error": f"NASA API request failed: {exc}", "total": 0, "items": []}

    collection = payload.get("collection", {})
    raw_items = collection.get("items", [])[:20]
    items: list[dict[str, Any]] = []
    for entry in raw_items:
        data_list = entry.get("data", [])
        if not data_list:
            continue
        meta = data_list[0]
        nasa_id = str(meta.get("nasa_id", ""))
        items.append({
            "external_id": nasa_id,
            "connector": "nasa_media",
            "title": sanitize_untrusted_text(str(meta.get("title", nasa_id)), 300),
            "creator": sanitize_untrusted_text(str(meta.get("center", "NASA")), 200),
            "source_organization": "NASA",
            "date": str(meta.get("date_created", ""))[:10],
            "runtime": "",
            "media_type": str(meta.get("media_type", media_type)),
            "original_url": f"https://images.nasa.gov/details/{nasa_id}",
            "metadata_url": str(entry.get("href", "")),
            "license_url": "https://www.nasa.gov/nasa-brand-center/images-and-media/",
            "rights_statement": "NASA media generally not subject to US copyright; review NASA media guidelines for third-party logos/people.",
            "suggested_classification": "RIGHTS_UNKNOWN",
            "requires_human_rights_review": True,
            "download_available": bool(entry.get("href")),
        })
    total = int(collection.get("metadata", {}).get("total_hits", len(items)))
    return {"connector": "nasa_media", "status": "OK", "total": total, "page": page, "items": items}


def search_wikimedia_commons(query: str, *, rows: int = 15, timeout: float = 12.0) -> dict[str, Any]:
    """Query Wikimedia Commons MediaWiki API for video/audio files with license metadata."""
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": "6",
        "gsrsearch": f"{query} filetype:video|audio",
        "gsrlimit": min(max(rows, 1), 25),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
    }
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": "DocumentaryStudioAI/1.0"}) as client:
            resp = client.get("https://commons.wikimedia.org/w/api.php", params=params)
            resp.raise_for_status()
            payload = resp.json()
    except Exception as exc:
        return {"connector": "wikimedia_commons", "status": "ERROR", "error": f"Wikimedia API request failed: {exc}", "total": 0, "items": []}

    pages = payload.get("query", {}).get("pages", {})
    items: list[dict[str, Any]] = []
    for page_id, page_data in pages.items():
        infos = page_data.get("imageinfo", [])
        if not infos:
            continue
        info = infos[0]
        ext = info.get("extmetadata", {})
        lic_short = str(ext.get("LicenseShortName", {}).get("value", "") or "")
        lic_url = str(ext.get("LicenseUrl", {}).get("value", "") or "")
        artist = str(ext.get("Artist", {}).get("value", "") or "")
        items.append({
            "external_id": str(page_id),
            "connector": "wikimedia_commons",
            "title": sanitize_untrusted_text(str(page_data.get("title", "")), 300),
            "creator": sanitize_untrusted_text(artist, 200),
            "source_organization": "Wikimedia Commons",
            "date": str(ext.get("DateTimeOriginal", {}).get("value", ""))[:20],
            "runtime": "",
            "media_type": "audio" if str(info.get("mime", "")).startswith("audio/") else "video",
            "original_url": str(info.get("descriptionurl", "")),
            "authorized_download_url": str(info.get("url", "")),
            "license_url": lic_url,
            "rights_statement": sanitize_untrusted_text(lic_short, 300),
            "suggested_classification": _classify_license_hint(lic_url, lic_short),
            "requires_human_rights_review": True,
            "download_available": bool(info.get("url")),
        })
    return {"connector": "wikimedia_commons", "status": "OK", "total": len(items), "items": items}


def search_library_of_congress(query: str, *, rows: int = 15, page: int = 1, timeout: float = 12.0) -> dict[str, Any]:
    """Query Library of Congress JSON search API."""
    params = {"q": query, "fo": "json", "c": min(max(rows, 1), 25), "sp": max(page, 1)}
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": "DocumentaryStudioAI/1.0"}) as client:
            resp = client.get("https://www.loc.gov/film-and-videos/", params=params)
            resp.raise_for_status()
            payload = resp.json()
    except Exception as exc:
        return {"connector": "library_of_congress", "status": "ERROR", "error": f"LOC API request failed: {exc}", "total": 0, "items": []}

    results = payload.get("results", [])
    items: list[dict[str, Any]] = []
    for r in results:
        items.append({
            "external_id": str(r.get("id", "")),
            "connector": "library_of_congress",
            "title": sanitize_untrusted_text(str(r.get("title", "")), 300),
            "creator": sanitize_untrusted_text(", ".join(r.get("contributor", []) or []), 200),
            "source_organization": "Library of Congress",
            "date": str(r.get("date", "") or ""),
            "runtime": "",
            "media_type": "video",
            "original_url": str(r.get("url", "") or ""),
            "license_url": "",
            "rights_statement": sanitize_untrusted_text(" ".join(r.get("rights_advisory", []) or []), 400),
            "suggested_classification": "RIGHTS_UNKNOWN",
            "requires_human_rights_review": True,
            "download_available": False,
        })
    return {"connector": "library_of_congress", "status": "OK", "total": len(items), "items": items}


def search_huggingface_datasets(query: str, *, rows: int = 15, timeout: float = 12.0) -> dict[str, Any]:
    """Query Hugging Face public datasets metadata API."""
    params = {"search": query, "limit": min(max(rows, 1), 25)}
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": "DocumentaryStudioAI/1.0"}) as client:
            resp = client.get("https://huggingface.co/api/datasets", params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        return {"connector": "huggingface_datasets", "status": "ERROR", "error": f"Hugging Face API failed: {exc}", "total": 0, "items": []}

    items: list[dict[str, Any]] = []
    for ds in data if isinstance(data, list) else []:
        ds_id = str(ds.get("id", ""))
        tags = ds.get("tags", []) or []
        lic_tags = [t.split(":", 1)[1] for t in tags if isinstance(t, str) and t.startswith("license:")]
        lic_str = ", ".join(lic_tags)
        items.append({
            "external_id": ds_id,
            "connector": "huggingface_datasets",
            "title": sanitize_untrusted_text(ds_id, 300),
            "creator": sanitize_untrusted_text(str(ds.get("author", "")), 200),
            "source_organization": "Hugging Face",
            "date": str(ds.get("lastModified", ""))[:10],
            "runtime": "",
            "media_type": "dataset",
            "original_url": f"https://huggingface.co/datasets/{ds_id}",
            "license_url": "",
            "rights_statement": lic_str or "Verify dataset card license",
            "suggested_classification": _classify_license_hint("", lic_str),
            "requires_human_rights_review": True,
            "download_available": False,
        })
    return {"connector": "huggingface_datasets", "status": "OK", "total": len(items), "items": items}


def scan_local_directory(directory_path: str) -> dict[str, Any]:
    """Scan an authorized workspace/storage directory for supported video/audio files."""
    safe_dir = validate_safe_path(directory_path, must_exist=True, allow_directory=True)
    items: list[dict[str, Any]] = []
    for p in sorted(safe_dir.rglob("*")):
        if p.is_file() and p.suffix.lower() in MEDIA_EXTENSIONS:
            is_audio = p.suffix.lower() in {".wav", ".flac", ".mp3", ".aac", ".m4a"}
            items.append({
                "external_id": str(p),
                "connector": "local_directory",
                "title": p.stem,
                "creator": "Local User",
                "source_organization": "Local Filesystem",
                "date": "",
                "runtime": "",
                "media_type": "audio" if is_audio else "video",
                "original_url": f"file://{p}",
                "local_path": str(p),
                "file_size_bytes": p.stat().st_size,
                "suggested_classification": "RIGHTS_UNKNOWN",
                "requires_human_rights_review": True,
                "download_available": True,
            })
    return {"connector": "local_directory", "status": "OK", "total": len(items), "items": items}


def unified_search(
    connector: str,
    query: str,
    *,
    page: int = 1,
    rows: int = 15,
    year_from: int | None = None,
    year_to: int | None = None,
    local_dir: str | None = None,
) -> dict[str, Any]:
    if connector == "internet_archive":
        return search_internet_archive(query, page=page, rows=rows, year_from=year_from, year_to=year_to)
    if connector == "prelinger_archives":
        return search_internet_archive(query, collection="prelinger", page=page, rows=rows, year_from=year_from, year_to=year_to)
    if connector == "fedflix":
        return search_internet_archive(query, collection="fedflix", page=page, rows=rows, year_from=year_from, year_to=year_to)
    if connector == "nasa_media":
        return search_nasa_media(query, page=page)
    if connector == "wikimedia_commons":
        return search_wikimedia_commons(query, rows=rows)
    if connector == "library_of_congress":
        return search_library_of_congress(query, rows=rows, page=page)
    if connector == "huggingface_datasets":
        return search_huggingface_datasets(query, rows=rows)
    if connector == "local_directory":
        if not local_dir:
            return {"connector": connector, "status": "ERROR", "error": "local_dir is required for local_directory scan.", "total": 0, "items": []}
        return scan_local_directory(local_dir)
    if connector in MANUAL_IMPORT_CONNECTORS:
        info = MANUAL_IMPORT_CONNECTORS[connector]
        return {
            "connector": connector,
            "status": "MANUAL_IMPORT_REQUIRED",
            "manual_workflow": info,
            "total": 0,
            "items": [],
        }
    return {"connector": connector, "status": "ERROR", "error": f"Unknown connector: {connector}", "total": 0, "items": []}
