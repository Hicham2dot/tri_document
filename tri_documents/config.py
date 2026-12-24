"""Configuration lue dans les variables d'environnement."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    ollama_host: str
    modele: str
    seuil_confiance: float


def charger() -> Config:
    seuil = float(os.getenv("SEUIL_CONFIANCE", "0.8"))
    if not 0 <= seuil <= 1:
        raise ValueError("SEUIL_CONFIANCE doit être compris entre 0 et 1")
    return Config(
        ollama_host=os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/"),
        modele=os.getenv("LLM_MODEL", "qwen3:4b-instruct"),
        seuil_confiance=seuil,
    )
