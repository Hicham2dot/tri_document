# Tri de documents administratifs : MVP du week-end

Chaîne automatisée qui lit les documents administratifs déposés (factures, contrats, courriers, attestations), les classe, les renomme, les range dans une arborescence et journalise chaque traitement. Les documents incertains partent dans une file « À vérifier » au lieu d'être rangés à tort.

## Objectif

Livrer en deux jours un prototype fonctionnel sur de vrais documents, utilisable par un utilisateur pilote.

## Fonctionnement

1. Un PDF est déposé dans un dossier de dépôt (Google Drive).
2. Le texte est extrait : bibliothèque `pypdf` pour les PDF natifs, Tesseract (OCR) en repli pour les scans.
3. Un appel à un LLM (API OpenAI ou Claude) classe le document et extrait les champs clés, sous forme de JSON strict.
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
Drive (dépôt) ─► Déclencheur (n8n ou script Python)
                    │
                    ▼
            Extraction du texte (pypdf / Tesseract)
                    │
                    ▼
            Classification et extraction (API LLM, JSON strict)
                    │
                    ▼
            Validation du schéma et des règles
              │                         │
              ▼                         ▼
    Renommage et rangement        File « À vérifier »
              │                         │
              └──────────┬──────────────┘
                         ▼
                 Journal (Google Sheets)
```

## Stack

| Brique | Choix |
|---|---|
| Déclenchement | n8n ou script Python |
| Extraction | pypdf, Tesseract |
| Classification | API LLM avec sortie JSON |
| Validation | Schéma JSON (Pydantic en Python, ou nœud de contrôle dans n8n) |
| Stockage | Google Drive |
| Journal | Google Sheets |
| Versionnage | Git |
| Déploiement local | Docker (optionnel) |

## Installation

Prérequis : Python 3.11 ou plus, Tesseract installé sur la machine, une clé d'API LLM, un compte Google avec accès au dossier de dépôt.

```bash
git clone <url-du-depot>
cd tri-documents
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # puis renseigner les clés
```

## Configuration

Les variables d'environnement sont définies dans `.env` :

```
LLM_PROVIDER=openai
LLM_API_KEY=...
DRIVE_FOLDER_ID_DEPOT=...
DRIVE_FOLDER_ID_RANGEMENT=...
SHEET_ID_JOURNAL=...
SEUIL_CONFIANCE=0.8
```

Ne jamais committer `.env`.

## Utilisation

```bash
python -m tri_documents.run --source ./exemples/
```

Ou, avec n8n : importer le workflow fourni dans `workflows/tri_documents.json` et activer le déclencheur Drive.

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
- Choisir une API LLM qui n'entraîne pas sur les données envoyées.
- Limiter le texte envoyé au strict nécessaire.
- Garder les clés dans les variables d'environnement, jamais dans le code.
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
