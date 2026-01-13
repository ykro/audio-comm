#!/usr/bin/env python3
"""Chat bidireccional por audio OFDM."""

import argparse
import threading
import queue
import time
import numpy as np
import sounddevice as sd
from scipy.io import wavfile
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.live import Live
from rich.layout import Layout
from rich.text import Text
from prompt_toolkit import prompt
from prompt_toolkit.history import InMemoryHistory

from modes import get_mode, MODES
from modes.air import preprocess_for_air, detect_signal_quality

console = Console()
SAMPLE_RATE = 44100


class AudioChat:
    """Chat bidireccional half-duplex usando OFDM."""

    def __init__(self, mode_name: str = "ofdm", use_air: bool = False):
        self.mode = get_mode(mode_name)
        self.use_air = use_air
        self.is_receiving = False
        self.is_transmitting = False
        self.messages = []  # [(direction, text, timestamp)]
        self.rx_queue = queue.Queue()
        self.running = True
        self.listen_duration = 3.0  # segundos por escucha
        self.history = InMemoryHistory()

    def transmit(self, text: str):
        """Transmite un mensaje por audio."""
        if not text.strip():
            return

        self.is_transmitting = True
        self.messages.append(("tx", text, time.strftime("%H:%M:%S")))

        try:
            # Codificar
            audio = self.mode.encode(text)

            # Reproducir
            sd.play(audio, SAMPLE_RATE)
            sd.wait()

        except Exception as e:
            console.print(f"[red]Error transmitiendo: {e}[/red]")
        finally:
            self.is_transmitting = False

    def receive_once(self) -> str:
        """Graba audio y decodifica un mensaje."""
        self.is_receiving = True

        try:
            # Grabar
            audio = sd.rec(int(SAMPLE_RATE * self.listen_duration),
                          samplerate=SAMPLE_RATE, channels=1, dtype=np.float64)
            sd.wait()
            audio = audio.flatten()

            # Preprocesar si es necesario
            if self.use_air:
                audio = preprocess_for_air(audio)

            # Decodificar
            if hasattr(self.mode, 'decode_full'):
                text = self.mode.decode_full(audio)
            else:
                text = ""

            if text:
                self.messages.append(("rx", text, time.strftime("%H:%M:%S")))
                return text

        except Exception as e:
            console.print(f"[red]Error recibiendo: {e}[/red]")
        finally:
            self.is_receiving = False

        return ""

    def get_status(self) -> str:
        """Retorna el estado actual."""
        if self.is_transmitting:
            return "[yellow]TX[/yellow] Transmitiendo..."
        elif self.is_receiving:
            return "[cyan]RX[/cyan] Escuchando..."
        else:
            return "[green]LISTO[/green]"

    def render_messages(self, max_lines: int = 10) -> Panel:
        """Renderiza los ultimos mensajes."""
        if not self.messages:
            return Panel("[dim]No hay mensajes[/dim]", title="Mensajes")

        lines = []
        for direction, text, timestamp in self.messages[-max_lines:]:
            if direction == "tx":
                lines.append(f"[cyan]{timestamp}[/cyan] [yellow]>>>[/yellow] {text}")
            else:
                lines.append(f"[cyan]{timestamp}[/cyan] [green]<<<[/green] {text}")

        return Panel("\n".join(lines), title="Mensajes")


def interactive_mode(chat: AudioChat):
    """Modo interactivo de chat."""
    console.print(Panel(
        f"[cyan]Chat OFDM[/cyan]\n"
        f"Modo: {chat.mode.name}\n"
        f"Air: {'Si' if chat.use_air else 'No'}\n\n"
        "[dim]Comandos:[/dim]\n"
        "  [green]/listen[/green] o [green]/l[/green] - Escuchar mensaje\n"
        "  [green]/quit[/green] o [green]/q[/green] - Salir\n"
        "  [green]/clear[/green] o [green]/c[/green] - Limpiar mensajes\n"
        "  [dim](texto)[/dim] - Transmitir mensaje",
        title="Audio-Comm Chat"
    ))

    while chat.running:
        try:
            # Mostrar mensajes actuales
            if chat.messages:
                console.print(chat.render_messages())

            # Prompt
            status = chat.get_status()
            user_input = prompt(f"[{status}] > ", history=chat.history).strip()

            if not user_input:
                continue

            # Comandos
            if user_input.lower() in ["/quit", "/q"]:
                chat.running = False
                console.print("[yellow]Saliendo...[/yellow]")
                break

            elif user_input.lower() in ["/listen", "/l"]:
                console.print("[cyan]Escuchando...[/cyan]")
                text = chat.receive_once()
                if text:
                    console.print(f"[green]Recibido:[/green] {text}")
                else:
                    console.print("[dim]No se detecto mensaje[/dim]")

            elif user_input.lower() in ["/clear", "/c"]:
                chat.messages.clear()
                console.clear()
                console.print("[dim]Mensajes limpiados[/dim]")

            else:
                # Transmitir mensaje
                console.print(f"[yellow]Transmitiendo:[/yellow] {user_input}")
                chat.transmit(user_input)
                console.print("[green]Enviado[/green]")

        except KeyboardInterrupt:
            chat.running = False
            console.print("\n[yellow]Saliendo...[/yellow]")
            break
        except EOFError:
            chat.running = False
            break


def auto_listen_mode(chat: AudioChat):
    """Modo de escucha automatica continua."""
    console.print(Panel(
        f"[cyan]Modo Escucha Automatica[/cyan]\n"
        f"Modo: {chat.mode.name}\n"
        f"Air: {'Si' if chat.use_air else 'No'}\n\n"
        "[dim]Presiona Ctrl+C para salir[/dim]",
        title="Audio-Comm Listener"
    ))

    try:
        while chat.running:
            console.print("[cyan]Escuchando...[/cyan]", end=" ")
            text = chat.receive_once()
            if text:
                console.print(f"\n[green]>>> {text}[/green]")
            else:
                console.print("[dim]...[/dim]")
            time.sleep(0.5)

    except KeyboardInterrupt:
        console.print("\n[yellow]Detenido[/yellow]")


def main():
    parser = argparse.ArgumentParser(description="Chat bidireccional por audio OFDM")
    parser.add_argument(
        "--mode", "-m",
        choices=list(MODES.keys()),
        default="ofdm",
        help="Modo de modulacion (default: ofdm)"
    )
    parser.add_argument(
        "--air", "-a",
        action="store_true",
        help="Usar preprocesamiento para transmision por aire"
    )
    parser.add_argument(
        "--listen", "-l",
        action="store_true",
        help="Modo solo escucha (escucha continua)"
    )
    parser.add_argument(
        "--duration", "-d",
        type=float,
        default=3.0,
        help="Duracion de escucha en segundos (default: 3)"
    )
    args = parser.parse_args()

    chat = AudioChat(mode_name=args.mode, use_air=args.air)
    chat.listen_duration = args.duration

    if args.listen:
        auto_listen_mode(chat)
    else:
        interactive_mode(chat)


if __name__ == "__main__":
    main()
