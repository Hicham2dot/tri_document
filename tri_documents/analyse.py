"""Chaîne complète : PDF en entrée, décision en sortie. Ne lève jamais d'erreur métier."""
from . import classification, extraction, nommage
from .config import Config
from .schema import motifs_de_doute

CHAMPS = ("type", "date", "emetteur", "destinataire", "reference", "echeance", "confiance")


def analyser(contenu: bytes, nom_origine: str, config: Config) -> dict:
    resultat = {
        "statut": "a_verifier", "motif": "", "nom_origine": nom_origine,
        "nom": nom_origine, "dossier": "", **dict.fromkeys(CHAMPS),
    }
    try:
        texte = extraction.extraire(contenu)
        doc = classification.classer(texte, config)
    except (extraction.ErreurExtraction, classification.ErreurClassification) as e:
        return resultat | {"motif": str(e)}
    resultat |= doc.model_dump(mode="json")
    motifs = motifs_de_doute(doc, texte, config.seuil_confiance)
    if not motifs:
        try:
            return resultat | {
                "statut": "range", "nom": nommage.nom_fichier(doc), "dossier": nommage.dossier(doc),
            }
        except ValueError as e:
            motifs = [str(e)]
    return resultat | {"motif": " ; ".join(motifs)}
