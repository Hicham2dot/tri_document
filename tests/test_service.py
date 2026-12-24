import json

import httpx
import pytest
from fastapi.testclient import TestClient

from conftest import pdf_natif
from tri_documents import classification
from tri_documents.classification import raccourcir
from tri_documents.nommage import nettoyer
from tri_documents.service import app

REPONSE = dict(type="facture", date="2026-03-14", emetteur="Exemple SARL", destinataire="Client SAS",
               reference="FA-2026-0042", echeance="2026-04-14", confiance=0.95)


def envoyer(monkeypatch, contenu, reponse):
    def faux_post(url, **k):
        if isinstance(reponse, Exception):
            raise reponse
        texte = reponse if isinstance(reponse, str) else json.dumps(reponse)
        return httpx.Response(200, json={"message": {"content": texte}},
                              request=httpx.Request("POST", url))
    monkeypatch.setattr(classification.httpx, "post", faux_post)
    r = TestClient(app).post("/analyser", files={"fichier": ("scan 1.pdf", contenu, "application/pdf")})
    assert r.status_code == 200
    return r.json()


def test_range(monkeypatch, facture):
    r = envoyer(monkeypatch, pdf_natif(facture), REPONSE)
    assert r["statut"] == "range"
    assert r["nom"] == "2026-03-14_Exemple-SARL_Facture_FA-2026-0042.pdf"
    assert r["dossier"] == "2026/Facture"


@pytest.mark.parametrize("reponse, motif", [
    (REPONSE | {"date": None}, "date manquant"),
    (REPONSE | {"type": "devis"}, "invalide (type)"),
    ("pas du json", "réponse du modèle invalide"),
    (httpx.ConnectError("refusé"), "Ollama indisponible"),
])
def test_a_verifier_garde_le_nom(monkeypatch, facture, reponse, motif):
    r = envoyer(monkeypatch, pdf_natif(facture), reponse)
    assert (r["statut"], r["nom"]) == ("a_verifier", "scan 1.pdf")
    assert motif in r["motif"]


def test_pdf_corrompu(monkeypatch):
    assert "PDF illisible" in envoyer(monkeypatch, b"xx", REPONSE)["motif"]


def test_nettoyer():
    assert nettoyer('A/B: "C"_D\n') == "A-B-C-D"
    assert nettoyer("../..") == ""


def test_raccourcir():
    assert len(raccourcir("x" * 50000)) < 4100
