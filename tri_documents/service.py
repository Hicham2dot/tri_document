"""Point d'entrée HTTP appelé par n8n."""
from threading import Lock

from fastapi import FastAPI, File, HTTPException, UploadFile

from . import config
from .analyse import analyser

TAILLE_MAX = 25 * 1024 * 1024
app = FastAPI(title="Tri de documents")
_un_a_la_fois = Lock()  # Qwen occupe tout le processeur


@app.get("/sante")
def sante():
    return {"statut": "ok"}


@app.post("/analyser")
def analyser_pdf(fichier: UploadFile = File(...)):
    contenu = fichier.file.read(TAILLE_MAX + 1)
    if len(contenu) > TAILLE_MAX:
        raise HTTPException(413, "fichier trop volumineux")
    with _un_a_la_fois:
        return analyser(contenu, fichier.filename or "document.pdf", config.charger())
