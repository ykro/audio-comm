#!/usr/bin/env python3
"""Escucha audio y decodifica el texto."""

import numpy as np
import sounddevice as sd
from rich.console import Console
from rich.live import Live
from rich.panel import Panel

console = Console()

# Configuracion (debe coincidir con encode.py)
SAMPLE_RATE = 44100
CHAR_DURATION = 0.1
FREQ_BASE = 400
FREQ_STEP = 25

CHARSET = " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~"

def freq_to_char(freq: float) -> str:
    """Convierte frecuencia al caracter correspondiente."""
    idx = round((freq - FREQ_BASE) / FREQ_STEP)
    if 0 <= idx < len(CHARSET):
        return CHARSET[idx]
    return "?"

def detect_frequency(audio_chunk: np.ndarray) -> float:
    """Detecta la frecuencia dominante usando FFT."""
    if len(audio_chunk) == 0:
        return 0

    # Aplicar ventana de Hanning
    windowed = audio_chunk * np.hanning(len(audio_chunk))

    # FFT
    fft = np.abs(np.fft.rfft(windowed))
    freqs = np.fft.rfftfreq(len(windowed), 1/SAMPLE_RATE)

    # Filtrar rango de frecuencias esperado
    min_freq = FREQ_BASE - 50
    max_freq = FREQ_BASE + (len(CHARSET) * FREQ_STEP) + 50
    mask = (freqs >= min_freq) & (freqs <= max_freq)

    if not np.any(mask):
        return 0

    fft_filtered = fft.copy()
    fft_filtered[~mask] = 0

    # Encontrar pico
    peak_idx = np.argmax(fft_filtered)
    return freqs[peak_idx]

def main():
    console.print("[cyan]Iniciando decodificador de audio...[/cyan]")
    console.print("[dim]Presiona Ctrl+C para detener[/dim]")
    console.print()

    samples_per_char = int(SAMPLE_RATE * CHAR_DURATION)
    decoded_text = ""
    buffer = np.array([])

    # Umbral de energia minima para detectar senal
    ENERGY_THRESHOLD = 0.01
    silence_counter = 0
    MAX_SILENCE = 20  # chunks de silencio antes de mostrar resultado

    def audio_callback(indata, frames, time, status):
        nonlocal buffer, decoded_text, silence_counter

        # Convertir a mono si es necesario
        audio = indata[:, 0] if len(indata.shape) > 1 else indata.flatten()
        buffer = np.concatenate([buffer, audio])

        # Procesar cuando tengamos suficientes muestras
        while len(buffer) >= samples_per_char:
            chunk = buffer[:samples_per_char]
            buffer = buffer[samples_per_char:]

            # Calcular energia del chunk
            energy = np.sqrt(np.mean(chunk**2))

            if energy > ENERGY_THRESHOLD:
                silence_counter = 0
                freq = detect_frequency(chunk)
                if freq > 0:
                    char = freq_to_char(freq)
                    decoded_text += char
            else:
                silence_counter += 1

    try:
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=1,
                          callback=audio_callback, blocksize=samples_per_char):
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

if __name__ == "__main__":
    main()
