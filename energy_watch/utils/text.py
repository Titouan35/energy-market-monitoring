"""Text utilities for keyword detection and normalization."""

import hashlib
import re
import unicodedata
from typing import List, Optional


def normalize_text(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    return text.lower().strip()


def detect_keywords(text: str, keywords: List[str]) -> List[str]:
    """Return keywords found in text (case-insensitive, accent-tolerant)."""
    text_norm = normalize_text(text)
    found = []
    for kw in keywords:
        kw_norm = normalize_text(kw)
        if kw_norm and kw_norm in text_norm:
            found.append(kw)
    return list(dict.fromkeys(found))  # preserve order, dedupe


def detect_sector(text: str, sector_map: dict) -> Optional[str]:
    """Return the most likely sector based on keyword matches."""
    text_norm = normalize_text(text)
    scores = {}
    for sector, kws in sector_map.items():
        score = sum(1 for kw in kws if normalize_text(kw) in text_norm)
        if score > 0:
            scores[sector] = score
    return max(scores, key=scores.get) if scores else None


def detect_sectors_all(text: str, sector_map: dict) -> List[str]:
    """Return all matching sectors."""
    text_norm = normalize_text(text)
    sectors = []
    for sector, kws in sector_map.items():
        if any(normalize_text(kw) in text_norm for kw in kws):
            sectors.append(sector)
    return sectors


def detect_seniority(text: str, seniority_map: dict) -> str:
    text_norm = normalize_text(text)
    for level, kws in seniority_map.items():
        if any(normalize_text(kw) in text_norm for kw in kws):
            return level
    return "unknown"


def detect_location(text: str, locations: dict) -> Optional[str]:
    text_norm = normalize_text(text)
    for loc in locations.get("priority", []):
        if normalize_text(loc) in text_norm:
            return loc
    for loc in locations.get("secondary", []):
        if normalize_text(loc) in text_norm:
            return loc
    return None


def is_priority_location(location: str, priority_locations: List[str]) -> bool:
    if not location:
        return False
    loc_norm = normalize_text(location)
    return any(normalize_text(p) in loc_norm or loc_norm in normalize_text(p)
               for p in priority_locations)


def detect_signal_type(text: str, signal_patterns: dict) -> str:
    text_norm = normalize_text(text)
    for sig_type, patterns in signal_patterns.items():
        if any(normalize_text(p) in text_norm for p in patterns):
            return sig_type
    return "market_news"


def truncate(text: str, max_len: int = 500) -> str:
    if not text:
        return ""
    text = text.strip()
    return text[:max_len] + "…" if len(text) > max_len else text


def make_signal_id(url: str, title: str) -> str:
    raw = f"{url}|{title}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def clean_html(text: str) -> str:
    if not text:
        return ""
    clean = re.sub(r"<[^>]+>", " ", text)
    clean = re.sub(r"\s+", " ", clean)
    return clean.strip()
