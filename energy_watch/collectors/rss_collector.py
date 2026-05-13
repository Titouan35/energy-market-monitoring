"""RSS / Google News feed collector — uses stdlib xml.etree (no feedparser dep)."""

import time
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import List

import requests

from energy_watch.collectors.base import BaseCollector, CollectorResult
from energy_watch.models import Signal
from energy_watch.utils.text import (
    clean_html,
    detect_keywords,
    detect_location,
    detect_sector,
    detect_seniority,
    detect_signal_type,
    make_signal_id,
    truncate,
)


class RSSCollector(BaseCollector):
    """Collect signals from RSS feeds (Google News, Enerzine, PV Tech, etc.)."""

    @property
    def source_name(self) -> str:
        return "RSS/News"

    def collect(self) -> CollectorResult:
        cfg = self.config.get("sources", {}).get("rss_feeds", {})
        if not cfg.get("enabled", True):
            return self._make_result([], status="skipped", error="RSS disabled in config")

        feeds = cfg.get("feeds", [])
        all_signals: List[Signal] = []
        errors = []

        for feed_cfg in feeds:
            name = feed_cfg.get("name", "unknown")
            url = feed_cfg.get("url", "")
            if not url:
                continue
            if self.dry_run:
                self.logger.info("[DRY-RUN] Skipping RSS feed: %s", name)
                continue

            try:
                self.logger.info("Fetching RSS: %s", name)
                headers = {"User-Agent": self.config.get("general", {}).get("user_agent", "EnergyWatchBot/1.0")}
                timeout = self.config.get("general", {}).get("request_timeout", 15)
                resp = requests.get(url, headers=headers, timeout=timeout)
                resp.raise_for_status()
                entries = self._parse_rss_xml(resp.text)

                for entry in entries[:self.config.get("general", {}).get("max_results_per_source", 50)]:
                    sig = self._parse_entry(entry, name)
                    if sig:
                        all_signals.append(sig)

                time.sleep(1)

            except Exception as exc:
                msg = f"Error fetching {name}: {exc}"
                self.logger.warning(msg)
                errors.append(msg)

        status = "ok" if not errors else ("partial" if all_signals else "error")
        return self._make_result(all_signals, status=status, error="; ".join(errors))

    def _parse_rss_xml(self, xml_text: str) -> List[dict]:
        """Parse RSS/Atom XML and return list of entry dicts."""
        entries = []
        try:
            # Strip XML declaration issues
            xml_text = xml_text.strip()
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return entries

        ns = {
            "atom": "http://www.w3.org/2005/Atom",
            "dc": "http://purl.org/dc/elements/1.1/",
            "media": "http://search.yahoo.com/mrss/",
        }

        # RSS 2.0
        items = root.findall(".//item")
        for item in items:
            entry = {
                "title": (item.findtext("title") or "").strip(),
                "link": (item.findtext("link") or "").strip(),
                "summary": (item.findtext("description") or "").strip(),
                "published": item.findtext("pubDate") or item.findtext("dc:date", namespaces=ns) or "",
            }
            entries.append(entry)

        # Atom
        if not items:
            atom_entries = root.findall("atom:entry", ns) or root.findall("{http://www.w3.org/2005/Atom}entry")
            for ae in atom_entries:
                link_el = ae.find("atom:link[@rel='alternate']", ns) or ae.find("atom:link", ns)
                entry = {
                    "title": (ae.findtext("atom:title", namespaces=ns) or ae.findtext("title") or "").strip(),
                    "link": (link_el.get("href") if link_el is not None else ae.findtext("atom:id", namespaces=ns) or ""),
                    "summary": (ae.findtext("atom:summary", namespaces=ns) or ae.findtext("atom:content", namespaces=ns) or "").strip(),
                    "published": ae.findtext("atom:published", namespaces=ns) or ae.findtext("atom:updated", namespaces=ns) or "",
                }
                entries.append(entry)

        return entries

    def _parse_entry(self, entry: dict, feed_name: str) -> Signal | None:
        title = clean_html(entry.get("title", "") or "")
        summary_raw = clean_html(entry.get("summary", "") or "")
        url = entry.get("link", "") or ""
        text_combined = f"{title} {summary_raw}"

        keywords = self.config.get("keywords", {})
        all_kws = keywords.get("primary", [])
        found_kws = detect_keywords(text_combined, all_kws)
        if not found_kws:
            return None

        # Parse publication date
        pub_date = None
        pub_str = entry.get("published", "")
        if pub_str:
            try:
                pub_date = parsedate_to_datetime(pub_str).isoformat()
            except Exception:
                pub_date = pub_str

        sector = detect_sector(text_combined, keywords.get("sector_map", {}))
        location = detect_location(text_combined, self.config.get("locations", {}))
        seniority = detect_seniority(text_combined, keywords.get("seniority", {}))
        signal_type = detect_signal_type(text_combined, keywords.get("signal_patterns", {}))

        # Infer signal type from title if still generic
        if signal_type == "market_news":
            for funding_kw in ["levée de fonds", "funding", "raise", "série", "serie"]:
                if funding_kw in title.lower():
                    signal_type = "funding"
                    break
            for expand_kw in ["ouverture", "launch", "lancement", "expansion"]:
                if expand_kw in title.lower():
                    signal_type = "activity_launch"
                    break
            for partner_kw in ["partenariat", "partnership", "accord", "acquisition"]:
                if partner_kw in title.lower():
                    signal_type = "partnership"
                    break

        company = self._extract_company(title, summary_raw, feed_name)

        return Signal(
            id=make_signal_id(url, title),
            collection_date=datetime.now().isoformat(),
            publication_date=pub_date,
            company=company,
            title=truncate(title, 200),
            signal_type=signal_type,
            sector=sector,
            location=location,
            source=feed_name,
            url=url,
            summary=truncate(summary_raw, 500),
            keywords_detected=", ".join(found_kws),
            seniority=seniority,
            raw_content=truncate(text_combined, 1000),
        )

    def _extract_company(self, title: str, summary: str, feed_name: str) -> str:
        # Try to extract company from title patterns like "CompanyName recrute/annonce"
        import re
        patterns = [
            r"^([A-Z][A-Za-zÀ-ÿ\s&\-\.]+?)\s+(?:recrute|annonce|lance|ouvre|lève|signe|présente)",
            r"^([A-Z][A-Za-zÀ-ÿ\s&\-\.]+?)\s*[-–:]",
        ]
        for pattern in patterns:
            match = re.match(pattern, title)
            if match:
                candidate = match.group(1).strip()
                if 2 < len(candidate) < 50:
                    return candidate
        return ""
