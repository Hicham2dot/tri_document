import pytest

from tri_documents import config


def test_valeurs_par_defaut(monkeypatch):
    for nom in ("OLLAMA_HOST", "LLM_MODEL", "SEUIL_CONFIANCE"):
        monkeypatch.delenv(nom, raising=False)
    c = config.charger()
    assert c.modele == "qwen3:4b-instruct"
    assert c.seuil_confiance == 0.8


def test_seuil_invalide(monkeypatch):
    monkeypatch.setenv("SEUIL_CONFIANCE", "8")
    with pytest.raises(ValueError):
        config.charger()
