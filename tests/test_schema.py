from datetime import date

import pytest
from pydantic import ValidationError

from tri_documents.schema import Document, date_dans_texte, motifs_de_doute

BASE = dict(type="facture", date="2026-03-14", emetteur="Exemple SARL", destinataire="Client SAS",
            reference="FA-2026-0042", echeance=None, confiance=0.95)


def doc(**k):
    return Document(**(BASE | k))


def test_document_valide(facture):
    assert motifs_de_doute(doc(), facture, 0.8) == []


@pytest.mark.parametrize("champs, motif", [
    ({"date": None}, "date manquant"),
    ({"reference": " "}, "reference manquant"),
    ({"confiance": 0.5}, "confiance trop faible"),
    ({"date": "2026-03-15"}, "date absente du texte"),
    ({"reference": "FA-9"}, "reference absente du texte"),
    ({"reference": "FA-2026-0"}, "reference absente du texte"),
    ({"reference": "FA-2026"}, "reference absente du texte"),
    ({"reference": "2026-0042"}, "reference absente du texte"),
    ({"emetteur": "SARL"}, "emetteur incomplet"),
    ({"emetteur": "S.A.R.L."}, "emetteur incomplet"),
    ({"emetteur": "Dupont"}, "emetteur absent du texte"),
])
def test_doutes(champs, motif, facture):
    assert any(motif in m for m in motifs_de_doute(doc(**champs), facture, 0.8))


@pytest.mark.parametrize("champs", [{"type": "devis"}, {"confiance": 2}, {"date": "14 mars"}])
def test_schema_refuse(champs):
    with pytest.raises(ValidationError):
        doc(**champs)


@pytest.mark.parametrize("texte, attendu", [
    ("le 01/08/2026", True), ("1er août 2026", True), ("2026-08-01", True), ("1.8.26", True),
    ("11/08/2026", False), ("01/08/2025", False),
])
def test_formats_de_date(texte, attendu):
    assert date_dans_texte(date(2026, 8, 1), texte) is attendu
