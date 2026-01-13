#!/usr/bin/env python3
"""Codifica texto en audio usando diferentes modos de modulacion."""

import argparse
import numpy as np
from scipy.io import wavfile
from rich.console import Console

from modes import get_mode, MODES
from modes.air import encode_for_air

console = Console()
SAMPLE_RATE = 44100


def main():
    parser = argparse.ArgumentParser(description="Codifica texto en audio")
    parser.add_argument("text", help="Texto a codificar (max 500 chars)")
    parser.add_argument(
        "--mode", "-m",
        choices=list(MODES.keys()),
        default="fsk",
        help="Modo de modulacion (default: fsk)"
    )
    parser.add_argument(
        "--output", "-o",
        default="audio.wav",
        help="Archivo de salida (default: audio.wav)"
    )
    parser.add_argument(
        "--air", "-a",
        action="store_true",
        help="Optimizar audio para transmision por aire (boost de volumen)"
    )
    args = parser.parse_args()

    text = args.text
    max_chars = 500 if args.mode != "fsk" else 100

    if len(text) > max_chars:
        console.print(f"[yellow]Advertencia: texto truncado a {max_chars} caracteres[/yellow]")
        text = text[:max_chars]

    # Obtener modo
    mode = get_mode(args.mode)

    console.print(f"[cyan]Modo:[/cyan] {mode.name} - {mode.description}")
    console.print(f"[cyan]Codificando:[/cyan] {text}")
    console.print(f"[dim]Longitud: {len(text)} caracteres[/dim]")

    # Codificar
    audio = mode.encode(text)

    # Optimizar para aire si se solicita
    if args.air:
        console.print("[cyan]Aplicando optimizacion para aire...[/cyan]")
        audio = encode_for_air(audio, boost_db=3.0)

    # Normalizar a 16-bit
    audio_normalized = np.int16(audio * 32767 * 0.8)

    wavfile.write(args.output, SAMPLE_RATE, audio_normalized)

    duration = len(audio) / SAMPLE_RATE
    speed = len(text) / duration if duration > 0 else 0

    console.print(f"[green]Archivo generado:[/green] {args.output}")
    console.print(f"[dim]Duracion: {duration:.2f}s ({speed:.1f} chars/s)[/dim]")
    if args.air:
        console.print("[dim]Audio optimizado para transmision por aire[/dim]")


if __name__ == "__main__":
    main()
