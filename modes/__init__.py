"""Modos de modulacion para audio-comm."""

from .fsk import FSKMode
from .mfsk import MFSKMode
from .ofdm import OFDMMode

MODES = {
    "fsk": FSKMode,
    "mfsk": MFSKMode,
    "ofdm": OFDMMode,
}

def get_mode(name: str):
    """Obtiene una instancia del modo especificado."""
    if name not in MODES:
        raise ValueError(f"Modo desconocido: {name}. Disponibles: {list(MODES.keys())}")
    return MODES[name]()
