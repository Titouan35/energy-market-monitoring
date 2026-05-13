"""Main orchestrator — runs all collectors and produces the report."""

import logging
from typing import List

from energy_watch.collectors.apec_collector import APECCollector
from energy_watch.collectors.base import CollectorResult
from energy_watch.collectors.career_opportunities_collector import CareerOpportunitiesCollector
from energy_watch.collectors.company_careers_collector import CompanyCareersCollector
from energy_watch.collectors.indeed_collector import IndeedCollector
from energy_watch.collectors.mock_data import generate_mock_signals
from energy_watch.collectors.rss_collector import RSSCollector
from energy_watch.collectors.wtj_collector import WTJCollector
from energy_watch.export.excel_exporter import export_excel
from energy_watch.models import Signal
from energy_watch.scoring.scorer import SignalScorer
from energy_watch.storage.database import SignalDB, deduplicate_in_memory, export_to_csv
from energy_watch.utils.config_loader import load_config
from energy_watch.utils.logger import setup_logger


class EnergyWatchOrchestrator:
    """Coordinates collection, scoring, storage and export."""

    def __init__(self, config_path: str = None, dry_run: bool = False, use_mock: bool = False):
        self.config = load_config(config_path)
        # CLI dry_run flag overrides config
        if dry_run:
            self.config.setdefault("general", {})["dry_run"] = True
        self.dry_run = self.config.get("general", {}).get("dry_run", False)
        self.use_mock = use_mock

        log_cfg = self.config.get("general", {})
        self.logger = setup_logger(
            "EnergyWatch",
            log_file=log_cfg.get("log_file", "logs/energy_watch.log"),
            level=log_cfg.get("log_level", "INFO"),
        )

    def run(self, output_path: str = None) -> str:
        """Execute the full pipeline and return path to generated Excel file."""
        self.logger.info("=" * 60)
        self.logger.info("Energy Market Watch — Démarrage")
        if self.dry_run:
            self.logger.info("MODE DRY-RUN activé")
        if self.use_mock:
            self.logger.info("MODE MOCK activé — données de test utilisées")

        # Step 1 — Collect
        all_signals, logs = self._collect()

        # Step 2 — Deduplicate in memory
        before = len(all_signals)
        all_signals = deduplicate_in_memory(all_signals)
        after = len(all_signals)
        self.logger.info("Déduplication : %d → %d signaux (%d doublons supprimés)",
                         before, after, before - after)

        if not all_signals:
            self.logger.warning("Aucun signal collecté. Vérifier les sources et les mots-clés.")
            return ""

        # Step 3 — Score
        self.logger.info("Calcul des scores pour %d signaux…", len(all_signals))
        scorer = SignalScorer(self.config)
        all_signals = scorer.score_all(all_signals)

        # Step 4 — Persist
        db_path = self.config.get("storage", {}).get("db_path", "data/energy_watch.db")
        csv_path = self.config.get("storage", {}).get("csv_export_path", "data/raw_signals.csv")

        if not self.dry_run:
            db = SignalDB(db_path)
            inserted, skipped = db.save_signals(all_signals)
            db.close()
            self.logger.info("Base de données : %d insérés, %d ignorés (déjà présents)", inserted, skipped)
            export_to_csv(all_signals, csv_path)
            self.logger.info("Export CSV : %s", csv_path)
        else:
            self.logger.info("[DRY-RUN] Stockage ignoré.")

        # Step 5 — Export Excel
        self.logger.info("Génération du fichier Excel…")
        excel_path = export_excel(all_signals, logs, self.config, output_path)
        self.logger.info("Fichier Excel généré : %s", excel_path)

        # Step 6 — Summary
        self._print_summary(all_signals, excel_path)

        return excel_path

    def _collect(self) -> tuple[List[Signal], List[dict]]:
        """Run all collectors and return (signals, logs)."""
        all_signals: List[Signal] = []
        logs: List[dict] = []

        if self.use_mock:
            self.logger.info("Génération des données mock…")
            mock_signals = generate_mock_signals()
            all_signals.extend(mock_signals)
            logs.append({
                "source": "Mock Data",
                "status": "ok",
                "results_count": len(mock_signals),
                "error_message": "Données de test (--mock)",
            })
            return all_signals, logs

        collectors = [
            RSSCollector(self.config, self.dry_run),
            CareerOpportunitiesCollector(self.config, self.dry_run),
            IndeedCollector(self.config, self.dry_run),
            WTJCollector(self.config, self.dry_run),
            APECCollector(self.config, self.dry_run),
        ]

        for collector in collectors:
            self.logger.info("Collecte : %s…", collector.source_name)
            try:
                result: CollectorResult = collector.collect()
                all_signals.extend(result.signals)
                logs.append({
                    "source": result.source_name,
                    "status": result.status,
                    "results_count": result.results_count,
                    "error_message": result.error_message,
                })
                self.logger.info(
                    "  → %s : %d signaux [%s]",
                    result.source_name, result.results_count, result.status,
                )
            except Exception as exc:
                self.logger.error("Erreur critique dans %s : %s", collector.source_name, exc)
                logs.append({
                    "source": collector.source_name,
                    "status": "error",
                    "results_count": 0,
                    "error_message": str(exc),
                })

        # If real sources returned nothing, auto-add mock as fallback
        if not all_signals:
            self.logger.warning(
                "Aucun signal réel collecté — ajout des données mock comme fallback."
            )
            mock_signals = generate_mock_signals()
            all_signals.extend(mock_signals)
            logs.append({
                "source": "Mock Data (fallback)",
                "status": "ok",
                "results_count": len(mock_signals),
                "error_message": "Fallback automatique — sources réelles vides",
            })

        return all_signals, logs

    def _print_summary(self, signals: List[Signal], excel_path: str):
        top_career = sorted(signals, key=lambda s: s.score_career, reverse=True)[:3]
        top_market = sorted(signals, key=lambda s: s.score_market, reverse=True)[:3]

        self.logger.info("=" * 60)
        self.logger.info("RÉSUMÉ — %d signaux traités", len(signals))
        self.logger.info("Top opportunités carrière :")
        for s in top_career:
            self.logger.info("  [%.1f] %s — %s", s.score_career, s.company or "?", s.title[:60])
        self.logger.info("Top signaux marché :")
        for s in top_market:
            self.logger.info("  [%.1f] %s — %s", s.score_market, s.company or "?", s.title[:60])
        self.logger.info("Fichier Excel : %s", excel_path)
        self.logger.info("=" * 60)
