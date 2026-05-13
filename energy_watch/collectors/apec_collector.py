"""APEC collector via public search API."""

import time
from datetime import datetime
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
    make_signal_id,
    truncate,
)


class APECCollector(BaseCollector):
    """Collect cadre job offers from APEC public API."""

    APEC_API = "https://www.apec.fr/cms/webservices/rechercheApec/query"

    @property
    def source_name(self) -> str:
        return "APEC"

    def collect(self) -> CollectorResult:
        cfg = self.config.get("sources", {}).get("apec", {})
        if not cfg.get("enabled", True):
            return self._make_result([], status="skipped", error="APEC disabled in config")

        if self.dry_run:
            self.logger.info("[DRY-RUN] Skipping APEC collection")
            return self._make_result([], status="skipped", error="dry-run")

        queries = cfg.get("queries", [])
        delay = cfg.get("delay_between_requests", 2)
        api_url = cfg.get("api_url", self.APEC_API)
        timeout = self.config.get("general", {}).get("request_timeout", 15)
        max_results = self.config.get("general", {}).get("max_results_per_source", 50)

        all_signals: List[Signal] = []
        errors = []

        for query in queries:
            try:
                self.logger.info("APEC: %s", query)
                params = {
                    "motsCles": query,
                    "nbParPage": min(max_results, 30),
                    "debut": 0,
                }
                headers = {
                    "User-Agent": self.config.get("general", {}).get("user_agent", "EnergyWatchBot/1.0"),
                    "Accept": "application/json",
                    "Referer": "https://www.apec.fr/",
                }
                resp = requests.get(api_url, params=params, headers=headers, timeout=timeout)

                if resp.status_code in (403, 429):
                    msg = f"APEC blocked ({resp.status_code}) for '{query}'"
                    self.logger.warning(msg)
                    errors.append(msg)
                    time.sleep(delay * 3)
                    continue

                resp.raise_for_status()
                data = resp.json()
                results = (
                    data.get("resultats", [])
                    or data.get("data", {}).get("resultats", [])
                    or []
                )
                signals = self._parse_results(results)
                all_signals.extend(signals)

            except Exception as exc:
                errors.append(f"APEC error for '{query}': {exc}")

            time.sleep(delay)

        status = "ok" if not errors else ("partial" if all_signals else "error")
        return self._make_result(all_signals, status=status, error="; ".join(errors))

    def _parse_results(self, results: list) -> List[Signal]:
        signals = []
        keywords = self.config.get("keywords", {})

        for item in results:
            try:
                title = item.get("intitule", "") or item.get("libelle", "") or ""
                company = (item.get("entreprise") or {}).get("nom", "") or item.get("nomEntreprise", "") or ""
                description = clean_html(item.get("texteHtml", "") or item.get("description", "") or "")
                city = (item.get("lieu") or {}).get("libelleLieu", "") or item.get("lieu", "") or ""
                item_id = str(item.get("numeroOffre", "") or item.get("id", ""))
                job_url = (
                    f"https://www.apec.fr/candidat/recherche-emploi.html/emploi/detail-offre/{item_id}"
                    if item_id else ""
                )
                pub_date = item.get("datePublication", "") or item.get("dateCreation", "")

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
                    publication_date=pub_date,
                    company=company,
                    title=truncate(title, 200),
                    signal_type="job_offer",
                    sector=sector,
                    location=detected_loc,
                    source="APEC",
                    url=job_url,
                    summary=truncate(description, 400),
                    keywords_detected=", ".join(found_kws),
                    seniority=seniority,
                    raw_content=truncate(text_combined, 800),
                ))
            except Exception:
                continue

        return signals
