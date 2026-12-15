import math
import struct
import sys
import wave
from pathlib import Path

from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import QSoundEffect

from app.ui.assets import resource_path


def _write_wav(path: Path, samples: list[float], sample_rate: int = 44100) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = bytearray()
    for s in samples:
        clamped = max(-1.0, min(1.0, s))
        frames.extend(struct.pack("<h", int(clamped * 32767)))

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))


def _generate_default_click(path: Path) -> None:
    """Synthesizes a crisp, audible 95ms UI click (with tail padding for Windows audio)."""
    sr = 44100
    duration = 0.095
    total = int(sr * duration)
    samples: list[float] = []
    for i in range(total):
        t = i / sr
        if t < 0.045:
            env = math.exp(-t * 75.0)
            freq = 1600.0 - (900.0 * (t / 0.045))
            val = 0.85 * env * (
                0.7 * math.sin(2.0 * math.pi * freq * t)
                + 0.3 * math.sin(2.0 * math.pi * (freq * 1.5) * t)
            )
        else:
            val = 0.0
        samples.append(val)
    _write_wav(path, samples, sr)


def _generate_default_bubble(path: Path) -> None:
    """Synthesizes a soft 140ms glowing chime for incoming chat bubbles."""
    sr = 44100
    duration = 0.14
    total = int(sr * duration)
    samples: list[float] = []
    for i in range(total):
        t = i / sr
        attack = min(1.0, t / 0.008)
        decay = math.exp(-t * 24.0)
        env = attack * decay
        tone = (
            0.55 * math.sin(2.0 * math.pi * 660.0 * t)
            + 0.35 * math.sin(2.0 * math.pi * 990.0 * t)
        )
        samples.append(0.45 * env * tone)
    _write_wav(path, samples, sr)


class SoundManager(QObject):
    """Plays low-latency click and chat-bubble sound effects."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)

        self._click_path = resource_path("assets/sounds/click.wav")
        self._bubble_path = resource_path("assets/sounds/bubble.wav")

        # Auto-generate (and upgrade the previous 2866-byte 32ms click if present)
        if not self._click_path.exists() or self._click_path.stat().st_size == 2866:
            _generate_default_click(self._click_path)
        if not self._bubble_path.exists():
            _generate_default_bubble(self._bubble_path)

        self._click_fx = QSoundEffect(self)
        self._click_fx.setSource(QUrl.fromLocalFile(str(self._click_path)))
        self._click_fx.setVolume(0.85)

        self._bubble_fx = QSoundEffect(self)
        self._bubble_fx.setSource(QUrl.fromLocalFile(str(self._bubble_path)))
        self._bubble_fx.setVolume(0.55)

    def _play_effect(self, fx: QSoundEffect, wav_path: Path) -> None:
        if fx.status() == QSoundEffect.Status.Error:
            if sys.platform == "win32":
                import winsound

                winsound.PlaySound(
                    str(wav_path),
                    winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
                )
            return

        if fx.isPlaying():
            fx.stop()
        fx.play()

    def play_click(self) -> None:
        self._play_effect(self._click_fx, self._click_path)

    def play_bubble(self) -> None:
        self._play_effect(self._bubble_fx, self._bubble_path)