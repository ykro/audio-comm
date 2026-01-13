# Audio-Comm

Comunicacion de texto a traves de senales de audio usando diferentes modos de modulacion.

## Modos disponibles

| Modo | Velocidad | Descripcion | Robustez |
|------|-----------|-------------|----------|
| **FSK** | ~10 chars/s | 1 frecuencia por caracter | Media |
| **MFSK** | ~11 chars/s | 4 frecuencias simultaneas | Alta |
| **OFDM** | ~7 chars/s | 4 canales FSK paralelos | Alta |
| **OFDM8** | ~10 chars/s | 8 canales FSK paralelos | Media |

Los modos MFSK, OFDM y OFDM8 incluyen:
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

## Uso basico

### Codificar texto a audio

```bash
# Modo FSK (default, compatible con version anterior)
uv run python encode.py "tu mensaje"

# Modo MFSK (4 frecuencias simultaneas, con correccion)
uv run python encode.py "tu mensaje" --mode mfsk

# Modo OFDM (4 canales paralelos, muy robusto)
uv run python encode.py "tu mensaje" --mode ofdm

# Modo OFDM8 (8 canales paralelos, mas rapido)
uv run python encode.py "tu mensaje" --mode ofdm8

# Especificar archivo de salida
uv run python encode.py "mensaje" --mode ofdm -o salida.wav
```

### Decodificar audio

```bash
# Desde archivo (recomendado para MFSK/OFDM/OFDM8)
uv run python decode.py --mode ofdm --file audio.wav

# Tiempo real desde microfono (solo FSK)
uv run python decode.py

# Grabar N segundos y decodificar
uv run python decode.py --mode ofdm --record 5
```

## Transmision por aire

Para comunicacion por aire (speaker -> microfono), usa la opcion `--air`:

### Codificar para transmision por aire

```bash
# Aumenta el volumen y aplica limitador suave
uv run python encode.py "mensaje" --mode ofdm --air
```

### Decodificar con preprocesamiento

```bash
# Aplica AGC y filtro pasa-banda
uv run python decode.py --mode ofdm --file grabacion.wav --air

# Grabar y decodificar con preprocesamiento
uv run python decode.py --mode ofdm --record 5 --air
```

El modo `--air` muestra metricas de calidad de senal:

```
        Calidad de Senal
┏━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━┓
┃ Metrica          ┃ Valor     ┃
┡━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━┩
│ Calidad          │ excelente │
│ SNR              │ 34.9 dB   │
│ Nivel RMS        │ 0.3395    │
│ Modo recomendado │ ofdm8     │
└──────────────────┴───────────┘
```

## Chat bidireccional

Interfaz interactiva para comunicacion por audio en tiempo real.

### Modo interactivo

```bash
# Iniciar chat con OFDM (default)
uv run python chat.py

# Con modo OFDM8 (mas rapido)
uv run python chat.py --mode ofdm8

# Con preprocesamiento para aire
uv run python chat.py --mode ofdm --air
```

Comandos disponibles:
- `/listen` o `/l` - Escuchar mensaje entrante
- `/quit` o `/q` - Salir
- `/clear` o `/c` - Limpiar mensajes
- `(texto)` - Transmitir mensaje

### Modo solo escucha

```bash
# Escucha continua (util para receptor dedicado)
uv run python chat.py --listen

# Con duracion de escucha personalizada
uv run python chat.py --listen --duration 5
```

## Ejemplo de comunicacion

### Terminal 1 (Receptor):
```bash
uv run python chat.py --mode ofdm --air --listen
```

### Terminal 2 (Transmisor):
```bash
uv run python encode.py "Hola desde terminal 2!" --mode ofdm --air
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
- Canales: 500, 1000, 1500, 2000 Hz base

### Modo OFDM8
- 8 canales FSK paralelos
- Cada canal usa 4 frecuencias (2 bits)
- 2 bytes por simbolo (80ms)
- **Sincronizacion**: Tono de 1000 Hz por 150ms
- **Correccion**: Cada byte se repite 2 veces
- Canales distribuidos de 350-3390 Hz

### Modulo de transmision por aire (`modes/air.py`)
- **AGC**: Control automatico de ganancia
- **Filtro pasa-banda**: Elimina ruido fuera de banda
- **Medicion de SNR**: Calcula relacion senal-ruido
- **Deteccion de calidad**: Recomienda modo segun condiciones

### Modulo de sincronizacion (`modes/sync.py`)
- Generacion de tono de sincronizacion
- Deteccion de inicio de mensaje
- Umbral adaptativo de energia
- Funciones de repeticion/votacion para correccion de errores

## Especificaciones

| Parametro | FSK | MFSK | OFDM | OFDM8 |
|-----------|-----|------|------|-------|
| Sample rate | 44100 Hz | 44100 Hz | 44100 Hz | 44100 Hz |
| Bits por muestra | 16-bit | 16-bit | 16-bit | 16-bit |
| Duracion simbolo | 100 ms | 50 ms | 60 ms | 80 ms |
| Bytes por simbolo | ~1 | 2 | 1 | 2 |
| Repeticiones | 1 | 3 | 2 | 2 |
| Sync tone | No | Si | Si | Si |
| Max caracteres | 100 | 500 | 500 | 500 |

## Caracteres soportados

Todos los caracteres UTF-8 en modos MFSK/OFDM/OFDM8.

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
4. Usa la opcion `--air` para transmision por aire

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
- Usa la opcion `--air` para mejor decodificacion

## Estructura del proyecto

```
audio-comm/
├── modes/
│   ├── __init__.py      # Registro de modos
│   ├── fsk.py           # Modo FSK basico
│   ├── mfsk.py          # Modo Multi-FSK
│   ├── ofdm.py          # Modo OFDM 4 canales
│   ├── ofdm8.py         # Modo OFDM 8 canales
│   ├── sync.py          # Utilidades de sincronizacion
│   └── air.py           # Optimizaciones para aire
├── encode.py            # Codifica texto a audio
├── decode.py            # Decodifica audio a texto
├── chat.py              # Chat bidireccional
├── pyproject.toml       # Dependencias
└── README.md            # Documentacion
```
