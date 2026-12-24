# Tri de documents administratifs

MVP : n8n orchestre (déclencheur Drive, rangement ou « À vérifier », journal Sheets) ; le service Python `tri_documents` (FastAPI) analyse (texte → classification LLM → validation). Toute la logique métier vit dans le service, testée par `pytest` ; les nœuds n8n ne font que transporter et aiguiller.

Lire dans `README.md` uniquement la section utile (`grep -n '^## ' README.md`) : **Schéma de sortie** (étape 2), **Configuration** (étapes 4 et 6), **Périmètre** (avant d'ajouter une fonctionnalité).

## Règles métier

- Dans le doute, « À vérifier » : confiance < `SEUIL_CONFIANCE`, champ clé vide, JSON invalide ou erreur d'extraction. Le fichier garde alors son nom d'origine.
- Nom : `AAAA-MM-JJ_Émetteur_Type_Référence.pdf`, rangé dans `Dossier/Année/Type/`.
- Tout document traité produit une ligne de journal, y compris en échec.
- Secrets dans `.env` (hors Git) ou dans les identifiants n8n. Données de test anonymisées. LLM local uniquement (Ollama) : aucun texte de document vers une API LLM externe.

## Étapes

Faire une étape à la fois, dans l'ordre. Une étape est finie quand son critère est vérifié ; la cocher alors ici.

- [x] 1. **Socle** : `.gitignore` (`.env`, `.venv`, corpus), `.env.example`, `requirements.txt`, package, `tests/`. → `pytest` se lance.
- [x] 2. **Schéma** Pydantic et règles de validation. → tests verts : JSON valide, sans date, type inconnu, confiance basse.
- [x] 3. **Extraction** : pypdf, repli Tesseract si le texte est vide. → tests verts : PDF natif, scan, scan flou, document vide.
- [x] 4. **Classification** : `qwen3:4b-instruct` via l'API Ollama `/api/chat`, schéma JSON passé dans `format`, `temperature` 0, `num_ctx` fixé explicitement (sinon texte long tronqué). La `confiance` d'un petit modèle est peu fiable : vérifier aussi par code que date et référence figurent dans le texte. → tests verts avec LLM simulé, puis un essai réel réussi avec Ollama.
- [x] 5. **Service** : `POST /analyser` reçoit un PDF et renvoie `statut` (`range` ou `a_verifier`), `motif`, `nom`, `dossier`, champs extraits. → tests verts, dont caractères interdits dans le nom et Ollama indisponible (`a_verifier`).
- [x] 6. **Docker Compose** : n8n et service, en `network_mode: host` car Ollama n'écoute que sur `127.0.0.1` ; n8n et service liés eux aussi à `127.0.0.1` ; volume persistant pour n8n. → n8n s'ouvre sur le port 5678 et un PDF envoyé au service depuis n8n est analysé.
- [ ] 7. **Workflow n8n** (importé, testé avec un faux Drive ; reste la connexion Google et l'essai réel) : Drive (dépôt) → `/analyser` → aiguillage sur `statut` → Drive → Sheets. Un document à la fois, délai HTTP long (15 à 30 s mesurées par document court), branche d'erreur vers « À vérifier », doublons de nom gérés. Exporté sans secrets dans `workflows/tri_documents.json`. L'utilisateur connecte lui-même son compte Google. → un PDF valide, un douteux et un en erreur, déposés sur Drive, sont chacun bien placés et journalisés.
- [ ] 8. **Évaluation** : `python -m tri_documents.evaluate --corpus ./corpus_annote/`. → rapport : précision par type et part « À vérifier ».

## Serveur MCP

`tri_documents/mcp_serveur.py` (outils) et `google.py` (accès Drive et Sheets) : facultatif, indépendant du workflow n8n. Garder les écritures limitées aux trois dossiers du tri. Avant `tri_ranger_fichier`, faire confirmer les champs par l'utilisateur.

## Économie de tokens

- Tests : `pytest -q --tb=short`, ciblés sur le module modifié ; suite complète en fin d'étape.
- Chercher avec `grep`, puis lire seulement les lignes utiles. Pour un PDF, afficher un extrait du texte extrait.
- Tests OCR : Tesseract n'est que dans l'image `tri-documents-service`, ces tests sont sautés en local.
- Workflow n8n : lire ou modifier le JSON nœud par nœud (`jq`), jamais en entier.
- Réponses courtes : ce qui a changé, le résultat des tests, le point bloquant éventuel.
