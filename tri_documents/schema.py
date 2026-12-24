"""Schéma de sortie du LLM et règles qui décident du rangement."""
import re
import unicodedata
from datetime import date as Date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MOIS = ("janvier fevrier mars avril mai juin juillet aout "
        "septembre octobre novembre decembre").split()
FORMES_JURIDIQUES = {"sarl", "sas", "sasu", "sa", "eurl", "sci", "scop", "snc", "ei"}


class Document(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["facture", "contrat", "courrier", "attestation"]
    date: Date | None
    emetteur: str | None
    destinataire: str | None
    reference: str | None
    echeance: Date | None
    confiance: float = Field(ge=0, le=1)

    @field_validator("date", "echeance", "emetteur", "destinataire", "reference", mode="before")
    @classmethod
    def vide_devient_none(cls, v):
        if isinstance(v, str):
            v = v.strip()
            if v.lower() in {"", "null", "none", "n/a", "inconnu"}:
                return None
        return v


def normaliser(texte: str) -> str:
    sans_accents = "".join(
        c for c in unicodedata.normalize("NFKD", texte) if not unicodedata.combining(c)
    )
    return " ".join(sans_accents.lower().split())


def date_dans_texte(d: Date, texte: str) -> bool:
    t = normaliser(texte)
    j, m, a = d.day, d.month, d.year
    sep = r"\s?[/.\-]\s?"
    motifs = [
        rf"0?{j}{sep}0?{m}{sep}(?:{a}|{a % 100:02d})",
        rf"{a}{sep}0?{m}{sep}0?{j}",
        rf"0?{j}(?:\s?er)? {MOIS[m - 1]} {a}",
    ]
    return any(re.search(rf"(?<!\d){p}(?!\d)", t) for p in motifs)


def present(valeur: str, texte: str) -> bool:
    """Valeur présente en entier : « FA-2026-0 » n'est pas dans « FA-2026-0042 »."""
    caracteres = normaliser(valeur).replace(" ", "")
    if not caracteres:
        return False
    motif = r"\s*".join(map(re.escape, caracteres))
    return bool(re.search(
        rf"(?<![a-z0-9])(?<![a-z0-9][-/.]){motif}(?![-/.]?[a-z0-9])", normaliser(texte)
    ))


def motifs_de_doute(doc: Document, texte: str, seuil: float) -> list[str]:
    """Raisons d'envoyer le document en « À vérifier ». Liste vide : on peut ranger."""
    motifs = []
    if doc.confiance < seuil:
        motifs.append(f"confiance trop faible ({doc.confiance:.2f})")
    for champ in ("date", "emetteur", "reference"):
        if getattr(doc, champ) is None:
            motifs.append(f"{champ} manquant")
    if doc.date and not date_dans_texte(doc.date, texte):
        motifs.append("date absente du texte")
    if doc.reference and not present(doc.reference, texte):
        motifs.append("reference absente du texte")
    if doc.emetteur:
        if re.sub(r"[^a-z]", "", normaliser(doc.emetteur)) in FORMES_JURIDIQUES:
            motifs.append("emetteur incomplet")
        elif not present(doc.emetteur, texte):
            motifs.append("emetteur absent du texte")
    return motifs
