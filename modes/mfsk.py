"""MFSK - Multi-Frequency Shift Keying (4x mas rapido) con sincronizacion."""

import numpy as np
from .sync import (
    generate_sync_tone, detect_sync_tone, adaptive_threshold,
    calculate_energy, repeat_encode, repeat_decode, SAMPLE_RATE
)

SYMBOL_DURATION = 0.05  # 50ms por simbolo
REPETITIONS = 3  # Repetir cada simbolo 3 veces para correccion

# Canales de frecuencia mejor separados
CHANNELS = [
    (500, 50),    # Canal 0: 500-1250 Hz
    (1400, 50),   # Canal 1: 1400-2150 Hz
    (2300, 50),   # Canal 2: 2300-3050 Hz
    (3200, 50),   # Canal 3: 3200-3950 Hz
]


class MFSKMode:
    """Modo MFSK: 4 frecuencias simultaneas con sincronizacion y correccion."""

    name = "MFSK"
    description = "4 frecuencias simultaneas, ~30 chars/s (con correccion)"

    def _byte_to_nibbles(self, byte: int) -> list:
        """Convierte byte a 2 nibbles (4 bits cada uno)."""
        return [(byte >> 4) & 0x0F, byte & 0x0F]

    def _nibbles_to_byte(self, nibbles: list) -> int:
        """Convierte 2 nibbles a byte."""
        return (nibbles[0] << 4) | nibbles[1]

    def _generate_symbol(self, nibbles: list) -> np.ndarray:
        """Genera un simbolo con 4 frecuencias simultaneas."""
        t = np.linspace(0, SYMBOL_DURATION, int(SAMPLE_RATE * SYMBOL_DURATION), False)

        # Envelope suave para evitar clicks
        envelope = np.ones_like(t)
        fade_samples = int(SAMPLE_RATE * 0.005)
        envelope[:fade_samples] = np.linspace(0, 1, fade_samples)
        envelope[-fade_samples:] = np.linspace(1, 0, fade_samples)

        signal = np.zeros_like(t)
        for i, nibble in enumerate(nibbles):
            base_freq, step = CHANNELS[i]
            freq = base_freq + (nibble * step)
            signal += np.sin(2 * np.pi * freq * t)

        # Normalizar
        signal = signal / len(nibbles) * envelope
        return signal

    def _detect_symbol(self, chunk: np.ndarray) -> list:
        """Detecta las 4 frecuencias en un chunk con mejor precision."""
        if len(chunk) == 0:
            return [0, 0, 0, 0]

        # Zero-padding para mejor resolucion FFT
        padded_length = len(chunk) * 2
        padded = np.zeros(padded_length)
        padded[:len(chunk)] = chunk * np.hanning(len(chunk))

        fft = np.abs(np.fft.rfft(padded))
        freqs = np.fft.rfftfreq(padded_length, 1/SAMPLE_RATE)

        nibbles = []
        for base_freq, step in CHANNELS:
            min_f = base_freq - step
            max_f = base_freq + (16 * step) + step
            mask = (freqs >= min_f) & (freqs <= max_f)

            if not np.any(mask):
                nibbles.append(0)
                continue

            fft_channel = fft.copy()
            fft_channel[~mask] = 0

            # Encontrar pico con interpolacion parabolica
            peak_idx = np.argmax(fft_channel)

            if peak_idx > 0 and peak_idx < len(fft_channel) - 1:
                # Interpolacion para mayor precision
                alpha = fft_channel[peak_idx - 1]
                beta = fft_channel[peak_idx]
                gamma = fft_channel[peak_idx + 1]

                if beta > 0:
                    p = 0.5 * (alpha - gamma) / (alpha - 2*beta + gamma + 1e-10)
                    detected_freq = freqs[peak_idx] + p * (freqs[1] - freqs[0])
                else:
                    detected_freq = freqs[peak_idx]
            else:
                detected_freq = freqs[peak_idx]

            nibble = round((detected_freq - base_freq) / step)
            nibble = max(0, min(15, nibble))
            nibbles.append(nibble)

        return nibbles

    def encode(self, text: str) -> np.ndarray:
        """Codifica texto a audio usando MFSK con sync y repeticion."""
        # Convertir texto a bytes
        data = text.encode('utf-8')

        # Agregar header con longitud (2 bytes)
        length = len(data)
        header = bytes([length >> 8, length & 0xFF])
        data = header + data

        # Aplicar repeticion para correccion de errores
        data = repeat_encode(data, REPETITIONS)

        # Generar tono de sincronizacion
        sync = generate_sync_tone()
        audio = sync.copy()

        # Procesar 2 bytes a la vez (4 nibbles = 1 simbolo)
        for i in range(0, len(data), 2):
            byte1 = data[i] if i < len(data) else 0
            byte2 = data[i+1] if i+1 < len(data) else 0

            nibbles = self._byte_to_nibbles(byte1) + self._byte_to_nibbles(byte2)
            symbol = self._generate_symbol(nibbles)
            audio = np.concatenate([audio, symbol])

        return audio

    def decode_full(self, audio: np.ndarray) -> str:
        """Decodifica audio completo con deteccion de sync."""
        chunk_size = self.get_chunk_size()

        # Detectar inicio despues del sync tone
        start_pos = detect_sync_tone(audio)
        if start_pos == 0:
            # Fallback: buscar inicio de energia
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

            # Solo procesar si hay energia suficiente
            if calculate_energy(chunk) > adaptive_threshold(audio) * 0.5:
                nibbles = self._detect_symbol(chunk)
                byte1 = self._nibbles_to_byte(nibbles[:2])
                byte2 = self._nibbles_to_byte(nibbles[2:])
                raw_data += bytes([byte1, byte2])

            pos += chunk_size

        if len(raw_data) < 6:  # minimo header repetido
            return ""

        # Decodificar con votacion mayoritaria
        data = repeat_decode(raw_data, REPETITIONS)

        if len(data) < 2:
            return ""

        # Leer header
        length = (data[0] << 8) | data[1]

        # Validar longitud
        if length > len(data) - 2 or length > 1000:
            return ""

        text_data = data[2:2+length]

        try:
            return text_data.decode('utf-8', errors='replace')
        except:
            return ""

    def decode_chunk(self, chunk: np.ndarray) -> bytes:
        """Decodifica un solo chunk (para compatibilidad)."""
        nibbles = self._detect_symbol(chunk)
        byte1 = self._nibbles_to_byte(nibbles[:2])
        byte2 = self._nibbles_to_byte(nibbles[2:])
        return bytes([byte1, byte2])

    def get_chunk_size(self) -> int:
        """Tamano de chunk para decodificacion."""
        return int(SAMPLE_RATE * SYMBOL_DURATION)
