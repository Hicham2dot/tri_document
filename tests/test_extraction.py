import shutil

import pytest

from conftest import pdf_natif, pdf_scan
from tri_documents.extraction import ErreurExtraction, extraire

ocr = pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract absent (présent dans l'image)")


def test_pdf_natif(facture):
    assert "FA-2026-0042" in extraire(pdf_natif(facture))


@ocr
def test_scan(facture):
    assert "FA-2026-0042" in extraire(pdf_scan(facture))


@ocr
@pytest.mark.parametrize("contenu", [pdf_scan("Facture 42", flou=40), pdf_natif("")])
def test_flou_ou_vide(contenu):
    with pytest.raises(ErreurExtraction, match="vide ou illisible"):
        extraire(contenu)


def test_fichier_corrompu():
    with pytest.raises(ErreurExtraction, match="PDF illisible"):
        extraire(b"pas un pdf")
