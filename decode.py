#!/usr/bin/env python3
"""Escucha audio y decodifica el texto."""

import argparse
import numpy as np
import sounddevice as sd
from scipy.io import wavfile
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.table import Table

from modes import get_mode, MODES
from modes.air import preprocess_for_air, detect_signal_quality

console = Console()
SAMPLE_RATE = 44100


def decode_realtime(mode):
    """Decodifica audio en tiempo real desde microfono (solo FSK)."""
    console.print("[cyan]Iniciando decodificador en tiempo real...[/cyan]")
    console.print("[dim]Presiona Ctrl+C para detener[/dim]")
    console.print()

    chunk_size = mode.get_chunk_size()
    decoded_text = ""
    buffer = np.array([])
    ENERGY_THRESHOLD = 0.01

    def audio_callback(indata, frames, time, status):
        nonlocal buffer, decoded_text

        audio = indata[:, 0] if len(indata.shape) > 1 else indata.flatten()
        buffer = np.concatenate([buffer, audio])

        while len(buffer) >= chunk_size:
            chunk = buffer[:chunk_size]
            buffer = buffer[chunk_size:]

            energy = np.sqrt(np.mean(chunk**2))

            if energy > ENERGY_THRESHOLD:
                char = mode.decode_chunk(chunk)
                if char:
                    decoded_text += char

    try:
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=1,
                          callback=audio_callback, blocksize=chunk_size):
            with Live(Panel("[dim]Esperando senal...[/dim]"), refresh_per_second=10, console=console) as live:
                while True:
                    if decoded_text:
                        live.update(Panel(f"[green]{decoded_text}[/green]", title="Decodificado"))
                    sd.sleep(100)

    except KeyboardInterrupt:
        console.print()
        if decoded_text:
            console.print(f"\n[green]Texto final:[/green] {decoded_text}")
        else:
            console.print("\n[yellow]No se detecto ninguna senal[/yellow]")


def decode_file(mode, filepath: str, use_air: bool = False):
    """Decodifica audio desde archivo WAV."""
    console.print(f"[cyan]Decodificando archivo:[/cyan] {filepath}")

    try:
        sample_rate, audio = wavfile.read(filepath)
    except FileNotFoundError:
        console.print(f"[red]Error: No se encontro el archivo {filepath}[/red]")
        return

    # Normalizar a float
    if audio.dtype == np.int16:
        audio = audio.astype(np.float64) / 32767
    elif audio.dtype == np.int32:
        audio = audio.astype(np.float64) / 2147483647

    # Convertir a mono si es estereo
    if len(audio.shape) > 1:
        audio = audio[:, 0]

    # Preprocesar para transmision por aire
    if use_air:
        console.print("[cyan]Aplicando preprocesamiento para aire...[/cyan]")

        # Analizar calidad de senal
        quality = detect_signal_quality(audio)

        table = Table(title="Calidad de Senal")
        table.add_column("Metrica", style="cyan")
        table.add_column("Valor", style="green")

        table.add_row("Calidad", quality["quality"])
        table.add_row("SNR", f"{quality['snr_db']} dB" if quality["snr_db"] else "N/A")
        table.add_row("Nivel RMS", str(quality["level"]))
        table.add_row("Modo recomendado", quality["recommended_mode"] or "N/A")

        console.print(table)

        # Aplicar preprocesamiento
        audio = preprocess_for_air(audio)

    # Usar decode_full para MFSK y OFDM
    if hasattr(mode, 'decode_full'):
        text = mode.decode_full(audio)
    else:
        # Para FSK, decodificar chunk por chunk
        chunk_size = mode.get_chunk_size()
        text = ""
        for i in range(0, len(audio), chunk_size):
            chunk = audio[i:i+chunk_size]
            if len(chunk) >= chunk_size * 0.8:
                char = mode.decode_chunk(chunk)
                if char:
                    text += char

    if text:
        console.print(Panel(f"[green]{text}[/green]", title="Decodificado"))
    else:
        console.print("[yellow]No se pudo decodificar el mensaje[/yellow]")


def decode_recording(mode, duration: float, use_air: bool = False):
    """Graba audio y luego decodifica."""
    console.print(f"[cyan]Grabando {duration}s de audio...[/cyan]")

    audio = sd.rec(int(SAMPLE_RATE * duration), samplerate=SAMPLE_RATE,
                   channels=1, dtype=np.float64)
    sd.wait()

    console.print("[cyan]Decodificando...[/cyan]")

    audio = audio.flatten()

    # Preprocesar para transmision por aire
    if use_air:
        console.print("[cyan]Aplicando preprocesamiento para aire...[/cyan]")

        quality = detect_signal_quality(audio)

        table = Table(title="Calidad de Senal")
        table.add_column("Metrica", style="cyan")
        table.add_column("Valor", style="green")

        table.add_row("Calidad", quality["quality"])
        table.add_row("SNR", f"{quality['snr_db']} dB" if quality["snr_db"] else "N/A")
        table.add_row("Nivel RMS", str(quality["level"]))
        table.add_row("Modo recomendado", quality["recommended_mode"] or "N/A")

        console.print(table)

        audio = preprocess_for_air(audio)

    if hasattr(mode, 'decode_full'):
        text = mode.decode_full(audio)
    else:
        chunk_size = mode.get_chunk_size()
        text = ""
        ENERGY_THRESHOLD = 0.01
        for i in range(0, len(audio), chunk_size):
            chunk = audio[i:i+chunk_size]
            if len(chunk) >= chunk_size * 0.8:
                energy = np.sqrt(np.mean(chunk**2))
                if energy > ENERGY_THRESHOLD:
                    char = mode.decode_chunk(chunk)
                    if char:
                        text += char

    if text:
        console.print(Panel(f"[green]{text}[/green]", title="Decodificado"))
    else:
        console.print("[yellow]No se pudo decodificar el mensaje[/yellow]")


def main():
    parser = argparse.ArgumentParser(description="Decodifica audio a texto")
    parser.add_argument(
        "--mode", "-m",
        choices=list(MODES.keys()),
        default="fsk",
        help="Modo de modulacion (default: fsk)"
    )
    parser.add_argument(
        "--file", "-f",
        help="Decodificar desde archivo WAV"
    )
    parser.add_argument(
        "--record", "-r",
        type=float,
        help="Grabar N segundos y decodificar"
    )
    parser.add_argument(
        "--air", "-a",
        action="store_true",
        help="Aplicar preprocesamiento para transmision por aire (AGC, filtro)"
    )
    args = parser.parse_args()

    mode = get_mode(args.mode)
    console.print(f"[cyan]Modo:[/cyan] {mode.name} - {mode.description}")

    if args.file:
        decode_file(mode, args.file, use_air=args.air)
    elif args.record:
        decode_recording(mode, args.record, use_air=args.air)
    else:
        if args.mode == "fsk":
            decode_realtime(mode)
        else:
            console.print("[yellow]Modos MFSK/OFDM requieren --file o --record[/yellow]")
            console.print("[dim]Ejemplo: decode.py -m ofdm -f audio.wav[/dim]")
            console.print("[dim]Ejemplo: decode.py -m ofdm -r 5 --air[/dim]")


if __name__ == "__main__":
    main()
