"""Optimizaciones para transmision por aire (speaker -> mic)."""

import numpy as np
from .sync import SAMPLE_RATE, SYNC_FREQ, SYNC_DURATION

# Parametros de AGC
AGC_ATTACK = 0.01  # segundos
AGC_RELEASE = 0.1  # segundos
AGC_TARGET = 0.3   # nivel objetivo
AGC_MIN_GAIN = 0.1
AGC_MAX_GAIN = 10.0


def apply_agc(audio: np.ndarray) -> np.ndarray:
    """Aplica Automatic Gain Control para normalizar niveles.

    Ajusta dinamicamente la ganancia para mantener un nivel
    de senal constante, compensando variaciones de volumen
    en transmision por aire.
    """
    if len(audio) == 0:
        return audio

    # Calcular envolvente RMS en ventanas
    window_size = int(SAMPLE_RATE * 0.02)  # 20ms
    hop_size = window_size // 4

    output = np.zeros_like(audio)
    gain = 1.0

    # Parametros de tiempo
    attack_coef = 1 - np.exp(-1 / (SAMPLE_RATE * AGC_ATTACK))
    release_coef = 1 - np.exp(-1 / (SAMPLE_RATE * AGC_RELEASE))

    for i in range(0, len(audio), hop_size):
        end = min(i + window_size, len(audio))
        chunk = audio[i:end]

        # Calcular RMS
        rms = np.sqrt(np.mean(chunk ** 2) + 1e-10)

        # Calcular ganancia deseada
        if rms > 0.001:  # Solo ajustar si hay senal
            desired_gain = AGC_TARGET / rms
            desired_gain = np.clip(desired_gain, AGC_MIN_GAIN, AGC_MAX_GAIN)

            # Suavizar cambios de ganancia
            if desired_gain < gain:
                gain = gain + attack_coef * (desired_gain - gain)
            else:
                gain = gain + release_coef * (desired_gain - gain)

        # Aplicar ganancia
        output[i:end] = chunk * gain

    # Normalizar para evitar clipping
    max_val = np.max(np.abs(output))
    if max_val > 1.0:
        output = output / max_val

    return output


def apply_bandpass(audio: np.ndarray, low_freq: float = 300,
                   high_freq: float = 4000) -> np.ndarray:
    """Aplica filtro pasa-banda para reducir ruido.

    Elimina frecuencias fuera del rango de la senal OFDM.
    """
    if len(audio) == 0:
        return audio

    # FFT
    fft = np.fft.rfft(audio)
    freqs = np.fft.rfftfreq(len(audio), 1/SAMPLE_RATE)

    # Crear mascara con transiciones suaves
    mask = np.ones_like(fft, dtype=float)

    # Transicion baja (roll-off suave)
    low_transition = 50  # Hz
    for i, f in enumerate(freqs):
        if f < low_freq - low_transition:
            mask[i] = 0
        elif f < low_freq:
            mask[i] = (f - (low_freq - low_transition)) / low_transition

    # Transicion alta
    high_transition = 100  # Hz
    for i, f in enumerate(freqs):
        if f > high_freq + high_transition:
            mask[i] = 0
        elif f > high_freq:
            mask[i] = 1 - (f - high_freq) / high_transition

    # Aplicar mascara
    filtered_fft = fft * mask

    return np.fft.irfft(filtered_fft, len(audio))


def measure_snr(audio: np.ndarray) -> float:
    """Mide la relacion senal-ruido usando el tono de sync.

    Returns:
        SNR en dB, o -inf si no se detecta senal.
    """
    if len(audio) == 0:
        return float('-inf')

    # Buscar el tono de sync
    sync_samples = int(SAMPLE_RATE * SYNC_DURATION)

    # Analizar primeros 2 segundos
    search_range = min(len(audio), int(SAMPLE_RATE * 2))

    best_snr = float('-inf')
    chunk_size = int(SAMPLE_RATE * 0.05)  # 50ms

    for i in range(0, search_range - chunk_size, chunk_size // 2):
        chunk = audio[i:i + chunk_size]

        # FFT del chunk
        fft = np.abs(np.fft.rfft(chunk))
        freqs = np.fft.rfftfreq(len(chunk), 1/SAMPLE_RATE)

        # Encontrar energia en frecuencia de sync (1000 Hz)
        sync_idx = np.argmin(np.abs(freqs - SYNC_FREQ))

        # Energia de senal (alrededor de 1000 Hz)
        signal_mask = (freqs >= SYNC_FREQ - 50) & (freqs <= SYNC_FREQ + 50)
        signal_power = np.sum(fft[signal_mask] ** 2)

        # Energia de ruido (fuera de la banda de senal)
        noise_mask = ~signal_mask & (freqs >= 100) & (freqs <= 4000)
        noise_power = np.sum(fft[noise_mask] ** 2) / max(1, np.sum(noise_mask)) * np.sum(signal_mask)

        if noise_power > 0 and signal_power > noise_power:
            snr = 10 * np.log10(signal_power / noise_power)
            best_snr = max(best_snr, snr)

    return best_snr


def detect_signal_quality(audio: np.ndarray) -> dict:
    """Analiza la calidad de la senal recibida.

    Returns:
        Diccionario con metricas de calidad.
    """
    if len(audio) == 0:
        return {
            "quality": "none",
            "snr_db": float('-inf'),
            "level": 0,
            "recommended_mode": None
        }

    # Medir SNR
    snr = measure_snr(audio)

    # Medir nivel de senal
    rms = np.sqrt(np.mean(audio ** 2))
    peak = np.max(np.abs(audio))

    # Determinar calidad
    if snr > 20:
        quality = "excelente"
        recommended = "ofdm8"  # Modo rapido
    elif snr > 10:
        quality = "buena"
        recommended = "ofdm"   # Modo estandar
    elif snr > 5:
        quality = "regular"
        recommended = "ofdm"   # Con repeticion
    elif snr > 0:
        quality = "baja"
        recommended = "mfsk"   # Mas robusto
    else:
        quality = "muy_baja"
        recommended = "mfsk"   # Mas redundancia

    return {
        "quality": quality,
        "snr_db": round(snr, 1) if snr > float('-inf') else None,
        "level": round(rms, 4),
        "peak": round(peak, 4),
        "recommended_mode": recommended
    }


def preprocess_for_air(audio: np.ndarray) -> np.ndarray:
    """Preprocesa audio recibido por aire para mejor decodificacion.

    Aplica: filtro pasa-banda, AGC, normalizacion.
    """
    if len(audio) == 0:
        return audio

    # 1. Filtro pasa-banda para eliminar ruido fuera de banda
    filtered = apply_bandpass(audio, low_freq=250, high_freq=4500)

    # 2. AGC para normalizar niveles
    normalized = apply_agc(filtered)

    return normalized


def encode_for_air(audio: np.ndarray, boost_db: float = 3.0) -> np.ndarray:
    """Optimiza audio para transmision por aire.

    Aplica: boost de volumen, limitador suave.
    """
    if len(audio) == 0:
        return audio

    # Boost
    gain = 10 ** (boost_db / 20)
    boosted = audio * gain

    # Limitador suave (tanh)
    limited = np.tanh(boosted)

    # Normalizar
    max_val = np.max(np.abs(limited))
    if max_val > 0:
        limited = limited / max_val * 0.95

    return limited
