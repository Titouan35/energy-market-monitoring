"""Dedicated career opportunities collector — scrapes and aggregates job opportunities."""

import time
from datetime import datetime
from typing import List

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


class CareerOpportunitiesCollector(BaseCollector):
    """Collect career opportunities from company websites and job listing pages."""

    @property
    def source_name(self) -> str:
        return "Career Opportunities"

    def collect(self) -> CollectorResult:
        cfg = self.config.get("sources", {}).get("career_opportunities", {})
        if not cfg.get("enabled", True):
            return self._make_result([], status="skipped", error="Career opportunities disabled")

        if self.dry_run:
            self.logger.info("[DRY-RUN] Skipping career opportunities collection")
            return self._make_result([], status="skipped", error="dry-run")

        all_signals: List[Signal] = []
        errors = []
        keywords = self.config.get("keywords", {})
        # Use shorter timeout for career pages to not block the entire collection
        timeout = min(5, self.config.get("general", {}).get("request_timeout", 15) // 2)
        headers = {
            "User-Agent": self.config.get("general", {}).get("user_agent", "EnergyWatchBot/1.0"),
            "Accept-Language": "fr-FR,fr;q=0.9",
        }

        # Collect from company job pages
        companies = cfg.get("companies", [])
        delay = cfg.get("delay_between_requests", 1)  # Shorter delay to not block

        for company_cfg in companies:
            name = company_cfg.get("name", "")
            careers_page = company_cfg.get("careers_url", "")
            keywords_filter = company_cfg.get("keywords", [])

            if not careers_page:
                continue

            try:
                self.logger.info("Checking careers for %s…", name)
                resp = requests.get(careers_page, headers=headers, timeout=timeout)

                if resp.status_code in (403, 404, 429):
                    self.logger.debug("%s careers unavailable (%d)", name, resp.status_code)
                    continue

                resp.raise_for_status()
                signals = self._parse_career_page(resp.text, name, careers_page, keywords_filter, keywords)
                all_signals.extend(signals)
                if signals:
                    self.logger.info("  ✓ %d opportunities from %s", len(signals), name)

            except requests.Timeout:
                self.logger.debug("%s careers timed out", name)
            except requests.ConnectionError:
                self.logger.debug("%s careers unreachable", name)
            except Exception as exc:
                self.logger.debug("Error from %s careers: %s", name, str(exc)[:50])

            if delay > 0:
                time.sleep(delay)

        # Status is "ok" even if no signals found — collection completed without blocking
        status = "ok" if len(companies) > 0 else "skipped"
        return self._make_result(all_signals, status=status, error="")

    def _parse_career_page(self, html: str, company: str, base_url: str, filter_keywords: List[str], all_keywords: dict) -> List[Signal]:
        """Parse career page and extract job postings."""
        soup = BeautifulSoup(html, "html.parser")
        signals = []

        # Look for job listing sections with various selectors
        job_selectors = [
            ("div", {"class": lambda x: x and "job" in x.lower()}),
            ("div", {"data-testid": lambda x: x and "job" in x.lower()}),
            ("li", {"class": lambda x: x and "job" in x.lower()}),
            ("article", {}),
            ("div", {"class": lambda x: x and ("vacancy" in x.lower() or "position" in x.lower())}),
        ]

        found_jobs = []
        for tag, attrs in job_selectors:
            elements = soup.find_all(tag, attrs=attrs)
            found_jobs.extend(elements)

        # Extract unique job titles and links
        seen_titles = set()
        for job_el in found_jobs[:50]:
            # Try to find title and link
            title_el = job_el.find("h2") or job_el.find("h3") or job_el.find("a")
            if not title_el:
                continue

            title = title_el.get_text(strip=True)
            if not title or title in seen_titles:
                continue
            seen_titles.add(title)

            # Get URL if available
            link_el = job_el.find("a", href=True)
            job_url = link_el["href"] if link_el else base_url

            # Detect keywords from title and surrounding text
            text = f"{title} {company} {job_el.get_text()}"
            primary_kws = all_keywords.get("primary", [])
            combined_kws = primary_kws + filter_keywords

            found_kws = detect_keywords(text, combined_kws)
            if not found_kws and filter_keywords:
                # If no primary keywords, check if any filter keywords match
                if not any(kw.lower() in text.lower() for kw in filter_keywords):
                    continue

            sector = detect_sector(text, all_keywords.get("sector_map", {}))
            seniority = detect_seniority(text, all_keywords.get("seniority", {}))
            location = detect_location(text, self.config.get("locations", {})) or ""

            signals.append(Signal(
                id=make_signal_id(job_url, title),
                collection_date=datetime.now().isoformat(),
                company=company,
                title=truncate(title, 200),
                signal_type="job_offer",
                sector=sector,
                location=location,
                source=f"Career Opportunities ({company})",
                url=job_url,
                summary=truncate(title, 400),
                keywords_detected=", ".join(found_kws) if found_kws else ", ".join(filter_keywords[:3]),
                seniority=seniority,
                raw_content=truncate(text, 800),
            ))

        return signals
