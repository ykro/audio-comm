# Audio-Comm

Comunicacion de texto a traves de senales de audio usando modulacion por desplazamiento de frecuencia (FSK).

## Como funciona

El sistema codifica texto en audio asignando una frecuencia unica a cada caracter:

- **Frecuencia base**: 400 Hz (espacio)
- **Incremento**: 25 Hz por caracter
- **Rango total**: 400 Hz - 2775 Hz (95 caracteres ASCII)
- **Duracion por caracter**: 100 ms

Ejemplo de mapeo:
```
' ' (espacio) = 400 Hz
'A' = 1025 Hz
'a' = 1675 Hz
'0' = 800 Hz
```

## Requisitos

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) (gestor de paquetes)
- Microfono (para decodificar)
- Parlantes o audifonos (para transmitir)

## Instalacion

```bash
cd audio-comm
uv sync
```

## Uso

### Codificar texto a audio

```bash
uv run python encode.py "tu mensaje aqui"
```

**Parametros:**
- Texto de hasta 100 caracteres
- Genera archivo `audio.wav` en el directorio actual

**Ejemplo:**
```bash
$ uv run python encode.py "Hola Guatemala!"

Codificando: Hola Guatemala!
Longitud: 15 caracteres
Archivo generado: audio.wav
Duracion: 1.50s
```

### Decodificar audio

```bash
uv run python decode.py
```

**Funcionamiento:**
1. Abre el microfono y espera senal
2. Detecta frecuencias usando FFT
3. Muestra texto decodificado en tiempo real
4. Presiona `Ctrl+C` para terminar

**Ejemplo:**
```bash
$ uv run python decode.py

Iniciando decodificador de audio...
Presiona Ctrl+C para detener

╭─────────── Decodificado ───────────╮
│ Hola Guatemala!                    │
╰────────────────────────────────────╯

^C
Texto final: Hola Guatemala!
```

## Prueba rapida

1. **Terminal 1** - Inicia el decodificador:
   ```bash
   uv run python decode.py
   ```

2. **Terminal 2** - Genera y reproduce el audio:
   ```bash
   uv run python encode.py "Mensaje secreto"

   # macOS
   afplay audio.wav

   # Linux
   aplay audio.wav

   # Windows
   start audio.wav
   ```

3. Asegurate que el audio se reproduzca cerca del microfono

## Caracteres soportados

Todos los caracteres ASCII imprimibles (95 caracteres):

```
 !"#$%&'()*+,-./0123456789:;<=>?@
ABCDEFGHIJKLMNOPQRSTUVWXYZ[\]^_`
abcdefghijklmnopqrstuvwxyz{|}~
```

**Nota:** Caracteres especiales como tildes (á, é, ñ) no estan soportados.

## Especificaciones tecnicas

| Parametro | Valor |
|-----------|-------|
| Sample rate | 44100 Hz |
| Bits por muestra | 16-bit PCM |
| Canales | Mono |
| Duracion por caracter | 100 ms |
| Frecuencia minima | 400 Hz |
| Frecuencia maxima | 2775 Hz |
| Envelope fade | 5 ms |

## Limitaciones

- **Distancia**: Funciona mejor a corta distancia (< 1 metro)
- **Ruido**: Ambientes ruidosos pueden causar errores
- **Velocidad**: 10 caracteres por segundo
- **Longitud**: Maximo 100 caracteres por mensaje

## Troubleshooting

### "No se detecto ninguna senal"

- Verifica que el microfono este activo
- Sube el volumen del audio
- Acerca el parlante al microfono
- Verifica permisos de microfono en el sistema

### Caracteres incorrectos

- Reduce el ruido ambiental
- Asegurate que no haya eco
- Prueba con audifonos reproduciendo directo al microfono

### Error de sounddevice

```bash
# macOS - permite acceso al microfono
# Ve a Preferencias del Sistema > Seguridad > Privacidad > Microfono

# Linux - instala dependencias de audio
sudo apt install libportaudio2
```
