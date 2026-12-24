"""Texte d'un PDF : pypdf d'abord, OCR Tesseract si le PDF est un scan."""
import io

import pypdf
import pypdfium2
import pytesseract

PAGES_MAX = 5
CARACTERES_MIN = 40


class ErreurExtraction(Exception):
    pass


def _suffisant(texte: str) -> bool:
    return sum(c.isalnum() for c in texte) >= CARACTERES_MIN


def _natif(contenu: bytes) -> str:
    pages = pypdf.PdfReader(io.BytesIO(contenu)).pages
    return "\n".join((p.extract_text() or "") for p in pages[:PAGES_MAX])


def _ocr(contenu: bytes) -> str:
    pdf = pypdfium2.PdfDocument(contenu)
    try:
        return "\n".join(
            pytesseract.image_to_string(
                pdf[i].render(scale=300 / 72).to_pil(), lang="fra", timeout=60
            )
            for i in range(min(len(pdf), PAGES_MAX))
        )
    finally:
        pdf.close()


def extraire(contenu: bytes) -> str:
    try:
        texte = _natif(contenu)
        if not _suffisant(texte):
            texte = _ocr(contenu)
    except Exception as e:
        raise ErreurExtraction(f"PDF illisible ({type(e).__name__})") from e
    if not _suffisant(texte):
        raise ErreurExtraction("texte vide ou illisible")
    return texte
