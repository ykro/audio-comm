"""OFDM8 - 8 canales FSK paralelos para mayor velocidad."""

import numpy as np
from .sync import (
    generate_sync_tone, detect_sync_tone, adaptive_threshold,
    calculate_energy, repeat_encode, repeat_decode, SAMPLE_RATE
)

SYMBOL_DURATION = 0.08  # 80ms por simbolo (mas largo para mas canales)
REPETITIONS = 2  # Repeticion para correccion

# 8 canales, cada uno con FSK de 4 frecuencias (2 bits por canal)
# 8 canales * 2 bits = 16 bits = 2 bytes por simbolo
NUM_CHANNELS = 8
BITS_PER_CHANNEL = 2
FREQS_PER_CHANNEL = 4  # 2^2 = 4 frecuencias

# Canales distribuidos en el espectro audible (300-4000 Hz)
# Separacion de ~450 Hz entre canales para evitar interferencia
CHANNELS = [
    (350, 80),    # Canal 0: 350, 430, 510, 590 Hz
    (750, 80),    # Canal 1: 750, 830, 910, 990 Hz
    (1150, 80),   # Canal 2: 1150, 1230, 1310, 1390 Hz
    (1550, 80),   # Canal 3: 1550, 1630, 1710, 1790 Hz
    (1950, 80),   # Canal 4: 1950, 2030, 2110, 2190 Hz
    (2350, 80),   # Canal 5: 2350, 2430, 2510, 2590 Hz
    (2750, 80),   # Canal 6: 2750, 2830, 2910, 2990 Hz
    (3150, 80),   # Canal 7: 3150, 3230, 3310, 3390 Hz
]


class OFDM8Mode:
    """Modo OFDM8: 8 canales FSK paralelos, ~14 chars/s."""

    name = "OFDM8"
    description = "8 canales FSK paralelos, ~14 chars/s (rapido)"

    def _bytes_to_values(self, byte1: int, byte2: int) -> list:
        """Convierte 2 bytes a 8 valores de 2 bits."""
        return [
            (byte1 >> 6) & 0x03,
            (byte1 >> 4) & 0x03,
            (byte1 >> 2) & 0x03,
            byte1 & 0x03,
            (byte2 >> 6) & 0x03,
            (byte2 >> 4) & 0x03,
            (byte2 >> 2) & 0x03,
            byte2 & 0x03,
        ]

    def _values_to_bytes(self, values: list) -> tuple:
        """Convierte 8 valores de 2 bits a 2 bytes."""
        byte1 = (values[0] << 6) | (values[1] << 4) | (values[2] << 2) | values[3]
        byte2 = (values[4] << 6) | (values[5] << 4) | (values[6] << 2) | values[7]
        return byte1, byte2

    def _generate_symbol(self, values: list) -> np.ndarray:
        """Genera simbolo con 8 frecuencias simultaneas."""
        t = np.linspace(0, SYMBOL_DURATION, int(SAMPLE_RATE * SYMBOL_DURATION), False)

        # Envelope suave
        envelope = np.ones_like(t)
        fade = int(SAMPLE_RATE * 0.01)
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
        """Detecta las 8 frecuencias usando FFT."""
        if len(chunk) == 0:
            return [0] * 8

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
        """Codifica texto a audio usando OFDM8."""
        data = text.encode('utf-8')

        # Header con longitud (2 bytes)
        length = len(data)
        header = bytes([length >> 8, length & 0xFF])
        data = header + data

        # Padding para multiplo de 2
        if len(data) % 2 != 0:
            data += b'\x00'

        # Aplicar repeticion
        data = repeat_encode(data, REPETITIONS)

        # Generar tono de sincronizacion
        sync = generate_sync_tone()
        audio = sync.copy()

        # 2 bytes por simbolo
        for i in range(0, len(data), 2):
            byte1 = data[i]
            byte2 = data[i+1] if i+1 < len(data) else 0
            values = self._bytes_to_values(byte1, byte2)
            symbol = self._generate_symbol(values)
            audio = np.concatenate([audio, symbol])

        # Agregar silencio al final para asegurar decodificacion completa
        silence = np.zeros(int(SAMPLE_RATE * 0.1))
        audio = np.concatenate([audio, silence])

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

        # Calcular threshold una vez
        threshold = adaptive_threshold(audio) * 0.2

        # Decodificar simbolos
        raw_data = b''
        pos = start_pos

        while pos + chunk_size <= len(audio):
            chunk = audio[pos:pos + chunk_size]

            if calculate_energy(chunk) > threshold:
                values = self._detect_symbol(chunk)
                byte1, byte2 = self._values_to_bytes(values)
                raw_data += bytes([byte1, byte2])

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
        byte1, byte2 = self._values_to_bytes(values)
        return bytes([byte1, byte2])

    def get_chunk_size(self) -> int:
        """Tamano de chunk para decodificacion."""
        return int(SAMPLE_RATE * SYMBOL_DURATION)
