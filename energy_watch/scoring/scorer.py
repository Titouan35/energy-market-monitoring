"""Scoring engine for energy market signals."""

from typing import List

from energy_watch.models import Signal
from energy_watch.utils.text import normalize_text, is_priority_location


class SignalScorer:
    """Compute career, recruitment intensity, and market scores for signals."""

    def __init__(self, config: dict):
        self.config = config
        self.scoring_cfg = config.get("scoring", {})
        self.weights = self.scoring_cfg.get("weights", {
            "career_opportunity": 0.45,
            "recruitment_intensity": 0.25,
            "market_signal": 0.30,
        })
        self.career_cfg = self.scoring_cfg.get("career_opportunity", {})
        self.recruit_cfg = self.scoring_cfg.get("recruitment_intensity", {})
        self.market_cfg = self.scoring_cfg.get("market_signal", {})

        self.priority_locations = config.get("locations", {}).get("priority", [])
        self.secondary_locations = config.get("locations", {}).get("secondary", [])
        self.keywords = config.get("keywords", {})

    def score_all(self, signals: List[Signal]) -> List[Signal]:
        """Score all signals, also applies company-level intensity scoring."""
        # First pass: individual scores
        for sig in signals:
            sig.score_career = self._score_career(sig)
            sig.score_market = self._score_market(sig)

        # Second pass: recruitment intensity (needs all signals for same company)
        company_counts = self._count_company_signals(signals)
        for sig in signals:
            sig.score_recruitment = self._score_recruitment(sig, company_counts)

        # Third pass: global score + AI comment + action
        for sig in signals:
            sig.score_global = self._compute_global(sig)
            sig.ai_comment = self._generate_comment(sig)
            sig.recommended_action = self._recommend_action(sig)

        return signals

    # ── Career opportunity score ──────────────────────────────────────────────

    def _score_career(self, sig: Signal) -> float:
        score = 3.0  # baseline

        text = normalize_text(f"{sig.title} {sig.summary} {sig.raw_content}")

        # Location bonus
        if is_priority_location(sig.location or "", self.priority_locations):
            score += self.career_cfg.get("location_priority_bonus", 2)
        elif is_priority_location(sig.location or "", self.secondary_locations):
            score += self.career_cfg.get("location_secondary_bonus", 1)

        # Seniority
        if sig.seniority == "senior":
            score += self.career_cfg.get("senior_role_bonus", 2)
        elif sig.seniority == "junior":
            score -= 1

        # Career role keywords
        career_roles = self.keywords.get("career_roles", [])
        if any(normalize_text(r) in text for r in career_roles):
            score += self.career_cfg.get("career_role_bonus", 2)

        # Sector bonuses
        sector_bonuses = {
            "BESS": self.career_cfg.get("bess_sector_bonus", 1),
            "Flexibilité": self.career_cfg.get("flexibility_sector_bonus", 1),
            "Trading": self.career_cfg.get("trading_sector_bonus", 1),
            "Datacenter": self.career_cfg.get("datacenter_sector_bonus", 0.5),
            "Agrégation": self.career_cfg.get("bess_sector_bonus", 1),
        }
        if sig.sector in sector_bonuses:
            score += sector_bonuses[sig.sector]

        # Growth signals
        growth_kws = ["croissance", "scale-up", "en croissance", "growing", "expansion", "hypercroissance"]
        if any(kw in text for kw in growth_kws):
            score += self.career_cfg.get("growing_company_bonus", 1.5)

        # Not a job offer → lower career relevance
        if sig.signal_type not in ("job_offer", "recruitment_post", "mass_recruitment", "team_creation"):
            score -= 1.5

        return round(min(max(score, 0.0), 10.0), 1)

    # ── Recruitment intensity score ───────────────────────────────────────────

    def _count_company_signals(self, signals: List[Signal]) -> dict:
        counts = {}
        for sig in signals:
            if sig.company:
                key = normalize_text(sig.company)
                counts[key] = counts.get(key, 0) + 1
        return counts

    def _score_recruitment(self, sig: Signal, company_counts: dict) -> float:
        score = 2.0
        text = normalize_text(f"{sig.title} {sig.summary} {sig.raw_content}")

        company_key = normalize_text(sig.company or "")
        company_signal_count = company_counts.get(company_key, 1)

        if company_signal_count >= 3:
            score += self.recruit_cfg.get("multi_offer_same_company_bonus", 3)
        elif company_signal_count == 2:
            score += 1.5

        scale_kws = ["scale-up", "structuration", "structurer", "scaling", "croissance", "hypercroissance"]
        if any(kw in text for kw in scale_kws):
            score += self.recruit_cfg.get("scale_up_mention_bonus", 2)

        team_kws = ["renforcement", "renforcer", "equipe", "team", "structuration d'equipe", "team building"]
        if any(kw in text for kw in team_kws):
            score += self.recruit_cfg.get("team_structuring_bonus", 2)

        if sig.signal_type == "mass_recruitment":
            score += self.recruit_cfg.get("simultaneous_profiles_bonus", 2)

        return round(min(max(score, 0.0), 10.0), 1)

    # ── Market signal score ───────────────────────────────────────────────────

    def _score_market(self, sig: Signal) -> float:
        score = 2.0
        text = normalize_text(f"{sig.title} {sig.summary} {sig.raw_content}")

        if sig.signal_type == "funding":
            score += self.market_cfg.get("funding_round_bonus", 3)

        if sig.signal_type in ("activity_launch", "office_opening"):
            score += self.market_cfg.get("office_opening_bonus", 2)
            if any(kw in text for kw in ["france", "francais", "french market"]):
                score += self.market_cfg.get("french_market_entry_bonus", 3)

        if sig.signal_type == "partnership":
            score += self.market_cfg.get("strategic_partnership_bonus", 2)

        if sig.signal_type == "datacenter_dev":
            score += self.market_cfg.get("datacenter_launch_bonus", 2)

        if sig.sector in ("BESS", "Flexibilité", "Agrégation"):
            score += self.market_cfg.get("new_bess_activity_bonus", 3) * 0.5

        if sig.sector == "Trading":
            score += 1

        # High-value keywords in title
        strategic_kws = ["levee de fonds", "funding", "acquisition", "lancement", "launch",
                         "ouverture", "opening", "partenariat", "partnership", "investissement"]
        if any(kw in text for kw in strategic_kws):
            score += 1

        return round(min(max(score, 0.0), 10.0), 1)

    # ── Global score ──────────────────────────────────────────────────────────

    def _compute_global(self, sig: Signal) -> float:
        w = self.weights
        score = (
            sig.score_career * w.get("career_opportunity", 0.45)
            + sig.score_recruitment * w.get("recruitment_intensity", 0.25)
            + sig.score_market * w.get("market_signal", 0.30)
        )
        return round(min(max(score, 0.0), 10.0), 1)

    # ── AI comment and action ─────────────────────────────────────────────────

    def _generate_comment(self, sig: Signal) -> str:
        parts = []
        sector_label = sig.sector or "énergie"

        if sig.signal_type == "job_offer":
            if sig.seniority == "senior":
                parts.append(f"Poste senior dans le secteur {sector_label}")
            else:
                parts.append(f"Offre d'emploi {sector_label}")
        elif sig.signal_type == "funding":
            parts.append(f"Levée de fonds significative dans le secteur {sector_label}")
        elif sig.signal_type == "activity_launch":
            parts.append(f"Lancement d'activité {sector_label} — potentiellement beaucoup de recrutements à venir")
        elif sig.signal_type == "mass_recruitment":
            parts.append(f"Recrutement massif dans le secteur {sector_label}")
        elif sig.signal_type == "office_opening":
            parts.append(f"Ouverture de bureau — signal d'expansion dans le secteur {sector_label}")
        elif sig.signal_type == "partnership":
            parts.append(f"Partenariat stratégique {sector_label} — signal de structuration du marché")
        elif sig.signal_type == "datacenter_dev":
            parts.append("Développement datacenter avec enjeux énergétiques importants")
        else:
            parts.append(f"Signal marché {sector_label}")

        if is_priority_location(sig.location or "", self.priority_locations):
            parts.append(f"basé à {sig.location} (zone prioritaire).")
        elif sig.location:
            parts.append(f"localisé à {sig.location}.")

        if sig.score_global >= 7.5:
            parts.append("Signal très fort — action immédiate recommandée.")
        elif sig.score_global >= 5.5:
            parts.append("Signal intéressant à surveiller ou approfondir.")
        else:
            parts.append("Signal de veille à garder en mémoire.")

        return " ".join(parts)

    def _recommend_action(self, sig: Signal) -> str:
        if sig.score_global >= 8.0:
            if sig.signal_type == "job_offer":
                return "candidater"
            return "contacter"
        elif sig.score_global >= 6.5:
            if sig.signal_type in ("job_offer", "recruitment_post"):
                return "candidater"
            return "creuser"
        elif sig.score_global >= 5.0:
            return "surveiller"
        else:
            return "ignorer"
