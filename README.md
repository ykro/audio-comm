# Audio-Comm

Comunicacion de texto a traves de senales de audio usando diferentes modos de modulacion.

## Modos disponibles

| Modo | Velocidad | Descripcion | Robustez |
|------|-----------|-------------|----------|
| **FSK** | ~10 chars/s | 1 frecuencia por caracter | Media |
| **MFSK** | ~11 chars/s | 4 frecuencias simultaneas | Alta |
| **OFDM** | ~7 chars/s | 4 canales FSK paralelos | Alta |

Los modos MFSK y OFDM incluyen:
- Tono de sincronizacion (preambulo)
- Correccion de errores por repeticion
- Deteccion adaptativa de energia

## Requisitos

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) (gestor de paquetes)
- Microfono (para decodificar en tiempo real)
- Parlantes o audifonos (para transmitir)

## Instalacion

```bash
cd audio-comm
uv sync
```

## Uso

### Codificar texto a audio

```bash
# Modo FSK (default, compatible con version anterior)
uv run python encode.py "tu mensaje"

# Modo MFSK (4 frecuencias simultaneas, con correccion)
uv run python encode.py "tu mensaje" --mode mfsk

# Modo OFDM (4 canales paralelos, muy robusto)
uv run python encode.py "tu mensaje" --mode ofdm

# Especificar archivo de salida
uv run python encode.py "mensaje" --mode mfsk -o salida.wav
```

**Ejemplo:**
```
$ uv run python encode.py "Hola mundo!" --mode mfsk

Modo: MFSK - 4 frecuencias simultaneas, ~30 chars/s (con correccion)
Codificando: Hola mundo!
Longitud: 11 caracteres
Archivo generado: audio.wav
Duracion: 1.15s (9.6 chars/s)
```

### Decodificar audio

```bash
# Desde archivo (recomendado para MFSK/OFDM)
uv run python decode.py --mode mfsk --file audio.wav

# Tiempo real desde microfono (solo FSK)
uv run python decode.py

# Grabar N segundos y decodificar
uv run python decode.py --mode mfsk --record 5
```

**Ejemplo:**
```
$ uv run python decode.py --mode mfsk --file audio.wav

Modo: MFSK - 4 frecuencias simultaneas, ~30 chars/s (con correccion)
Decodificando archivo: audio.wav
╭──────────────────── Decodificado ────────────────────╮
│ Hola mundo!                                          │
╰──────────────────────────────────────────────────────╯
```

## Prueba rapida

### Opcion 1: Decodificar desde archivo (mas confiable)

```bash
# Codificar
uv run python encode.py "Mensaje de prueba" --mode mfsk

# Decodificar
uv run python decode.py --mode mfsk --file audio.wav
```

### Opcion 2: Transmision por aire

1. **Terminal 1** - Decodificador:
   ```bash
   uv run python decode.py --mode mfsk --record 5
   ```

2. **Terminal 2** - Reproduce el audio:
   ```bash
   uv run python encode.py "Hola!" --mode mfsk
   afplay audio.wav  # macOS
   ```

## Arquitectura tecnica

### Modo FSK (Frequency Shift Keying)
- 1 frecuencia por caracter ASCII
- Frecuencia base: 400 Hz
- Incremento: 25 Hz por caracter
- Rango: 400-2775 Hz
- Sin correccion de errores

### Modo MFSK (Multi-FSK)
- 4 canales de frecuencia simultaneos
- Cada canal codifica 4 bits (nibble)
- 2 bytes por simbolo (50ms)
- **Sincronizacion**: Tono de 1000 Hz por 150ms
- **Correccion**: Cada byte se repite 3 veces (votacion mayoritaria)
- Canales: 500-1250 Hz, 1400-2150 Hz, 2300-3050 Hz, 3200-3950 Hz

### Modo OFDM-lite
- 4 canales FSK paralelos
- Cada canal usa 4 frecuencias (2 bits)
- 1 byte por simbolo (60ms)
- **Sincronizacion**: Tono de 1000 Hz por 150ms
- **Correccion**: Cada byte se repite 2 veces
- Canales bien separados: 500, 1000, 1500, 2000 Hz base

### Modulo de sincronizacion (`modes/sync.py`)
- Generacion de tono de sincronizacion
- Deteccion de inicio de mensaje
- Umbral adaptativo de energia
- Funciones de repeticion/votacion para correccion de errores

## Especificaciones

| Parametro | FSK | MFSK | OFDM |
|-----------|-----|------|------|
| Sample rate | 44100 Hz | 44100 Hz | 44100 Hz |
| Bits por muestra | 16-bit | 16-bit | 16-bit |
| Duracion simbolo | 100 ms | 50 ms | 60 ms |
| Bytes por simbolo | ~1 | 2 | 1 |
| Repeticiones | 1 | 3 | 2 |
| Sync tone | No | Si | Si |
| Max caracteres | 100 | 500 | 500 |

## Caracteres soportados

Todos los caracteres UTF-8 en modos MFSK/OFDM.

En modo FSK, solo ASCII imprimibles (95 caracteres):
```
 !"#$%&'()*+,-./0123456789:;<=>?@
ABCDEFGHIJKLMNOPQRSTUVWXYZ[\]^_`
abcdefghijklmnopqrstuvwxyz{|}~
```

## Limitaciones

- **Distancia**: < 1 metro para transmision por aire
- **Ruido**: Ambientes ruidosos reducen precision
- **Eco**: Evitar espacios con mucha reverberacion

## Troubleshooting

### "No se pudo decodificar el mensaje"

1. Verifica que uses el mismo modo para encode/decode
2. Sube el volumen del audio
3. Prueba decodificar desde archivo en lugar de microfono

### Errores de sounddevice

```bash
# macOS - permisos de microfono
# Preferencias del Sistema > Seguridad > Privacidad > Microfono

# Linux
sudo apt install libportaudio2
```

### Texto con caracteres incorrectos

- Usa modo MFSK o OFDM (tienen correccion de errores)
- Reduce ruido ambiental
- Acerca el parlante al microfono
