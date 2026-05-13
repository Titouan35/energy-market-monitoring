"""Welcome to the Jungle collector via public search API."""

import time
from datetime import datetime
from typing import List
from urllib.parse import quote_plus

import requests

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


class WTJCollector(BaseCollector):
    """Welcome to the Jungle jobs via their public search API."""

    WTJ_SEARCH_API = "https://api.welcometothejungle.com/api/v1/jobs"

    @property
    def source_name(self) -> str:
        return "Welcome to the Jungle"

    def collect(self) -> CollectorResult:
        cfg = self.config.get("sources", {}).get("welcome_to_jungle", {})
        if not cfg.get("enabled", True):
            return self._make_result([], status="skipped", error="WTJ disabled in config")

        if self.dry_run:
            self.logger.info("[DRY-RUN] Skipping WTJ collection")
            return self._make_result([], status="skipped", error="dry-run")

        queries = cfg.get("queries", [])
        locations = cfg.get("locations", ["Lyon", "Paris"])
        delay = cfg.get("delay_between_requests", 3)
        timeout = self.config.get("general", {}).get("request_timeout", 15)
        max_results = self.config.get("general", {}).get("max_results_per_source", 50)
        headers = {
            "User-Agent": self.config.get("general", {}).get("user_agent", "EnergyWatchBot/1.0"),
            "Accept": "application/json",
        }

        all_signals: List[Signal] = []
        errors = []

        for query in queries:
            for location in locations:
                try:
                    self.logger.info("WTJ: %s @ %s", query, location)
                    params = {
                        "query": query,
                        "contract_type[]": "FULL_TIME",
                        "i18n_locales[]": "fr",
                        "page": 1,
                        "per_page": min(max_results, 20),
                        "location": location,
                    }
                    resp = requests.get(
                        self.WTJ_SEARCH_API, params=params, headers=headers, timeout=timeout
                    )

                    if resp.status_code in (403, 429):
                        msg = f"WTJ blocked ({resp.status_code}) for '{query}'"
                        self.logger.warning(msg)
                        errors.append(msg)
                        time.sleep(delay * 2)
                        continue

                    resp.raise_for_status()
                    data = resp.json()
                    jobs = data.get("jobs", []) or data.get("data", []) or []
                    signals = self._parse_jobs(jobs, location)
                    all_signals.extend(signals)

                except Exception as exc:
                    errors.append(f"WTJ error for '{query}' @ {location}: {exc}")

                time.sleep(delay)

        status = "ok" if not errors else ("partial" if all_signals else "error")
        return self._make_result(all_signals, status=status, error="; ".join(errors))

    def _parse_jobs(self, jobs: list, fallback_location: str) -> List[Signal]:
        signals = []
        keywords = self.config.get("keywords", {})

        for job in jobs:
            try:
                title = job.get("name", "") or job.get("title", "") or ""
                company = (
                    (job.get("organization") or {}).get("name", "")
                    or job.get("company_name", "")
                    or ""
                )
                description = job.get("description", "") or job.get("content", "") or ""
                slug = job.get("slug", "") or job.get("reference", "")
                job_url = (
                    job.get("url", "")
                    or (f"https://www.welcometothejungle.com/fr/companies/{slug}/jobs" if slug else "")
                )

                office = job.get("office") or {}
                city = (
                    office.get("city", "")
                    or (job.get("location") or {}).get("city", "")
                    or fallback_location
                )

                text_combined = f"{title} {company} {description[:500]}"
                found_kws = detect_keywords(text_combined, keywords.get("primary", []))
                if not found_kws:
                    continue

                sector = detect_sector(text_combined, keywords.get("sector_map", {}))
                seniority = detect_seniority(text_combined, keywords.get("seniority", {}))
                detected_loc = detect_location(
                    f"{city} {text_combined}", self.config.get("locations", {})
                ) or city

                signals.append(Signal(
                    id=make_signal_id(job_url or title, title),
                    collection_date=datetime.now().isoformat(),
                    publication_date=job.get("published_at") or job.get("created_at"),
                    company=company,
                    title=truncate(title, 200),
                    signal_type="job_offer",
                    sector=sector,
                    location=detected_loc,
                    source="Welcome to the Jungle",
                    url=job_url,
                    summary=truncate(description, 400),
                    keywords_detected=", ".join(found_kws),
                    seniority=seniority,
                    raw_content=truncate(text_combined, 800),
                ))
            except Exception:
                continue

        return signals
