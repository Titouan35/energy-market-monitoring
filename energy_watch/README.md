# Energy Market Watch

Outil de veille marché et d'identification d'opportunités professionnelles dans les secteurs :
**BESS · Flexibilité énergétique · Agrégation · Trading énergie · Datacenters**

---

## Fonctionnement

```
python main.py [--mock] [--dry-run] [--config path] [--output path]
```

L'outil collecte des signaux depuis plusieurs sources, calcule des scores, puis génère un fichier Excel multi-onglets exploitable immédiatement.

---

## Installation

### Prérequis

- Python 3.11+
- pip

### Dépendances

```bash
pip install feedparser requests beautifulsoup4 lxml openpyxl pyyaml
```

Ou depuis le fichier de dépendances :

```bash
pip install -r energy_watch/requirements.txt
```

---

## Utilisation

### Lancement standard (collecte réelle)

```bash
python main.py
```

Interroge toutes les sources configurées (RSS, Indeed, WTJ, APEC, sites carrières).

### Mode test — données fictives uniquement

```bash
python main.py --mock
```

Génère un rapport complet à partir de 15 signaux de démonstration. Aucune requête réseau.
Idéal pour tester l'installation et le format de sortie.

### Mode dry-run

```bash
python main.py --dry-run
```

Effectue la collecte réelle mais **ne sauvegarde rien** en base SQLite ni en CSV.
Génère quand même le fichier Excel.

### Configuration personnalisée

```bash
python main.py --config /chemin/vers/mon_config.yaml
```

### Fichier de sortie personnalisé

```bash
python main.py --mock --output rapport_mai_2025.xlsx
```

---

## Structure du projet

```
energy_watch/
├── config.yaml                  # Configuration principale
├── requirements.txt             # Dépendances Python
├── models.py                    # Modèle de données Signal
├── orchestrator.py              # Orchestrateur principal
├── collectors/
│   ├── base.py                  # Interface abstraite
│   ├── rss_collector.py         # RSS / Google News / Enerzine / PV Tech
│   ├── indeed_collector.py      # Indeed France
│   ├── wtj_collector.py         # Welcome to the Jungle
│   ├── apec_collector.py        # APEC
│   ├── company_careers_collector.py  # Sites carrières entreprises
│   └── mock_data.py             # Données de test
├── scoring/
│   └── scorer.py                # Moteur de scoring
├── storage/
│   └── database.py              # SQLite + CSV + déduplication
├── export/
│   └── excel_exporter.py        # Export Excel multi-onglets
└── utils/
    ├── config_loader.py
    ├── logger.py
    └── text.py                  # Détection mots-clés, secteurs, NLP léger
main.py                          # Point d'entrée CLI
tests/
└── test_energy_watch.py         # Tests de cohérence
output/                          # Rapports Excel générés
data/                            # Base SQLite + CSV
logs/                            # Logs d'exécution
```

---

## Fichier Excel généré

Le rapport contient 6 onglets :

| Onglet | Contenu |
|--------|---------|
| **Synthèse** | Statistiques globales, top 10 opportunités, top 10 signaux marché, répartition par secteur et localisation |
| **Signaux détaillés** | Tous les signaux ligne par ligne avec scores et commentaire IA |
| **Entreprises à surveiller** | Top entreprises avec nb signaux, secteurs et recommandation |
| **Opportunités carrière** | Offres d'emploi triées par score carrière avec action recommandée |
| **Signaux marché** | Actualités, levées de fonds, partenariats, lancements |
| **Logs** | Statut de chaque source, nb résultats, erreurs |

---

## Scores

Trois scores distincts, tous sur 10 :

### Score opportunité carrière (45%)
Élevé si : poste senior · rôle BD/sales/strategy/trading · secteur BESS/flexibilité/trading · localisation Lyon ou Paris · entreprise en croissance

### Score intensité de recrutement (25%)
Élevé si : plusieurs offres de la même entreprise · mentions scale-up / structuration · recrutement massif simultané

### Score signal marché (30%)
Élevé si : levée de fonds · lancement activité BESS/flexibilité · ouverture bureau · partenariat stratégique · entrée sur le marché français

**Score global = 0.45 × carrière + 0.25 × recrutement + 0.30 × marché**

### Actions recommandées

| Score | Action |
|-------|--------|
| ≥ 8.0 (offre emploi) | **Candidater** |
| ≥ 8.0 (autre) | **Contacter** |
| ≥ 6.5 (offre emploi) | **Candidater** |
| ≥ 6.5 (autre) | **Creuser** |
| ≥ 5.0 | **Surveiller** |
| < 5.0 | **Ignorer** |

---

## Configuration (`config.yaml`)

Les paramètres clés :

```yaml
general:
  dry_run: false          # true = pas d'écriture
  log_level: INFO
  max_results_per_source: 50

sources:
  rss_feeds:
    enabled: true
  indeed:
    enabled: true
    delay_between_requests: 3   # secondes entre requêtes
  welcome_to_jungle:
    enabled: true
  apec:
    enabled: true
  company_careers:
    enabled: true

scoring:
  weights:
    career_opportunity: 0.45
    recruitment_intensity: 0.25
    market_signal: 0.30
```

Pour désactiver une source : `enabled: false` dans la section correspondante.

---

## Sources surveillées

| Source | Type | Accès |
|--------|------|-------|
| Google News RSS | Actualités, levées de fonds, partenariats | RSS public |
| Enerzine | Actualités énergie FR | RSS public |
| PV Tech / Energy Storage News | Marché BESS international | RSS public |
| Indeed France | Offres d'emploi | Pages publiques HTML |
| Welcome to the Jungle | Offres d'emploi | API publique |
| APEC | Offres cadres | API publique |
| Sites carrières entreprises | Offres directes | Pages publiques |

> **Note CGU :** Toutes les sources utilisées sont des flux RSS publics, des APIs officiellement accessibles ou des pages HTML publiques. Le scraping respecte les robots.txt et les délais entre requêtes configurables.

---

## Lancement des tests

```bash
pytest tests/test_energy_watch.py -v
```

Tests couverts :
- Normalisation de texte
- Détection de mots-clés
- Détection de secteur et de séniorité
- Génération des données mock
- Cohérence des scores (bornes, pondération, actions)
- Déduplication
- Persistance SQLite
- Pipeline complet end-to-end
- Structure du fichier Excel généré

---

## Données de sortie — Champs par signal

| Champ | Description |
|-------|-------------|
| `collection_date` | Date de collecte |
| `publication_date` | Date de publication (si disponible) |
| `company` | Nom de l'entreprise |
| `title` | Titre du poste ou du signal |
| `signal_type` | Type (offre emploi, levée de fonds, partenariat…) |
| `sector` | Secteur principal détecté |
| `location` | Localisation |
| `source` | Source (Indeed, RSS, WTJ…) |
| `url` | Lien direct |
| `summary` | Résumé court |
| `keywords_detected` | Mots-clés détectés |
| `seniority` | Niveau de séniorité |
| `score_career` | Score opportunité carrière / 10 |
| `score_recruitment` | Score intensité recrutement / 10 |
| `score_market` | Score signal marché / 10 |
| `score_global` | Score global pondéré / 10 |
| `ai_comment` | Commentaire expliquant la pertinence |
| `recommended_action` | candidater · contacter · creuser · surveiller · ignorer |

---

## Fréquence recommandée

Lancé manuellement 1 à 2 fois par semaine. La base SQLite assure la déduplication entre les sessions : les signaux déjà traités ne sont pas réinsérés.

---

## Limitations connues

- **LinkedIn** non supporté (protection anti-scraping stricte, CGU). Les signaux LinkedIn peuvent être ajoutés manuellement via un CSV d'import.
- **Indeed** peut retourner des résultats vides si la protection anti-bot est active. Les données mock servent de fallback automatique.
- Les scores sont heuristiques et basés sur des règles — pas de modèle ML.
