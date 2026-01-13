"""FSK - Frequency Shift Keying (modo original)."""

import numpy as np

SAMPLE_RATE = 44100
CHAR_DURATION = 0.1  # 100ms por caracter
FREQ_BASE = 400
FREQ_STEP = 25

CHARSET = " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~"


class FSKMode:
    """Modo FSK: 1 frecuencia por caracter, 10 chars/s."""

    name = "FSK"
    description = "1 frecuencia por caracter, 10 chars/s"

    def char_to_freq(self, char: str) -> float:
        if char in CHARSET:
            return FREQ_BASE + (CHARSET.index(char) * FREQ_STEP)
        return FREQ_BASE

    def freq_to_char(self, freq: float) -> str:
        idx = round((freq - FREQ_BASE) / FREQ_STEP)
        if 0 <= idx < len(CHARSET):
            return CHARSET[idx]
        return "?"

    def generate_tone(self, freq: float, duration: float) -> np.ndarray:
        t = np.linspace(0, duration, int(SAMPLE_RATE * duration), False)
        envelope = np.ones_like(t)
        fade_samples = int(SAMPLE_RATE * 0.005)
        envelope[:fade_samples] = np.linspace(0, 1, fade_samples)
        envelope[-fade_samples:] = np.linspace(1, 0, fade_samples)
        return np.sin(2 * np.pi * freq * t) * envelope

    def encode(self, text: str) -> np.ndarray:
        """Codifica texto a audio."""
        audio = np.array([])
        for char in text:
            freq = self.char_to_freq(char)
            tone = self.generate_tone(freq, CHAR_DURATION)
            audio = np.concatenate([audio, tone])
        return audio

    def decode_chunk(self, chunk: np.ndarray) -> str:
        """Decodifica un chunk de audio a caracter."""
        if len(chunk) == 0:
            return ""

        windowed = chunk * np.hanning(len(chunk))
        fft = np.abs(np.fft.rfft(windowed))
        freqs = np.fft.rfftfreq(len(windowed), 1/SAMPLE_RATE)

        min_freq = FREQ_BASE - 50
        max_freq = FREQ_BASE + (len(CHARSET) * FREQ_STEP) + 50
        mask = (freqs >= min_freq) & (freqs <= max_freq)

        if not np.any(mask):
            return ""

        fft_filtered = fft.copy()
        fft_filtered[~mask] = 0

        peak_idx = np.argmax(fft_filtered)
        freq = freqs[peak_idx]

        return self.freq_to_char(freq)

    def get_chunk_size(self) -> int:
        """Tamano de chunk para decodificacion."""
        return int(SAMPLE_RATE * CHAR_DURATION)
