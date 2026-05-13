#!/usr/bin/env python3
"""
Energy Market Watch — Point d'entrée principal.

Usage:
    python main.py                          # Collecte réelle
    python main.py --dry-run               # Simulation sans écriture
    python main.py --mock                  # Données de test uniquement
    python main.py --mock --output foo.xlsx  # Fichier de sortie personnalisé
    python main.py --config path/to/config.yaml
"""

import argparse
import sys

from energy_watch.orchestrator import EnergyWatchOrchestrator


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Energy Market Watch — Veille marché BESS / Flexibilité / Trading / Datacenter",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Mode simulation : collecte sans écriture en base ni disque",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Utiliser uniquement des données de test (pas de requêtes réseau)",
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Chemin vers le fichier de configuration YAML (défaut : energy_watch/config.yaml)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Chemin de sortie pour le fichier Excel (défaut : output/energy_watch_report_<date>.xlsx)",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    orchestrator = EnergyWatchOrchestrator(
        config_path=args.config,
        dry_run=args.dry_run,
        use_mock=args.mock,
    )
    excel_path = orchestrator.run(output_path=args.output)
    if excel_path:
        print(f"\n✅ Rapport généré : {excel_path}")
        sys.exit(0)
    else:
        print("\n⚠️  Aucun fichier généré. Vérifiez les logs.")
        sys.exit(1)


if __name__ == "__main__":
    main()
