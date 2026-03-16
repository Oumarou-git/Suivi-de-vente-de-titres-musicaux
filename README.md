# Suivi des Ventes Musicales — Data Warehouse

Pipeline de données complet pour l'analyse des ventes musicales, de l'ingestion à la visualisation.

## Architecture

```
CSV (données brutes)
  │
  ▼
Apache Airflow (orchestration)
  │
  ▼
ETL Python (chargement Data Vault)
  │
  ▼
PostgreSQL / Docker (Data Vault 2.0)
  │
  ▼
Datamart (modèle en étoile - vues SQL)
  │
  ▼
Power BI (visualisation)
```

## Structure du projet

```
Suivi_ventes_bout_about/
├── data/                        # Fichiers CSV journaliers des ventes
│   ├── invoice-2009-01-01 00_00_00.csv
│   ├── invoice-2009-02-01 00_00_00.csv
│   └── ...
├── sql/
│   ├── init.sql                 # Création du Data Vault (hubs, links, satellites)
│   └── create_star_schema.sql   # Vues du modèle en étoile (schéma datamart)
├── etl/
│   ├── etl_data_vault.py        # Script ETL principal
│   └── processed_files.txt      # Suivi des fichiers déjà traités
├── airflow_wsl/
│   └── dags/
│       └── etl_music_sales_dag.py  # DAG Airflow
├── docker/
│   └── docker-compose.yml       # PostgreSQL conteneurisé
└── README.md
```

## Modèle de données

### Data Vault 2.0

Le Data Vault assure l'intégrité, la traçabilité et l'historisation des données.

**Hubs** (entités métier) :
- `hub_customer` — Clients (59)
- `hub_employee` — Employés (4)
- `hub_invoice` — Factures (412)
- `hub_invoice_line` — Lignes de facture (2 240)
- `hub_track` — Pistes musicales (1 984)

**Links** (relations) :
- `link_invoice_customer` — Facture ↔ Client
- `link_invoice_line_invoice` — Ligne de facture ↔ Facture
- `link_invoice_line_track` — Ligne de facture ↔ Piste
- `link_customer_employee` — Client ↔ Employé
- `link_employee_reports_to` — Employé ↔ Manager

**Satellites** (attributs descriptifs) :
- `sat_customer` — Détails client (nom, adresse, email, etc.)
- `sat_employee` — Détails employé (poste, date embauche, etc.)
- `sat_invoice` — Détails facture (date, adresse de facturation)
- `sat_invoice_line` — Détails ligne (prix unitaire, quantité)

### Datamart — Modèle en étoile

Vues SQL dans le schéma `datamart`, optimisées pour l'analyse dans Power BI.

**Table de faits :**
- `datamart.fact_sales` — Chaque ligne de facture avec clés vers les dimensions et mesures (prix unitaire, quantité, montant)

**Dimensions :**
- `datamart.dim_customer` — Client (nom, entreprise, pays, email)
- `datamart.dim_employee` — Employé (nom, poste, date embauche)
- `datamart.dim_track` — Piste musicale
- `datamart.dim_date` — Date (année, trimestre, mois, semaine, jour)
- `datamart.dim_geography` — Géographie de facturation (ville, région, pays)

## Prérequis

- **Python 3.10+**
- **Docker & Docker Compose**
- **Apache Airflow** (installé dans un virtualenv WSL)
- **Power BI Desktop** (avec connecteur Npgsql pour PostgreSQL)

## Installation et déploiement

### 1. Lancer la base de données

```bash
cd docker
docker compose up -d
```

Cela crée le container `dw-postgres` avec PostgreSQL 15 et exécute `init.sql` pour créer le Data Vault.

### 2. Créer le datamart

```bash
docker exec -i dw-postgres psql -U sylla -d mydatabase < sql/create_star_schema.sql
```

### 3. Configurer Airflow (WSL)

```bash
# Initialiser Airflow
airflow db init

# Créer un utilisateur
airflow users create \
  --username admin --password admin \
  --firstname Admin --lastname User \
  --role Admin --email admin@example.com

# Copier le DAG
cp airflow_wsl/dags/etl_music_sales_dag.py ~/airflow/dags/
```

### 4. Lancer le pipeline ETL

```bash
# Démarrer Airflow
airflow scheduler &
airflow webserver --port 8080 &

# Déclencher le DAG (traite tous les fichiers automatiquement)
airflow dags trigger etl_music_sales
```

Le DAG traite un fichier CSV par run et se relance automatiquement tant qu'il reste des fichiers non traités.

Interface Airflow : http://localhost:8080

### 5. Connecter Power BI

1. **Obtenir des données** → **PostgreSQL**
2. Serveur : `localhost:5432` | Base : `mydatabase`
3. Identifiants : `sylla` / `sylla`
4. Sélectionner les 6 vues du schéma `datamart`
5. Vérifier les relations dans la vue modèle

## ETL — Fonctionnement

- **Un fichier CSV par run** : le DAG Airflow traite le prochain fichier non présent dans `processed_files.txt`
- **Auto-relance** : après chaque fichier, le DAG vérifie s'il en reste et se relance automatiquement
- **Idempotent** : `ON CONFLICT DO NOTHING` empêche les doublons en cas de ré-exécution
- **Tolérance aux erreurs** : si un fichier échoue, le pipeline continue avec les suivants
- **HashKeys MD5** : les clés du Data Vault sont des hash MD5 des clés métier (Data Vault 2.0)

## Technologies

| Composant | Technologie |
|-----------|-------------|
| Base de données | PostgreSQL 15 |
| Conteneurisation | Docker & Docker Compose |
| Orchestration | Apache Airflow |
| ETL | Python (pandas, psycopg2) |
| Modélisation | Data Vault 2.0 + Étoile |
| Visualisation | Power BI |
| Environnement | WSL (Windows Subsystem for Linux) |

## Auteur

Sylla
