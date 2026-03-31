# Tests cURL pour l'API Mibeko Extraction

Ce fichier contient des commandes `curl` prêtes à l'emploi pour tester les différents endpoints de votre API depuis la racine du projet.

Assurez-vous que votre serveur de développement tourne avant d'exécuter ces commandes :
```bash
# Lancement du serveur local
uvicorn app.main:app --reload
```

---

## 1. Vérification de l'état de santé (Health Check)

Permet de s'assurer que l'API est bien démarrée et répond.

```bash
curl -X GET "http://localhost:8000/api/v1/health" \
     -H "Accept: application/json"
```
**Réponse attendue :** `{"status":"ok"}`

---

## 2. Extraction d'un PDF valide (Votre fichier test)

Ceci est la requête principale. Elle utilise le fichier PDF que vous avez placé dans `data/pdf/`.

```bash
curl -X POST "http://localhost:8000/api/v1/extract/pdf" \
     -H "Accept: application/json" \
     -H "Content-Type: multipart/form-data" \
     -F "file=@data/pdf/congo-jo-2025-28.pdf;type=application/pdf"
```

*Note : L'API MinerU externe (configurée dans votre `.env`) sera appelée lors de cette requête.*

---

## 3. Test de validation (Format invalide)

Test pour vérifier que l'API rejette bien les fichiers qui ne sont pas des PDF. 
*(Créez un petit fichier texte temporaire pour le test)*

```bash
# Créer un faux fichier texte
echo "Ceci n'est pas un PDF" > fake.txt

# Tester l'endpoint
curl -X POST "http://localhost:8000/api/v1/extract/pdf" \
     -H "Accept: application/json" \
     -H "Content-Type: multipart/form-data" \
     -F "file=@fake.txt;type=text/plain"

# Nettoyer
rm fake.txt
```
**Réponse attendue (HTTP 400) :** `{"detail":"Seuls les fichiers PDF sont acceptés."}`

---

## 4. Test avec jq pour formater la sortie

Si la réponse de l'extraction est très longue (ce qui sera le cas pour un vrai PDF), vous pouvez utiliser l'outil `jq` (si vous l'avez installé) pour formater le JSON et le rendre lisible dans votre terminal.

```bash
curl -s -X POST "http://localhost:8000/api/v1/extract/pdf" \
     -H "Accept: application/json" \
     -H "Content-Type: multipart/form-data" \
     -F "file=@data/pdf/congo-jo-2025-28.pdf;type=application/pdf" | jq .
```

*Si vous n'avez pas `jq`, vous pouvez aussi l'enregistrer dans un fichier :*
```bash
curl -X POST "http://localhost:8000/api/v1/extract/pdf" \
     -H "Accept: application/json" \
     -H "Content-Type: multipart/form-data" \
     -F "file=@data/pdf/congo-jo-2025-28.pdf;type=application/pdf" \
     -o resultat_extraction.json
```
