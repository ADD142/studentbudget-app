# studentbudget-app

StudentBudget Cloud - Application de suivi et d’analyse des dépenses étudiantes, déployée sur Microsoft Azure.

> Prototype : utiliser uniquement des données fictives.

## Fonctionnalités

- Saisie et suppression de dépenses (date, montant, catégorie, description).
- Budget mensuel avec reste à dépenser et alerte de dépassement.
- Graphiques Chart.js : répartition par catégorie et dépenses cumulées vs budget.
- Historique mensuel.
- Export CSV d'un mois (`/report.csv?month=AAAA-MM`).
- Azure Function : rapport CSV mensuel automatique écrit dans Blob Storage.
- Endpoints techniques : `/health`, `/api/summary?month=AAAA-MM`.

## Architecture applicative

| Composant | Technologie | Rôle |
|---|---|---|
| `web/` | Flask, Pandas, Chart.js | Application web conteneurisée |
| `function/` | Azure Functions (Python v2) | Génération des rapports CSV |
| Données | Azure Table Storage | Tables `expenses` et `budgets` |
| Rapports | Azure Blob Storage | Conteneur `reports` |
| Image | Azure Container Registry | `studentbudget-web` |
| Supervision | Application Insights | Télémétrie (OpenTelemetry) |

Stockage : `web/storage.py` choisit automatiquement le backend.

- `STORAGE_ACCOUNT_NAME` défini → Azure Table Storage, authentification Entra ID
  (identité managée en production, `az login` en local).
- Sinon → stockage en mémoire (développement et tests).

Aucun secret n'est stocké dans le code : l'accès aux données se fait par identité managée et RBAC.

## Variables d'environnement

| Variable | Description |
|---|---|
| `STORAGE_ACCOUNT_NAME` | Compte de stockage des données (optionnel en local) |
| `AZURE_CLIENT_ID` | Client ID de l'identité managée utilisateur (Azure) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | Active la télémétrie Application Insights |
| `SECRET_KEY` | Clé de session Flask (générée aléatoirement si absente) |
| `SEED_DEMO` | `1` pour charger des dépenses fictives au démarrage |
| `PORT` | Port d'écoute (8000 par défaut) |

## Lancer en local

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

cd web
SEED_DEMO=1 python app.py
# http://localhost:8000
```

Tests :

```bash
pytest -v
```

## Docker

```bash
docker build -t studentbudget-web .
docker run -p 8000:8000 -e SEED_DEMO=1 studentbudget-web
```

## Déploiement sur Azure

L'infrastructure (ACR, App Service, Function App) est créée par Terraform dans
[studentbudget-infra](https://github.com/ADD142/studentbudget-infra) (`compute.tf`).

1. Construire et publier l'image directement dans ACR (pas besoin de Docker en local) :

```bash
az acr build --registry acrstudentbudgetprod --image studentbudget-web:latest .
```

2. Redémarrer la Web App pour récupérer la nouvelle image :

```bash
az webapp restart --name app-studentbudget-prod --resource-group rg-studentbudget-prod
```

3. Déployer la Function :

```bash
cd function
zip -r ../function.zip . -x "*.pyc" "__pycache__/*"
az functionapp deployment source config-zip \
  --name func-studentbudget-prod \
  --resource-group rg-studentbudget-prod \
  --src ../function.zip --build-remote true
```

## Intégration continue

`.github/workflows/ci.yml` s'exécute sur les branches `feature/**`, sur `main` et sur les Pull Requests :

1. Installation des dépendances et tests `pytest`.
2. Construction de l'image Docker et test de démarrage (`/health`).

Le déploiement continu (CD) est facultatif selon le cahier des charges et reste manuel.

## Workflow Git

```bash
git switch main && git pull
git switch -c feature/nom-fonctionnalite
# modifications
git push -u origin feature/nom-fonctionnalite
```

Puis Pull Request vers `main`, validée par un autre membre et CI au vert.
