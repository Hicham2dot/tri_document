# Tri de documents administratifs

MVP Python (package `tri_documents`) : PDF déposé → texte → classification LLM → validation → rangement ou « À vérifier » → journal.

Lire dans `README.md` uniquement la section utile (`grep -n '^## ' README.md`) : **Schéma de sortie** (étape 2), **Configuration** (étapes 4 et 7), **Périmètre** (avant d'ajouter une fonctionnalité).

## Règles métier

- Dans le doute, « À vérifier » : confiance < `SEUIL_CONFIANCE`, champ clé vide, JSON invalide ou erreur d'extraction. Le fichier garde alors son nom d'origine.
- Nom : `AAAA-MM-JJ_Émetteur_Type_Référence.pdf`, rangé dans `Dossier/Année/Type/`.
- Tout document traité produit une ligne de journal, y compris en échec.
- Secrets dans `.env` (hors Git). Données de test anonymisées. N'envoyer au LLM que le texte nécessaire.

## Étapes

Faire une étape à la fois, dans l'ordre. Une étape est finie quand son critère est vérifié ; la cocher alors ici.

- [ ] 1. **Socle** : `.gitignore` (`.env`, `.venv`, corpus), `.env.example`, `requirements.txt`, package, `tests/`. → `pytest` se lance.
- [ ] 2. **Schéma** Pydantic et règles de validation. → tests verts : JSON valide, sans date, type inconnu, confiance basse.
- [ ] 3. **Extraction** : pypdf, repli Tesseract si le texte est vide. → tests verts : PDF natif, scan, scan flou, document vide.
- [ ] 4. **Classification** LLM en JSON strict. → tests verts avec LLM simulé, puis un essai réel réussi.
- [ ] 5. **Rangement** local : renommage, déplacement, « À vérifier ». → tests verts, dont collision de noms et caractères interdits.
- [ ] 6. **Chaîne locale** : `python -m tri_documents.run --source ./exemples/`, journal CSV. → chaque PDF source est rangé ou en « À vérifier », et journalisé.
- [ ] 7. **Google** : dépôt et rangement Drive, journal Sheets. → un PDF déposé sur Drive est traité de bout en bout.
- [ ] 8. **Évaluation** : `python -m tri_documents.evaluate --corpus ./corpus_annote/`. → rapport : précision par type et part « À vérifier ».

## Économie de tokens

- Tests : `pytest -q --tb=short`, ciblés sur le module modifié ; suite complète en fin d'étape.
- Chercher avec `grep`, puis lire seulement les lignes utiles. Pour un PDF, afficher un extrait du texte extrait.
- Réponses courtes : ce qui a changé, le résultat des tests, le point bloquant éventuel.
