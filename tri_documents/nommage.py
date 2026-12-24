"""Nom et dossier de rangement d'un document validé."""
import re

from .schema import Document


def nettoyer(valeur: str, longueur: int = 60) -> str:
    valeur = re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*_\s]+', "-", valeur)
    return re.sub(r"-{2,}", "-", valeur)[:longueur].strip("-. ")


def nom_fichier(doc: Document) -> str:
    parties = [nettoyer(doc.emetteur or ""), doc.type.capitalize(), nettoyer(doc.reference or "")]
    if not doc.date or not all(parties):
        raise ValueError("champ clé vide")
    return "_".join([doc.date.isoformat(), *parties]) + ".pdf"


def dossier(doc: Document) -> str:
    if not doc.date:
        raise ValueError("champ clé vide")
    return f"{doc.date.year}/{doc.type.capitalize()}"
