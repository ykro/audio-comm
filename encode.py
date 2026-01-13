#!/usr/bin/env python3
"""Codifica texto en audio usando FSK simplificado."""

import sys
import numpy as np
from scipy.io import wavfile
from rich.console import Console

console = Console()

# Configuracion
SAMPLE_RATE = 44100
CHAR_DURATION = 0.1  # segundos por caracter
FREQ_BASE = 400  # Hz frecuencia base
FREQ_STEP = 25   # Hz incremento por caracter

# Caracteres soportados (ASCII imprimibles basicos)
CHARSET = " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~"

def char_to_freq(char: str) -> float:
    """Convierte un caracter a su frecuencia correspondiente."""
    if char in CHARSET:
        idx = CHARSET.index(char)
        return FREQ_BASE + (idx * FREQ_STEP)
    return FREQ_BASE  # caracter no soportado = espacio

def generate_tone(freq: float, duration: float) -> np.ndarray:
    """Genera una onda sinusoidal para la frecuencia dada."""
    t = np.linspace(0, duration, int(SAMPLE_RATE * duration), False)
    # Aplicar envelope para evitar clicks
    envelope = np.ones_like(t)
    fade_samples = int(SAMPLE_RATE * 0.005)  # 5ms fade
    envelope[:fade_samples] = np.linspace(0, 1, fade_samples)
    envelope[-fade_samples:] = np.linspace(1, 0, fade_samples)
    return np.sin(2 * np.pi * freq * t) * envelope

def encode_text(text: str) -> np.ndarray:
    """Codifica texto completo en audio."""
    audio = np.array([])
    for char in text:
        freq = char_to_freq(char)
        tone = generate_tone(freq, CHAR_DURATION)
        audio = np.concatenate([audio, tone])
    return audio

def main():
    if len(sys.argv) < 2:
        console.print("[red]Uso: python encode.py \"texto a codificar\"[/red]")
        sys.exit(1)

    text = sys.argv[1]

    if len(text) > 100:
        console.print("[yellow]Advertencia: texto truncado a 100 caracteres[/yellow]")
        text = text[:100]

    console.print(f"[cyan]Codificando:[/cyan] {text}")
    console.print(f"[dim]Longitud: {len(text)} caracteres[/dim]")

    audio = encode_text(text)

    # Normalizar a 16-bit
    audio_normalized = np.int16(audio * 32767 * 0.8)

    output_file = "audio.wav"
    wavfile.write(output_file, SAMPLE_RATE, audio_normalized)

    duration = len(audio) / SAMPLE_RATE
    console.print(f"[green]Archivo generado:[/green] {output_file}")
    console.print(f"[dim]Duracion: {duration:.2f}s[/dim]")

if __name__ == "__main__":
    main()
