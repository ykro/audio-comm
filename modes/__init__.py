"""Modos de modulacion para audio-comm."""

from .fsk import FSKMode
from .mfsk import MFSKMode
from .ofdm import OFDMMode
from .ofdm8 import OFDM8Mode

MODES = {
    "fsk": FSKMode,
    "mfsk": MFSKMode,
    "ofdm": OFDMMode,
    "ofdm8": OFDM8Mode,
}

def get_mode(name: str):
    """Obtiene una instancia del modo especificado."""
    if name not in MODES:
        raise ValueError(f"Modo desconocido: {name}. Disponibles: {list(MODES.keys())}")
    return MODES[name]()
