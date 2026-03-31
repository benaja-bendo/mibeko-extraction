# Mibeko Extraction Service

Microservice Python autonome dédié à l'extraction de contenu depuis des fichiers PDF, conçu avec une architecture RESTful moderne.

Ce service utilise l'API MinerU pour extraire le texte des PDF, nettoie le résultat Markdown, et le structure en un format JSON hiérarchisé prêt à être exploité. Il inclut également des validations de sécurité (taille, format) et une analyse antivirus via ClamAV.

## 🚀 Fonctionnalités

- **API RESTful (FastAPI)** avec documentation interactive (Swagger/ReDoc).
- **Communication Robuste** avec l'API MinerU (retries, timeouts gérés par `tenacity`).
- **Nettoyage Intelligent** du Markdown extrait (suppression des artefacts d'OCR, normalisation).
- **Transformation JSON** hiérarchique avec extraction des sections et métadonnées.
- **Sécurité Intégrée** : Validation des types de fichiers, limitation de taille (50MB par défaut), scan antivirus avec ClamAV.
- **Logging Structuré** via `loguru`.
- **Tests Automatisés** avec `pytest` (> 80% de couverture).
- **Dockerisé** avec un build multi-stage optimisé et un `docker-compose.yml`.

## 🏗 Architecture du Projet

```text
mibeko-extraction/
├── app/
│   ├── api/          # Endpoints et routeurs de l'API
│   ├── core/         # Configuration, exceptions globales, logging
│   ├── models/       # Schémas de données Pydantic (Entrées/Sorties)
│   ├── services/     # Logique métier (MinerU, Nettoyage, Transformation, Sécurité)
│   └── main.py       # Point d'entrée de l'application FastAPI
├── tests/            # Suite de tests automatisés (pytest)
├── .github/workflows # Pipeline CI/CD GitHub Actions
├── Dockerfile        # Build multi-stage Docker
├── docker-compose.yml# Configuration pour l'environnement de développement
├── requirements.txt  # Dépendances de production
└── requirements-dev.txt # Dépendances de développement
```

## ⚙️ Configuration

Les variables d'environnement sont gérées via un fichier `.env`. Copiez le fichier `.env.example` et ajustez les valeurs :

```bash
cp .env.example .env
```

Variables clés :
- `MINERU_API_URL` : L'URL de l'API MinerU.
- `MINERU_API_KEY` : Votre clé API MinerU.
- `CLAMAV_ENABLED` : Mettre à `True` pour activer l'analyse antivirus (ClamAV doit être accessible).

## 🛠 Installation & Lancement

### Avec Docker (Recommandé)

```bash
docker-compose up --build -d
```
L'API sera disponible sur `http://localhost:8000`.
La documentation Swagger est accessible sur `http://localhost:8000/api/v1/openapi.json` ou l'interface sur `http://localhost:8000/docs`.

### En local (Développement)

1. Créer un environnement virtuel :
   ```bash
   python -m venv venv
   source venv/bin/activate  # Sur Windows: venv\Scripts\activate
   ```
2. Installer les dépendances :
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt
   ```
3. Lancer le serveur :
   ```bash
   uvicorn app.main:app --reload
   ```

## 🧪 Tests

Pour exécuter la suite de tests et voir la couverture de code :

```bash
PYTHONPATH=. pytest
```

## 📚 API Endpoint Principal

`POST /api/v1/extract/pdf`
- **Body** : `multipart/form-data` avec un champ `file` (fichier PDF).
- **Réponse (Succès)** :
  ```json
  {
    "title": "nom_du_fichier",
    "sections": [
      {
        "heading": "Titre",
        "content": "Contenu...",
        "level": 1
      }
    ],
    "metadata": {
      "page_count": 5,
      "extraction_date": "2023-10-27T10:00:00Z",
      "confidence_score": 0.98
    }
  }
  ```

## 🛡 Sécurité

- Si `CLAMAV_ENABLED=True`, chaque fichier est scanné en mémoire avant traitement.
- Les fichiers dépassant `MAX_UPLOAD_SIZE` (50MB par défaut) sont rejetés.
- Seuls les fichiers avec l'extension `.pdf` et le type MIME `application/pdf` sont acceptés.
