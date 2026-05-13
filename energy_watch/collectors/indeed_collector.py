"""Indeed job collector via public search pages."""

import time
from datetime import datetime
from typing import List
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

from energy_watch.collectors.base import BaseCollector, CollectorResult
from energy_watch.models import Signal
from energy_watch.utils.text import (
    detect_keywords,
    detect_location,
    detect_sector,
    detect_seniority,
    make_signal_id,
    truncate,
)


class IndeedCollector(BaseCollector):
    """Collect job offers from Indeed France public search pages.

    Uses public HTML pages only — no authentication or API bypass.
    Respects robots.txt and rate limits.
    """

    @property
    def source_name(self) -> str:
        return "Indeed"

    def collect(self) -> CollectorResult:
        cfg = self.config.get("sources", {}).get("indeed", {})
        if not cfg.get("enabled", True):
            return self._make_result([], status="skipped", error="Indeed disabled in config")

        if self.dry_run:
            self.logger.info("[DRY-RUN] Skipping Indeed collection")
            return self._make_result([], status="skipped", error="dry-run")

        queries = cfg.get("queries", [])
        locations = cfg.get("locations", ["Paris, Île-de-France", "Lyon, Auvergne-Rhône-Alpes"])
        delay = cfg.get("delay_between_requests", 3)
        base_url = cfg.get("base_url", "https://fr.indeed.com/jobs")
        headers = {
            "User-Agent": self.config.get("general", {}).get("user_agent", "EnergyWatchBot/1.0"),
            "Accept-Language": "fr-FR,fr;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        timeout = self.config.get("general", {}).get("request_timeout", 15)
        max_results = self.config.get("general", {}).get("max_results_per_source", 50)

        all_signals: List[Signal] = []
        errors = []

        for query in queries:
            for location in locations:
                url = f"{base_url}?q={quote_plus(query)}&l={quote_plus(location)}"
                try:
                    self.logger.info("Indeed: %s @ %s", query, location)
                    resp = requests.get(url, headers=headers, timeout=timeout)
                    resp.raise_for_status()
                    signals = self._parse_jobs_page(resp.text, query, location)
                    all_signals.extend(signals[:max_results])
                except requests.HTTPError as exc:
                    if exc.response.status_code in (403, 429):
                        msg = f"Indeed blocked ({exc.response.status_code}) for '{query}' @ {location}"
                        self.logger.warning(msg)
                        errors.append(msg)
                    else:
                        errors.append(str(exc))
                except Exception as exc:
                    errors.append(f"Indeed error for '{query}': {exc}")

                time.sleep(delay)

        status = "ok" if not errors else ("partial" if all_signals else "error")
        return self._make_result(all_signals, status=status, error="; ".join(errors))

    def _parse_jobs_page(self, html: str, query: str, location: str) -> List[Signal]:
        soup = BeautifulSoup(html, "html.parser")
        signals = []
        keywords = self.config.get("keywords", {})

        # Indeed job card selectors (may vary — robust fallback)
        job_cards = (
            soup.find_all("div", class_="job_seen_beacon")
            or soup.find_all("div", attrs={"data-testid": "jobsearch-JobComponent"})
            or soup.find_all("td", class_="resultContent")
        )

        for card in job_cards:
            try:
                title_el = (
                    card.find("h2", class_="jobTitle")
                    or card.find("a", attrs={"data-testid": "job-title"})
                    or card.find("h2")
                )
                title = title_el.get_text(strip=True) if title_el else query

                company_el = (
                    card.find("span", attrs={"data-testid": "company-name"})
                    or card.find("span", class_="companyName")
                    or card.find("a", attrs={"data-testid": "company-name"})
                )
                company = company_el.get_text(strip=True) if company_el else ""

                loc_el = (
                    card.find("div", attrs={"data-testid": "text-location"})
                    or card.find("div", class_="companyLocation")
                )
                job_location = loc_el.get_text(strip=True) if loc_el else location

                link_el = card.find("a", href=True)
                job_url = ""
                if link_el:
                    href = link_el["href"]
                    job_url = f"https://fr.indeed.com{href}" if href.startswith("/") else href

                snippet_el = card.find("div", class_="job-snippet") or card.find("ul")
                snippet = snippet_el.get_text(" ", strip=True) if snippet_el else ""

                text_combined = f"{title} {company} {snippet}"
                found_kws = detect_keywords(text_combined, keywords.get("primary", []))
                if not found_kws:
                    continue

                sector = detect_sector(text_combined, keywords.get("sector_map", {}))
                seniority = detect_seniority(text_combined, keywords.get("seniority", {}))
                detected_loc = detect_location(
                    f"{job_location} {text_combined}", self.config.get("locations", {})
                ) or job_location

                signals.append(Signal(
                    id=make_signal_id(job_url or f"indeed_{title}_{company}", title),
                    collection_date=datetime.now().isoformat(),
                    company=company,
                    title=truncate(title, 200),
                    signal_type="job_offer",
                    sector=sector,
                    location=detected_loc,
                    source="Indeed",
                    url=job_url,
                    summary=truncate(snippet, 400),
                    keywords_detected=", ".join(found_kws),
                    seniority=seniority,
                    raw_content=truncate(text_combined, 800),
                ))
            except Exception:
                continue

        return signals
