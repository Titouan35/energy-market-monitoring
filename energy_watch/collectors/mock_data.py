"""Mock data generator for dry-run and testing."""

from datetime import datetime, timedelta
import random
from typing import List

from energy_watch.models import Signal
from energy_watch.utils.text import make_signal_id


MOCK_SIGNALS = [
    {
        "company": "Fluence Energy",
        "title": "Senior Business Development Manager - BESS France",
        "signal_type": "job_offer",
        "sector": "BESS",
        "location": "Paris, Île-de-France",
        "source": "mock_linkedin",
        "url": "https://example.com/fluence-biz-dev",
        "summary": "Fluence recrute un Senior BDM pour développer son activité BESS en France. "
                   "Poste basé à Paris, fort focus sur les projets utility-scale et le marché de capacité.",
        "keywords_detected": "BESS, business development, Paris, marché de capacité",
        "seniority": "senior",
        "days_ago": 2,
    },
    {
        "company": "Eneco",
        "title": "Energy Trader - Flexibility & Storage",
        "signal_type": "job_offer",
        "sector": "Trading",
        "location": "Paris, La Défense",
        "source": "mock_indeed",
        "url": "https://example.com/eneco-trader",
        "summary": "Eneco cherche un Energy Trader spécialisé flexibilité et stockage. "
                   "Connaissance aFRR/FCR requise. Équipe en structuration à Paris.",
        "keywords_detected": "trading énergie, aFRR, FCR, flexibilité, Paris",
        "seniority": "mid",
        "days_ago": 1,
    },
    {
        "company": "Voltalia",
        "title": "Levée de fonds 150 M€ pour accélérer le stockage en Europe",
        "signal_type": "funding",
        "sector": "BESS",
        "location": "Paris",
        "source": "mock_rss",
        "url": "https://example.com/voltalia-funding",
        "summary": "Voltalia annonce une levée de fonds de 150 M€ pour financer de nouveaux projets "
                   "de stockage stationnaire en France et en Europe.",
        "keywords_detected": "levée de fonds, BESS, stockage énergie",
        "seniority": "unknown",
        "days_ago": 3,
    },
    {
        "company": "Reactive Technologies",
        "title": "Ingénieur Systèmes - Virtual Power Plant",
        "signal_type": "job_offer",
        "sector": "Agrégation",
        "location": "Lyon, Auvergne-Rhône-Alpes",
        "source": "mock_wtj",
        "url": "https://example.com/reactive-vpp",
        "summary": "Reactive Technologies ouvre un bureau à Lyon et recrute un ingénieur "
                   "systèmes pour son activité VPP. Poste clé dans le développement commercial.",
        "keywords_detected": "virtual power plant, VPP, Lyon, agrégation",
        "seniority": "mid",
        "days_ago": 5,
    },
    {
        "company": "Axpo",
        "title": "Head of Asset Optimization - France",
        "signal_type": "job_offer",
        "sector": "Trading",
        "location": "Paris",
        "source": "mock_apec",
        "url": "https://example.com/axpo-asset-optim",
        "summary": "Axpo France recrute un Head of Asset Optimization pour piloter la valorisation "
                   "de ses actifs flexibles. Périmètre intraday, spot et marchés de capacité.",
        "keywords_detected": "asset optimization, trading énergie, intraday, spot, Paris",
        "seniority": "senior",
        "days_ago": 0,
    },
    {
        "company": "Eaton",
        "title": "Ouverture d'un nouveau centre de R&D BESS à Grenoble",
        "signal_type": "office_opening",
        "sector": "BESS",
        "location": "Grenoble",
        "source": "mock_rss",
        "url": "https://example.com/eaton-grenoble",
        "summary": "Eaton annonce l'ouverture d'un nouveau centre de R&D dédié aux systèmes BESS "
                   "à Grenoble, avec 30 recrutements prévus d'ici fin 2025.",
        "keywords_detected": "BESS, stockage énergie, Grenoble, recrutement",
        "seniority": "unknown",
        "days_ago": 7,
    },
    {
        "company": "OX2",
        "title": "Project Developer - Battery Storage France",
        "signal_type": "job_offer",
        "sector": "BESS",
        "location": "Lyon",
        "source": "mock_wtj",
        "url": "https://example.com/ox2-project-dev",
        "summary": "OX2 recrute un Project Developer pour lancer son activité BESS en France. "
                   "Focus sur les appels d'offres et le développement de projets utility-scale.",
        "keywords_detected": "BESS, project developer, Lyon, stockage",
        "seniority": "mid",
        "days_ago": 4,
    },
    {
        "company": "Digital Realty",
        "title": "Partenariat avec RTE pour la flexibilité énergétique des datacenters",
        "signal_type": "partnership",
        "sector": "Datacenter",
        "location": "Paris",
        "source": "mock_rss",
        "url": "https://example.com/digital-realty-rte",
        "summary": "Digital Realty et RTE signent un accord de partenariat sur la flexibilité "
                   "énergétique. Les datacenters de Digital Realty participeront aux mécanismes d'effacement.",
        "keywords_detected": "datacenter, flexibilité, effacement, partenariat, Paris",
        "seniority": "unknown",
        "days_ago": 6,
    },
    {
        "company": "Harmonie Energie",
        "title": "Chargé d'affaires - Agrégation et Effacement",
        "signal_type": "job_offer",
        "sector": "Agrégation",
        "location": "Lyon",
        "source": "mock_indeed",
        "url": "https://example.com/harmonie-charge-affaires",
        "summary": "Harmonie Energie recrute un chargé d'affaires pour développer son activité "
                   "d'agrégation et d'effacement en région Auvergne-Rhône-Alpes.",
        "keywords_detected": "agrégation, effacement, demand response, Lyon",
        "seniority": "mid",
        "days_ago": 2,
    },
    {
        "company": "Neoen",
        "title": "Structuration d'une équipe BESS France - 5 recrutements",
        "signal_type": "mass_recruitment",
        "sector": "BESS",
        "location": "Paris",
        "source": "mock_rss",
        "url": "https://example.com/neoen-bess-team",
        "summary": "Neoen annonce la structuration d'une équipe dédiée BESS France avec 5 recrutements "
                   "prévus : project developers, ingénieurs EMS/SCADA, et un responsable commercial.",
        "keywords_detected": "BESS, recrutement massif, EMS, SCADA, Paris, structuration",
        "seniority": "senior",
        "days_ago": 1,
    },
    {
        "company": "Engie Flexibility",
        "title": "Route-to-Market Manager - Stockage & Flexibilité",
        "signal_type": "job_offer",
        "sector": "Flexibilité",
        "location": "Paris, Courbevoie",
        "source": "mock_apec",
        "url": "https://example.com/engie-rtm",
        "summary": "Engie recrute un Route-to-Market Manager pour optimiser la valorisation de ses "
                   "actifs de stockage et flexibilité sur les marchés spot et de capacité.",
        "keywords_detected": "route-to-market, flexibilité, stockage énergie, spot, Courbevoie",
        "seniority": "senior",
        "days_ago": 3,
    },
    {
        "company": "Meta",
        "title": "Développement d'un datacenter hyperscale en Île-de-France",
        "signal_type": "datacenter_dev",
        "sector": "Datacenter",
        "location": "Île-de-France",
        "source": "mock_rss",
        "url": "https://example.com/meta-datacenter-idf",
        "summary": "Meta annonce le développement d'un datacenter de 1 GW en Île-de-France, "
                   "avec un plan de raccordement HTB et des discussions avec RTE pour la flexibilité.",
        "keywords_detected": "datacenter, grid connection, raccordement, HTA, Île-de-France",
        "seniority": "unknown",
        "days_ago": 2,
    },
    {
        "company": "Wärtsilä",
        "title": "Sales Manager - Energy Storage Solutions France",
        "signal_type": "job_offer",
        "sector": "BESS",
        "location": "Paris",
        "source": "mock_wtj",
        "url": "https://example.com/wartsila-sales",
        "summary": "Wärtsilä France recrute un Sales Manager pour développer les ventes de "
                   "systèmes BESS. Cible : développeurs de projets renouvelables et utilities.",
        "keywords_detected": "BESS, sales, energy storage, Paris",
        "seniority": "senior",
        "days_ago": 5,
    },
    {
        "company": "Liminal (ex-Black Bear)",
        "title": "Lancement de l'activité BESS en France - recrutements en cours",
        "signal_type": "activity_launch",
        "sector": "BESS",
        "location": "Paris",
        "source": "mock_rss",
        "url": "https://example.com/liminal-france-launch",
        "summary": "Liminal annonce son entrée sur le marché français du stockage stationnaire "
                   "et recherche des profils techniques et commerciaux pour structurer son équipe.",
        "keywords_detected": "BESS, lancement, stockage énergie, recrutement, Paris",
        "seniority": "mid",
        "days_ago": 0,
    },
    {
        "company": "Schneider Electric",
        "title": "EMS Product Manager - Battery Storage",
        "signal_type": "job_offer",
        "sector": "BESS",
        "location": "Grenoble",
        "source": "mock_indeed",
        "url": "https://example.com/schneider-ems-pm",
        "summary": "Schneider Electric recrute un Product Manager EMS spécialisé dans les systèmes "
                   "de gestion d'énergie pour batteries. Poste basé à Grenoble.",
        "keywords_detected": "EMS, BESS, product manager, Grenoble, energy management",
        "seniority": "mid",
        "days_ago": 8,
    },
]


def generate_mock_signals() -> List[Signal]:
    signals = []
    now = datetime.now()
    for data in MOCK_SIGNALS:
        pub_date = (now - timedelta(days=data["days_ago"])).isoformat()
        sig = Signal(
            id=make_signal_id(data["url"], data["title"]),
            collection_date=now.isoformat(),
            publication_date=pub_date,
            company=data["company"],
            title=data["title"],
            signal_type=data["signal_type"],
            sector=data["sector"],
            location=data["location"],
            source=data["source"],
            url=data["url"],
            summary=data["summary"],
            keywords_detected=data["keywords_detected"],
            seniority=data["seniority"],
            raw_content=data["summary"],
        )
        signals.append(sig)
    return signals
