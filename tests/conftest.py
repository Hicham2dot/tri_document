import io

import pytest
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.pdfgen import canvas

FACTURE = """Exemple SARL
12 rue des Lilas, Lyon
FACTURE N° FA-2026-0042
Date : 14 mars 2026
Client : Client SAS
Total TTC : 1 200,00 EUR
A régler avant le 14/04/2026"""


def pdf_natif(texte: str) -> bytes:
    tampon = io.BytesIO()
    c = canvas.Canvas(tampon)
    for i, ligne in enumerate(texte.splitlines()):
        c.drawString(60, 780 - 22 * i, ligne)
    c.showPage()
    c.save()
    return tampon.getvalue()


def pdf_scan(texte: str, flou: int = 0) -> bytes:
    image = Image.new("RGB", (1240, 1754), "white")
    ImageDraw.Draw(image).multiline_text(
        (100, 100), texte, fill="black", font=ImageFont.load_default(36), spacing=24
    )
    if flou:
        image = image.filter(ImageFilter.GaussianBlur(flou))
    tampon = io.BytesIO()
    image.save(tampon, "PDF", resolution=150)
    return tampon.getvalue()


@pytest.fixture
def facture() -> str:
    return FACTURE
