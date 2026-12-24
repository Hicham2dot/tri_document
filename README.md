# Tri de documents administratifs : MVP du week-end

Chaîne automatisée qui lit les documents administratifs déposés (factures, contrats, courriers, attestations), les classe, les renomme, les range dans une arborescence et journalise chaque traitement. Les documents incertains partent dans une file « À vérifier » au lieu d'être rangés à tort.

## Objectif

Livrer en deux jours un prototype fonctionnel sur de vrais documents, utilisable par un utilisateur pilote.

## Fonctionnement

n8n orchestre la chaîne ; un petit service Python local fait l'analyse (étapes 2 à 4).

1. Un PDF est déposé dans un dossier de dépôt (Google Drive) ; n8n le détecte et le transmet au service.
2. Le texte est extrait : bibliothèque `pypdf` pour les PDF natifs, Tesseract (OCR) en repli pour les scans.
3. Un LLM local (Qwen, via Ollama) classe le document et extrait les champs clés, sous forme de JSON strict.
4. Le JSON est validé par un schéma. Si la confiance est faible ou si un champ clé manque, le document part dans « À vérifier ».
5. Sinon, le fichier est renommé selon la règle `AAAA-MM-JJ_Émetteur_Type_Référence.pdf` et déplacé dans `Dossier/Année/Type/`.
6. Chaque traitement est journalisé dans Google Sheets.

## Périmètre

**Inclus**
- Types de documents : facture, contrat, courrier, attestation.
- Un dossier source, un utilisateur pilote.
- PDF natifs et scans.

**Exclus**
- Multi-clients, interface web, reconnaissance de signatures, archivage légal.

## Architecture

```
Drive (dépôt) ─► Déclencheur (n8n)
                    │
                    ▼
            Service Python : extraction du texte (pypdf / Tesseract)
                    │
                    ▼
            Service Python : classification et extraction (Qwen local, JSON strict)
                    │
                    ▼
            Service Python : validation du schéma et des règles
              │                         │
              ▼                         ▼
    Renommage et rangement        File « À vérifier »      (n8n)
              │                         │
              └──────────┬──────────────┘
                         ▼
                 Journal (Google Sheets)      (n8n)
```

## Stack

| Brique | Choix |
|---|---|
| Orchestration | n8n (déclencheur, Drive, Sheets) |
| Service d'analyse | Python, FastAPI |
| Extraction | pypdf, Tesseract |
| Classification | Qwen (`qwen3:4b-instruct`) en local via Ollama, sortie JSON |
| Validation | Schéma JSON (Pydantic) |
| Stockage | Google Drive |
| Journal | Google Sheets |
| Versionnage | Git |
| Déploiement local | Docker Compose (n8n et service d'analyse) |

## Installation

Prérequis : Docker avec Compose, Python 3.11 ou plus (tests et évaluation), Ollama avec le modèle `qwen3:4b-instruct` (`ollama pull qwen3:4b-instruct`), un compte Google avec accès au dossier de dépôt.

```bash
git clone <url-du-depot>
cd tri-documents
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
docker compose up -d
```

Tesseract est fourni par l'image du service. n8n est ensuite accessible sur `http://localhost:5678`.

## Configuration

Les variables d'environnement sont définies dans `.env` :

```
OLLAMA_HOST=http://localhost:11434
LLM_MODEL=qwen3:4b-instruct
SEUIL_CONFIANCE=0.8
```

Ne jamais committer `.env`. Les identifiants Google, les dossiers Drive et la feuille de journal se règlent dans n8n.

## Utilisation

Dans n8n : importer `workflows/tri_documents.json`, puis :

1. Relier les identifiants Google aux nœuds Google Drive et Google Sheets.
2. Choisir le dossier de dépôt dans le nœud « Nouveau PDF ».
3. Renseigner les identifiants des dossiers « Rangement » et « À vérifier » et de la feuille dans le nœud « Réglages ». La feuille contient un onglet `Journal`.
4. Activer le workflow.

Un fichier est pris en compte s'il est créé dans le dossier de dépôt ; un ancien fichier déplacé vers ce dossier peut ne pas être détecté.

## Serveur MCP (facultatif)

`tri_documents/mcp_serveur.py` permet à Claude Code de consulter et de corriger le tri : état, liste des fichiers, analyse, rangement après validation, dépôt d'un PDF, lecture du journal. Il est déclaré dans `.mcp.json`.

1. Dans Google Cloud, activer les API Drive et Sheets et créer un identifiant OAuth « Application de bureau ». Enregistrer le fichier JSON sous `secrets/client_google.json`.
2. Renseigner `ID_DEPOT`, `ID_RANGEMENT`, `ID_A_VERIFIER` et `ID_JOURNAL` dans `.env`. La première ligne de l'onglet `Journal` contient les en-têtes.
3. Lancer `.venv/bin/python -m tri_documents.mcp_serveur --connexion` et autoriser l'accès dans le navigateur.

Les noms de fichiers et les champs extraits renvoyés par ces outils sont transmis à Claude ; le texte complet des documents ne l'est pas. Le workflow n8n n'utilise pas ce serveur.

## Schéma de sortie

```json
{
  "type": "facture",
  "date": "2026-03-14",
  "emetteur": "Exemple SARL",
  "destinataire": "Client SAS",
  "reference": "FA-2026-0042",
  "echeance": "2026-04-14",
  "confiance": 0.92
}
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest tests/
```

Les tests couvrent un document vide, un scan flou, un document sans date, et la validation du schéma.

Évaluation sur le corpus annoté :

```bash
python -m tri_documents.evaluate --corpus ./corpus_annote/
```

Le rapport indique la précision par type de document et la part des documents envoyés en « À vérifier ».

## Sécurité et données personnelles

- Anonymiser les jeux de test avant tout partage.
- Classer avec un LLM local : le texte des documents n'est envoyé à aucune API LLM externe.
- Limiter le texte envoyé au strict nécessaire.
- Garder les secrets dans `.env` ou dans les identifiants n8n, jamais dans le code ni dans le workflow exporté.
- Ne renommer jamais un fichier si un champ clé est vide.

## Indicateurs de suivi

- Précision de classification par type.
- Part des documents en « À vérifier ».
- Temps de classement par document, avant et après.
- Nombre de corrections manuelles par semaine.

## Feuille de route

1. Interface de validation pour la file « À vérifier ».
2. Connecteurs SharePoint, Dropbox, Gmail.
3. Règles de nommage propres à chaque client.
4. Hébergement en Europe et documentation RGPD.

## Licence

À définir.
