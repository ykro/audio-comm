"""OFDM-lite - Multi-carrier con FSK por canal (robusto)."""

import numpy as np
from .sync import (
    generate_sync_tone, detect_sync_tone, adaptive_threshold,
    calculate_energy, repeat_encode, repeat_decode, SAMPLE_RATE
)

SYMBOL_DURATION = 0.06  # 60ms por simbolo
REPETITIONS = 2  # Repeticion para correccion

# 4 canales, cada uno con FSK de 4 frecuencias (2 bits por canal)
# 4 canales * 2 bits = 8 bits = 1 byte por simbolo
NUM_CHANNELS = 4
BITS_PER_CHANNEL = 2
FREQS_PER_CHANNEL = 4  # 2^2 = 4 frecuencias

# Canales bien separados en frecuencia
CHANNELS = [
    (500, 100),    # Canal 0: 500, 600, 700, 800 Hz
    (1000, 100),   # Canal 1: 1000, 1100, 1200, 1300 Hz
    (1500, 100),   # Canal 2: 1500, 1600, 1700, 1800 Hz
    (2000, 100),   # Canal 3: 2000, 2100, 2200, 2300 Hz
]


class OFDMMode:
    """Modo OFDM-lite: 4 canales FSK paralelos, robusto."""

    name = "OFDM"
    description = "4 canales FSK paralelos, ~15 chars/s (robusto)"

    def _byte_to_values(self, byte: int) -> list:
        """Convierte byte a 4 valores de 2 bits."""
        return [
            (byte >> 6) & 0x03,
            (byte >> 4) & 0x03,
            (byte >> 2) & 0x03,
            byte & 0x03,
        ]

    def _values_to_byte(self, values: list) -> int:
        """Convierte 4 valores de 2 bits a byte."""
        return (values[0] << 6) | (values[1] << 4) | (values[2] << 2) | values[3]

    def _generate_symbol(self, values: list) -> np.ndarray:
        """Genera simbolo con 4 frecuencias simultaneas."""
        t = np.linspace(0, SYMBOL_DURATION, int(SAMPLE_RATE * SYMBOL_DURATION), False)

        # Envelope suave
        envelope = np.ones_like(t)
        fade = int(SAMPLE_RATE * 0.008)
        envelope[:fade] = np.linspace(0, 1, fade)
        envelope[-fade:] = np.linspace(1, 0, fade)

        signal = np.zeros_like(t)
        for i, val in enumerate(values):
            base_freq, step = CHANNELS[i]
            freq = base_freq + (val * step)
            signal += np.sin(2 * np.pi * freq * t)

        # Normalizar
        signal = signal / NUM_CHANNELS * envelope
        return signal

    def _detect_symbol(self, chunk: np.ndarray) -> list:
        """Detecta las 4 frecuencias usando FFT."""
        if len(chunk) == 0:
            return [0, 0, 0, 0]

        # Zero-padding para mejor resolucion
        padded_length = len(chunk) * 2
        padded = np.zeros(padded_length)
        padded[:len(chunk)] = chunk * np.hanning(len(chunk))

        fft = np.abs(np.fft.rfft(padded))
        freqs = np.fft.rfftfreq(padded_length, 1/SAMPLE_RATE)

        values = []
        for base_freq, step in CHANNELS:
            min_f = base_freq - step/2
            max_f = base_freq + (FREQS_PER_CHANNEL * step) + step/2
            mask = (freqs >= min_f) & (freqs <= max_f)

            if not np.any(mask):
                values.append(0)
                continue

            fft_channel = fft.copy()
            fft_channel[~mask] = 0

            # Encontrar pico
            peak_idx = np.argmax(fft_channel)
            detected_freq = freqs[peak_idx]

            # Mapear a valor 0-3
            val = round((detected_freq - base_freq) / step)
            val = max(0, min(3, val))
            values.append(val)

        return values

    def encode(self, text: str) -> np.ndarray:
        """Codifica texto a audio usando OFDM-lite."""
        data = text.encode('utf-8')

        # Header con longitud (2 bytes)
        length = len(data)
        header = bytes([length >> 8, length & 0xFF])
        data = header + data

        # Aplicar repeticion
        data = repeat_encode(data, REPETITIONS)

        # Generar tono de sincronizacion
        sync = generate_sync_tone()
        audio = sync.copy()

        # 1 byte por simbolo
        for byte in data:
            values = self._byte_to_values(byte)
            symbol = self._generate_symbol(values)
            audio = np.concatenate([audio, symbol])

        return audio

    def decode_full(self, audio: np.ndarray) -> str:
        """Decodifica audio completo."""
        chunk_size = self.get_chunk_size()

        # Detectar inicio despues del sync tone
        start_pos = detect_sync_tone(audio)
        if start_pos == 0:
            threshold = adaptive_threshold(audio)
            for i in range(0, len(audio) - chunk_size, chunk_size // 4):
                if calculate_energy(audio[i:i + chunk_size // 2]) > threshold:
                    start_pos = i
                    break

        # Decodificar simbolos
        raw_data = b''
        pos = start_pos

        while pos + chunk_size <= len(audio):
            chunk = audio[pos:pos + chunk_size]

            if calculate_energy(chunk) > adaptive_threshold(audio) * 0.3:
                values = self._detect_symbol(chunk)
                byte = self._values_to_byte(values)
                raw_data += bytes([byte])

            pos += chunk_size

        if len(raw_data) < 4:
            return ""

        # Decodificar con votacion mayoritaria
        data = repeat_decode(raw_data, REPETITIONS)

        if len(data) < 2:
            return ""

        # Leer header
        length = (data[0] << 8) | data[1]

        if length > len(data) - 2 or length > 1000:
            return ""

        text_data = data[2:2+length]

        try:
            return text_data.decode('utf-8', errors='replace')
        except:
            return ""

    def decode_chunk(self, chunk: np.ndarray) -> bytes:
        """Decodifica un solo chunk."""
        values = self._detect_symbol(chunk)
        return bytes([self._values_to_byte(values)])

    def get_chunk_size(self) -> int:
        """Tamano de chunk para decodificacion."""
        return int(SAMPLE_RATE * SYMBOL_DURATION)
