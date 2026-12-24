"""Serveur MCP (stdio) du tri de documents.

Les résultats des outils sont lus par l'assistant qui les appelle : ils contiennent
des noms de fichiers et des champs extraits, jamais le texte complet des documents.
"""
import os
import sys
from datetime import date as Date
from pathlib import Path
from typing import Annotated, Literal

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import Field

from . import google, nommage
from .schema import Document

mcp = MCPServer("tri_documents")
LECTURE = ToolAnnotations(read_only_hint=True, open_world_hint=True)
ECRITURE = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=True)
IdFichier = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]+$", description="Identifiant Drive, donné par tri_lister_fichiers")]
Limite = Annotated[int, Field(ge=1, le=100)]


def _tri() -> google.Tri:
    return google.Tri(google.session())


def _service() -> str:
    return os.getenv("SERVICE_URL", "http://127.0.0.1:8000")


def _proteger(action):
    try:
        return action()
    except google.ErreurGoogle as e:
        raise ToolError(str(e)) from e
    except (httpx.HTTPError, OSError) as e:
        raise ToolError(f"Service injoignable ({type(e).__name__}) ; vérifiez « docker compose ps » et le réseau") from e


@mcp.tool(name="tri_etat", annotations=LECTURE)
def tri_etat() -> dict:
    """Indique si le service d'analyse, la connexion Google et la configuration sont prêts."""
    try:
        service = httpx.get(f"{_service()}/sante", timeout=5).status_code == 200
    except httpx.HTTPError:
        service = False
    return {"service_analyse": service, "google_connecte": google.JETON.exists(),
            "configuration_manquante": [f"ID_{n}" for n in ("DEPOT", "RANGEMENT", "A_VERIFIER", "JOURNAL")
                                        if not os.getenv(f"ID_{n}")]}


@mcp.tool(name="tri_lister_fichiers", annotations=LECTURE)
def tri_lister_fichiers(
    dossier: Literal["depot", "a_verifier", "rangement"],
    limite: Limite = 20,
    page: Annotated[str | None, Field(description="Valeur « page_suivante » de l'appel précédent")] = None,
) -> dict:
    """Liste les fichiers d'un dossier du tri, du plus récent au plus ancien."""
    def action():
        tri = _tri()
        r = tri.lister(tri.identifiant(dossier), limite, page)
        return {"fichiers": [{"id": f["id"], "nom": f["name"], "cree_le": f.get("createdTime"),
                              "est_dossier": f.get("mimeType") == google.MIME_DOSSIER} for f in r["files"]],
                "page_suivante": r.get("nextPageToken")}
    return _proteger(action)


@mcp.tool(name="tri_analyser_fichier", annotations=LECTURE)
def tri_analyser_fichier(fichier_id: IdFichier) -> dict:
    """Fait classer par Qwen, en local, un PDF de « Dépôt » ou « À vérifier ». Ne déplace rien. Prend 15 à 60 s."""
    def action():
        tri = _tri()
        f = tri.fichier(fichier_id)
        r = httpx.post(f"{_service()}/analyser", timeout=600,
                       files={"fichier": (f["name"], tri.telecharger(f), "application/pdf")})
        r.raise_for_status()
        return r.json()
    return _proteger(action)


@mcp.tool(name="tri_ranger_fichier", annotations=ECRITURE)
def tri_ranger_fichier(
    fichier_id: IdFichier,
    type: Literal["facture", "contrat", "courrier", "attestation"],
    date: Annotated[Date, Field(description="Date du document, AAAA-MM-JJ")],
    emetteur: Annotated[str, Field(min_length=1, max_length=200)],
    reference: Annotated[str, Field(min_length=1, max_length=200)],
) -> dict:
    """Range un PDF de « Dépôt » ou « À vérifier » avec des champs validés par l'utilisateur, puis le journalise.

    Demander à l'utilisateur de confirmer les champs avant l'appel.
    """
    def action():
        doc = Document(type=type, date=date, emetteur=emetteur, destinataire=None,
                       reference=reference, echeance=None, confiance=1)
        try:
            nom, chemin = nommage.nom_fichier(doc), nommage.dossier(doc)
        except ValueError as e:
            raise ToolError("L'émetteur et la référence doivent contenir des caractères utilisables") from e
        tri = _tri()
        tri.identifiant("journal")
        f = tri.fichier(fichier_id)
        tri.ranger(f, nom, chemin)
        resultat = {"nom": nom, "dossier": chemin, "journalise": True}
        try:
            tri.journaliser(doc.model_dump(mode="json") | {
                "nom_origine": f["name"], "statut": "range", "motif": "validé à la main",
                "nom": nom, "dossier": chemin, "confiance": "", "id_fichier": f["id"]})
        except (google.ErreurGoogle, OSError) as e:
            resultat |= {"journalise": False, "avertissement": f"fichier rangé, journal non écrit : {e}"}
        return resultat
    return _proteger(action)


@mcp.tool(name="tri_deposer_pdf", annotations=ECRITURE)
def tri_deposer_pdf(chemin: Annotated[str, Field(description="Chemin absolu d'un PDF de cette machine")]) -> dict:
    """Envoie un PDF local dans « Dépôt » sur Google Drive ; n8n le traite si le workflow est actif."""
    def action():
        p = Path(chemin).expanduser()
        if not p.is_file() or p.stat().st_size > google.TAILLE_MAX:
            raise ToolError("Fichier introuvable ou de plus de 25 Mo")
        contenu = p.read_bytes()
        if not contenu.startswith(b"%PDF-"):
            raise ToolError("Ce fichier n'est pas un PDF")
        return {"id": _tri().deposer(p.name, contenu), "nom": p.name}
    return _proteger(action)


@mcp.tool(name="tri_lire_journal", annotations=LECTURE)
def tri_lire_journal(limite: Limite = 20) -> dict:
    """Renvoie les dernières lignes du journal, la plus récente d'abord."""
    return _proteger(lambda: {"lignes": _tri().journal(limite)})


def main() -> None:
    google.charger_env()
    if "--connexion" in sys.argv:
        google.connexion()
    else:
        mcp.run()


if __name__ == "__main__":
    main()
