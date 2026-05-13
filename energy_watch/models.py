"""Data models for Energy Market Watch signals."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Signal:
    """A single market or career signal."""

    # Identifiants
    id: Optional[str] = None
    collection_date: str = field(default_factory=lambda: datetime.now().isoformat())
    publication_date: Optional[str] = None

    # Entité
    company: Optional[str] = None
    title: str = ""
    signal_type: str = ""  # job_offer, recruitment_post, team_creation, funding, office_opening, etc.

    # Classification
    sector: Optional[str] = None  # BESS, Flexibilité, Agrégation, Trading, Datacenter
    location: Optional[str] = None
    source: str = ""
    url: str = ""

    # Contenu
    summary: str = ""
    keywords_detected: str = ""  # comma-separated
    seniority: Optional[str] = None  # senior, mid, junior, unknown

    # Scores (0-10)
    score_career: float = 0.0
    score_recruitment: float = 0.0
    score_market: float = 0.0
    score_global: float = 0.0

    # IA
    ai_comment: str = ""
    recommended_action: str = "surveiller"  # surveiller, candidater, contacter, creuser, ignorer

    # Metadata
    raw_content: str = ""
    is_duplicate: bool = False


SIGNAL_TYPES = {
    "job_offer": "Annonce d'emploi",
    "recruitment_post": "Post recrutement",
    "team_creation": "Création d'équipe",
    "mass_recruitment": "Recrutement massif",
    "funding": "Levée de fonds",
    "office_opening": "Ouverture de bureau",
    "activity_launch": "Lancement d'activité",
    "new_project": "Nouveau projet",
    "partnership": "Partenariat stratégique",
    "acquisition": "Acquisition / croissance externe",
    "datacenter_dev": "Développement datacenter",
    "team_expansion": "Renforcement d'équipe",
    "market_news": "Actualité marché",
}

SECTORS = ["BESS", "Flexibilité", "Agrégation", "Trading", "Datacenter", "Autre"]

ACTIONS = {
    "candidater": "Candidater directement",
    "contacter": "Contacter l'entreprise / recruteur",
    "creuser": "Approfondir la recherche",
    "surveiller": "Surveiller l'évolution",
    "ignorer": "Signal peu pertinent",
}
