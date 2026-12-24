import json
import re
import subprocess
import sys

import pytest

from tri_documents import google, mcp_serveur as m


class Reponse:
    def __init__(self, corps, code=200):
        self.corps, self.status_code, self.content = corps, code, b"%PDF-1"

    def json(self):
        return self.corps


class FauxGoogle:
    def __init__(self):
        self.f = {"p1": dict(id="p1", name="scan.pdf", parents=["VERIF"], mimeType="application/pdf", size="9"),
                  "x": dict(id="x", name="prive.pdf", parents=["AILLEURS"], mimeType="application/pdf")}
        self.lignes, self.journal_en_panne = [], False

    def request(self, methode, url, params=None, json=None, **k):
        if "spreadsheets" in url:
            if self.journal_en_panne:
                return Reponse({"error": {"message": "panne"}}, 500)
            if methode == "POST":
                self.lignes += json["values"]
                return Reponse({})
            return Reponse({"values": [google.COLONNES, *self.lignes]})
        if methode == "POST":
            i = f"n{len(self.f)}"
            self.f[i] = {"id": i, **json}
            return Reponse(self.f[i])
        if methode == "PATCH":
            self.f[url.split("/")[-1]] |= {"name": json["name"], "parents": [params["addParents"]]}
            return Reponse({})
        if params.get("q"):
            nom = re.search(r"name = '(.*?)' and", params["q"])
            parent = re.search(r"'([^']*)' in parents", params["q"])[1]
            return Reponse({"files": [f for f in self.f.values()
                                      if parent in f["parents"] and (not nom or f["name"] == nom[1])]})
        return Reponse(dict(self.f[url.split("/")[-1]]))


@pytest.fixture
def faux(monkeypatch):
    for n, v in dict(DEPOT="DEPOT", RANGEMENT="RANG", A_VERIFIER="VERIF", JOURNAL="J").items():
        monkeypatch.setenv(f"ID_{n}", v)
    g = FauxGoogle()
    monkeypatch.setattr(google, "session", lambda: g)
    return g


CHAMPS = dict(type="facture", date="2026-03-14", emetteur="Exemple SARL", reference="FA-1")


def test_ranger_et_journaliser(faux):
    r = m.tri_ranger_fichier("p1", **CHAMPS)
    assert r == {"nom": "2026-03-14_Exemple-SARL_Facture_FA-1.pdf", "dossier": "2026/Facture", "journalise": True}
    type_ = faux.f[faux.f["p1"]["parents"][0]]
    assert (type_["name"], faux.f[type_["parents"][0]]["name"]) == ("Facture", "2026")
    assert m.tri_lire_journal()["lignes"][0]["nom_origine"] == "scan.pdf"


def test_refuse_un_fichier_hors_du_tri(faux):
    for outil in (m.tri_analyser_fichier, lambda i: m.tri_ranger_fichier(i, **CHAMPS)):
        with pytest.raises(m.ToolError, match="ni dans"):
            outil("x")
    assert faux.f["x"]["parents"] == ["AILLEURS"]


def test_refuse_un_doublon(faux):
    m.tri_ranger_fichier("p1", **CHAMPS)
    faux.f["p2"] = faux.f["p1"] | {"id": "p2", "name": "b.pdf", "parents": ["VERIF"]}
    with pytest.raises(m.ToolError, match="existe déjà"):
        m.tri_ranger_fichier("p2", **CHAMPS)
    assert faux.f["p2"]["parents"] == ["VERIF"]


def test_journal_en_panne_est_signale(faux):
    faux.journal_en_panne = True
    r = m.tri_ranger_fichier("p1", **CHAMPS)
    assert r["journalise"] is False and "journal non écrit" in r["avertissement"]


def test_depot_refuse_un_non_pdf(faux, tmp_path):
    p = tmp_path / "secret.txt"
    p.write_text("x")
    with pytest.raises(m.ToolError, match="pas un PDF"):
        m.tri_deposer_pdf(str(p))


def test_protocole_stdio():
    """Le vrai serveur répond au protocole MCP."""
    p = subprocess.Popen([sys.executable, "-m", "tri_documents.mcp_serveur"], text=True, cwd=google.RACINE,
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    def envoyer(o):
        p.stdin.write(json.dumps({"jsonrpc": "2.0", **o}) + "\n")
        p.stdin.flush()
        return json.loads(p.stdout.readline()) if "id" in o else None
    try:
        envoyer({"id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}})
        envoyer({"method": "notifications/initialized"})
        outils = {o["name"]: o for o in envoyer({"id": 2, "method": "tools/list"})["result"]["tools"]}
        assert set(outils) == {"tri_etat", "tri_lister_fichiers", "tri_analyser_fichier",
                               "tri_ranger_fichier", "tri_deposer_pdf", "tri_lire_journal"}
        assert outils["tri_lister_fichiers"]["annotations"]["readOnlyHint"] is True
        r = envoyer({"id": 3, "method": "tools/call", "params": {"name": "tri_etat", "arguments": {}}})
        assert "service_analyse" in r["result"]["content"][0]["text"]
        r = envoyer({"id": 4, "method": "tools/call", "params": {
            "name": "tri_lister_fichiers", "arguments": {"dossier": "ailleurs"}}})
        assert r.get("error") or r["result"]["isError"]
    finally:
        p.kill()
