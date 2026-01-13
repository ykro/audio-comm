"""Utilidades de sincronizacion y correccion de errores."""

import numpy as np

SAMPLE_RATE = 44100

# Preambulo: tono de sincronizacion
SYNC_FREQ = 1000  # Hz
SYNC_DURATION = 0.15  # segundos
SYNC_PAUSE = 0.05  # pausa despues del sync

# Deteccion de energia
ENERGY_THRESHOLD_LOW = 0.005
ENERGY_THRESHOLD_HIGH = 0.02


def generate_sync_tone() -> np.ndarray:
    """Genera tono de sincronizacion."""
    t = np.linspace(0, SYNC_DURATION, int(SAMPLE_RATE * SYNC_DURATION), False)

    # Envelope suave
    envelope = np.ones_like(t)
    fade = int(SAMPLE_RATE * 0.01)
    envelope[:fade] = np.linspace(0, 1, fade)
    envelope[-fade:] = np.linspace(1, 0, fade)

    tone = np.sin(2 * np.pi * SYNC_FREQ * t) * envelope

    # Agregar pausa
    pause = np.zeros(int(SAMPLE_RATE * SYNC_PAUSE))
    return np.concatenate([tone, pause])


def detect_sync_tone(audio: np.ndarray, threshold: float = 0.3) -> int:
    """Detecta el inicio del tono de sincronizacion.

    Returns:
        Indice donde termina el sync tone, o 0 si no se detecta.
    """
    chunk_size = int(SAMPLE_RATE * 0.02)  # 20ms chunks
    sync_samples = int(SAMPLE_RATE * (SYNC_DURATION + SYNC_PAUSE))

    best_correlation = 0
    best_pos = 0

    # Generar referencia
    t = np.linspace(0, 0.02, chunk_size, False)
    ref_tone = np.sin(2 * np.pi * SYNC_FREQ * t)

    # Buscar en los primeros segundos
    search_range = min(len(audio), int(SAMPLE_RATE * 2))

    for i in range(0, search_range - chunk_size, chunk_size // 2):
        chunk = audio[i:i + chunk_size]

        # Correlacion con tono de referencia
        correlation = np.abs(np.correlate(chunk, ref_tone, mode='valid'))
        if len(correlation) > 0:
            max_corr = np.max(correlation) / (np.std(chunk) * len(ref_tone) + 1e-10)

            if max_corr > best_correlation:
                best_correlation = max_corr
                best_pos = i

    if best_correlation > threshold:
        # Retornar posicion despues del sync completo
        return best_pos + sync_samples

    return 0


def calculate_energy(chunk: np.ndarray) -> float:
    """Calcula energia RMS de un chunk."""
    return np.sqrt(np.mean(chunk ** 2))


def adaptive_threshold(audio: np.ndarray, percentile: float = 75) -> float:
    """Calcula umbral adaptativo basado en el audio."""
    chunk_size = int(SAMPLE_RATE * 0.05)
    energies = []

    for i in range(0, len(audio) - chunk_size, chunk_size):
        chunk = audio[i:i + chunk_size]
        energies.append(calculate_energy(chunk))

    if not energies:
        return ENERGY_THRESHOLD_HIGH

    # Usar percentil para distinguir señal de ruido
    noise_floor = np.percentile(energies, 25)
    signal_level = np.percentile(energies, percentile)

    # Umbral entre ruido y señal
    threshold = noise_floor + (signal_level - noise_floor) * 0.3
    return max(threshold, ENERGY_THRESHOLD_LOW)


def repeat_encode(data: bytes, repetitions: int = 3) -> bytes:
    """Codifica datos con repeticion para correccion de errores."""
    result = b''
    for byte in data:
        result += bytes([byte]) * repetitions
    return result


def repeat_decode(data: bytes, repetitions: int = 3) -> bytes:
    """Decodifica datos con votacion mayoritaria."""
    result = []

    for i in range(0, len(data), repetitions):
        chunk = data[i:i + repetitions]
        if len(chunk) == 0:
            break

        # Votacion mayoritaria
        votes = {}
        for byte in chunk:
            votes[byte] = votes.get(byte, 0) + 1

        winner = max(votes, key=votes.get)
        result.append(winner)

    return bytes(result)


def cross_correlate_sync(audio: np.ndarray, symbol_duration: float) -> list:
    """Encuentra los mejores puntos de inicio de simbolos usando correlacion."""
    symbol_samples = int(SAMPLE_RATE * symbol_duration)

    # Detectar donde empieza la señal
    start_pos = detect_sync_tone(audio)
    if start_pos == 0:
        # Buscar primer punto con energia significativa
        threshold = adaptive_threshold(audio)
        chunk_size = symbol_samples // 4

        for i in range(0, len(audio) - chunk_size, chunk_size):
            if calculate_energy(audio[i:i + chunk_size]) > threshold:
                start_pos = max(0, i - chunk_size)
                break

    # Generar lista de posiciones de simbolos
    positions = []
    pos = start_pos

    while pos + symbol_samples <= len(audio):
        positions.append(pos)
        pos += symbol_samples

    return positions
