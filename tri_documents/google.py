"""Accès à Drive et Sheets pour le serveur MCP, limité aux dossiers du tri."""
import json
import os
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CLIENT = RACINE / "secrets" / "client_google.json"
JETON = RACINE / "secrets" / "jeton_google.json"
PORTEES = ["https://www.googleapis.com/auth/drive", "https://www.googleapis.com/auth/spreadsheets"]
DRIVE = "https://www.googleapis.com/drive/v3/files"
ENVOI = "https://www.googleapis.com/upload/drive/v3/files"
SHEETS = "https://sheets.googleapis.com/v4/spreadsheets"
MIME_DOSSIER = "application/vnd.google-apps.folder"
COLONNES = ["traite_le", "nom_origine", "statut", "motif", "nom", "dossier", "type", "date",
            "emetteur", "destinataire", "reference", "echeance", "confiance", "id_fichier"]
TAILLE_MAX = 25 * 1024 * 1024


class ErreurGoogle(Exception):
    pass


def charger_env(chemin: Path = RACINE / ".env") -> None:
    if chemin.exists():
        for ligne in chemin.read_text(encoding="utf-8").splitlines():
            cle, sep, valeur = ligne.partition("=")
            if sep and not cle.lstrip().startswith("#"):
                os.environ.setdefault(cle.strip(), valeur.strip())


def _ecrire_jeton(contenu: str) -> None:
    JETON.parent.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(JETON, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(contenu)


def connexion() -> None:
    """Ouvre le navigateur pour autoriser l'accès. À lancer une fois, à la main."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    if not CLIENT.exists():
        raise SystemExit(f"Fichier absent : {CLIENT}\nTéléchargez-y l'identifiant OAuth « Application de bureau ».")
    _ecrire_jeton(InstalledAppFlow.from_client_secrets_file(str(CLIENT), PORTEES)
                  .run_local_server(port=0).to_json())
    print("Connexion réussie.")


def session():
    from google.auth.exceptions import GoogleAuthError
    from google.auth.transport.requests import AuthorizedSession, Request
    from google.oauth2.credentials import Credentials

    aide = "lancez dans un terminal : .venv/bin/python -m tri_documents.mcp_serveur --connexion"
    if not JETON.exists():
        raise ErreurGoogle(f"Compte Google non connecté ; {aide}")
    try:
        acces = Credentials.from_authorized_user_file(str(JETON), PORTEES)
        if not acces.valid:
            acces.refresh(Request())
            _ecrire_jeton(acces.to_json())
    except (GoogleAuthError, ValueError) as e:
        raise ErreurGoogle(f"Connexion Google expirée ou invalide ; {aide}") from e
    return AuthorizedSession(acces)


def _q(valeur: str) -> str:
    return valeur.replace("\\", "\\\\").replace("'", "\\'")


class Tri:
    def __init__(self, http):
        self.http = http

    @staticmethod
    def identifiant(nom: str) -> str:
        valeur = os.getenv(f"ID_{nom.upper()}", "")
        if not valeur:
            raise ErreurGoogle(f"ID_{nom.upper()} n'est pas renseigné dans .env")
        return valeur

    def _appel(self, methode, url, **k):
        r = self.http.request(methode, url, timeout=60, **k)
        if r.status_code >= 400:
            try:
                detail = r.json()["error"]["message"]
            except (ValueError, KeyError, TypeError):
                detail = "sans détail"
            raise ErreurGoogle(f"Google a répondu {r.status_code} : {detail}")
        return r

    def chercher(self, requete, limite=1, page=None):
        p = {"q": requete, "pageSize": limite, "orderBy": "createdTime desc",
             "fields": "nextPageToken,files(id,name,mimeType,createdTime,parents)"}
        if page:
            p["pageToken"] = page
        return self._appel("GET", DRIVE, params=p).json()

    def lister(self, dossier_id, limite, page=None):
        return self.chercher(f"'{_q(dossier_id)}' in parents and trashed = false", limite, page)

    def fichier(self, fichier_id: str) -> dict:
        """Refuse tout fichier qui n'est pas dans « Dépôt » ou « À vérifier »."""
        f = self._appel("GET", f"{DRIVE}/{fichier_id}",
                        params={"fields": "id,name,size,mimeType,parents,trashed"}).json()
        permis = {self.identifiant("depot"), self.identifiant("a_verifier")}
        if f.get("trashed") or not permis & set(f.get("parents", [])):
            raise ErreurGoogle("Ce fichier n'est ni dans « Dépôt » ni dans « À vérifier »")
        if f.get("mimeType") != "application/pdf":
            raise ErreurGoogle("Ce fichier n'est pas un PDF")
        return f

    def telecharger(self, f: dict) -> bytes:
        if int(f.get("size", 0)) > TAILLE_MAX:
            raise ErreurGoogle("Fichier de plus de 25 Mo")
        return self._appel("GET", f"{DRIVE}/{f['id']}", params={"alt": "media"}).content

    def sous_dossier(self, nom: str, parent: str) -> str:
        trouve = self.chercher(f"name = '{_q(nom)}' and '{_q(parent)}' in parents and "
                               f"mimeType = '{MIME_DOSSIER}' and trashed = false")["files"]
        if trouve:
            return trouve[0]["id"]
        return self._appel("POST", DRIVE, json={"name": nom, "mimeType": MIME_DOSSIER,
                                                "parents": [parent]}).json()["id"]

    def ranger(self, f: dict, nom: str, chemin: str) -> None:
        cible = self.identifiant("rangement")
        for partie in chemin.split("/"):
            cible = self.sous_dossier(partie, cible)
        if self.chercher(f"name = '{_q(nom)}' and '{_q(cible)}' in parents and trashed = false")["files"]:
            raise ErreurGoogle(f"« {nom} » existe déjà dans {chemin} ; rien n'a été déplacé")
        self._appel("PATCH", f"{DRIVE}/{f['id']}", json={"name": nom},
                    params={"addParents": cible, "removeParents": ",".join(f["parents"])})

    def deposer(self, nom: str, contenu: bytes) -> str:
        meta = {"name": nom, "parents": [self.identifiant("depot")], "mimeType": "application/pdf"}
        lim = "tri-documents-limite"
        corps = (f"--{lim}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
                 f"--{lim}\r\nContent-Type: application/pdf\r\n\r\n").encode() + contenu + f"\r\n--{lim}--".encode()
        return self._appel("POST", ENVOI, params={"uploadType": "multipart"}, data=corps,
                           headers={"Content-Type": f"multipart/related; boundary={lim}"}).json()["id"]

    def journaliser(self, ligne: dict) -> None:
        ligne = {"traite_le": datetime.now().strftime("%Y-%m-%d %H:%M:%S")} | ligne
        self._appel("POST", f"{SHEETS}/{self.identifiant('journal')}/values/Journal!A1:append",
                    params={"valueInputOption": "RAW", "insertDataOption": "INSERT_ROWS"},
                    json={"values": [["" if ligne.get(c) is None else ligne[c] for c in COLONNES]]})

    def journal(self, limite: int) -> list[dict]:
        lignes = self._appel("GET", f"{SHEETS}/{self.identifiant('journal')}/values/Journal!A:N").json().get("values", [])
        if not lignes:
            return []
        entetes, *reste = lignes
        return [dict(zip(entetes, x)) for x in reste[-limite:]][::-1]
