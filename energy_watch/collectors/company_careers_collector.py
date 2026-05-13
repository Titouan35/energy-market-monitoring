"""Company careers page collector — scrapes public job pages."""

import time
from datetime import datetime
from typing import List
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from energy_watch.collectors.base import BaseCollector, CollectorResult
from energy_watch.models import Signal
from energy_watch.utils.text import (
    clean_html,
    detect_keywords,
    detect_location,
    detect_sector,
    detect_seniority,
    make_signal_id,
    truncate,
)


class CompanyCareersCollector(BaseCollector):
    """Scrape public careers pages of key energy companies."""

    @property
    def source_name(self) -> str:
        return "Company Careers"

    def collect(self) -> CollectorResult:
        cfg = self.config.get("sources", {}).get("company_careers", {})
        if not cfg.get("enabled", True):
            return self._make_result([], status="skipped", error="Company careers disabled")

        if self.dry_run:
            self.logger.info("[DRY-RUN] Skipping company careers collection")
            return self._make_result([], status="skipped", error="dry-run")

        companies = cfg.get("companies", [])
        delay = cfg.get("delay_between_requests", 4)
        timeout = self.config.get("general", {}).get("request_timeout", 15)
        headers = {
            "User-Agent": self.config.get("general", {}).get("user_agent", "EnergyWatchBot/1.0"),
            "Accept-Language": "fr-FR,fr;q=0.9",
        }

        all_signals: List[Signal] = []
        errors = []

        for company_cfg in companies:
            name = company_cfg.get("name", "")
            url = company_cfg.get("careers_url", "")
            kws = company_cfg.get("keywords", [])

            if not url:
                continue

            try:
                self.logger.info("Careers: %s", name)
                resp = requests.get(url, headers=headers, timeout=timeout)
                if resp.status_code in (403, 404, 429):
                    msg = f"{name} careers blocked ({resp.status_code})"
                    self.logger.warning(msg)
                    errors.append(msg)
                    continue

                resp.raise_for_status()
                signals = self._parse_careers_page(resp.text, name, url, kws)
                all_signals.extend(signals)

            except Exception as exc:
                errors.append(f"Error scraping {name} careers: {exc}")

            time.sleep(delay)

        status = "ok" if not errors else ("partial" if all_signals else "error")
        return self._make_result(all_signals, status=status, error="; ".join(errors))

    def _parse_careers_page(
        self, html: str, company: str, base_url: str, company_kws: List[str]
    ) -> List[Signal]:
        soup = BeautifulSoup(html, "html.parser")
        signals = []
        keywords = self.config.get("keywords", {})
        all_kws = keywords.get("primary", []) + company_kws

        # Generic job link detection
        job_links = []
        for a in soup.find_all("a", href=True):
            href = a["href"]
            link_text = a.get_text(strip=True)
            combined = f"{href} {link_text}".lower()
            if any(k in combined for k in ["job", "emploi", "career", "poste", "offre", "recrutement"]):
                full_url = urljoin(base_url, href)
                job_links.append((link_text, full_url))

        # Fallback: extract text blocks that contain keywords
        if not job_links:
            for el in soup.find_all(["h1", "h2", "h3", "li", "p"]):
                text = el.get_text(strip=True)
                found_kws = detect_keywords(text, all_kws)
                if found_kws:
                    link_el = el.find("a", href=True) or el.find_parent("a")
                    url_found = ""
                    if link_el and link_el.get("href"):
                        url_found = urljoin(base_url, link_el["href"])
                    signals.append(self._make_signal(text, company, url_found or base_url, found_kws))

        for link_text, job_url in job_links[:30]:
            found_kws = detect_keywords(f"{link_text} {company}", all_kws)
            if found_kws:
                signals.append(self._make_signal(link_text, company, job_url, found_kws))

        return signals

    def _make_signal(self, title: str, company: str, url: str, found_kws: List[str]) -> Signal:
        keywords = self.config.get("keywords", {})
        text = f"{title} {company}"
        sector = detect_sector(text, keywords.get("sector_map", {}))
        seniority = detect_seniority(text, keywords.get("seniority", {}))
        location = detect_location(text, self.config.get("locations", {}))

        return Signal(
            id=make_signal_id(url, title),
            collection_date=datetime.now().isoformat(),
            company=company,
            title=truncate(title, 200),
            signal_type="job_offer",
            sector=sector,
            location=location,
            source=f"Company Careers ({company})",
            url=url,
            summary=truncate(title, 400),
            keywords_detected=", ".join(found_kws),
            seniority=seniority,
            raw_content=truncate(text, 800),
        )
