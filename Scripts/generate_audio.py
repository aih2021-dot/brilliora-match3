from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
AUDIO_DIR = ROOT / "Assets" / "audio"
SAMPLE_RATE = 44_100


def envelope(progress: float, attack: float = 0.04, release: float = 0.18) -> float:
    if progress < attack:
        return progress / max(attack, 1e-5)
    if progress > 1 - release:
        return max(0.0, (1 - progress) / max(release, 1e-5))
    return 1.0


def sine(freq: float, t: float) -> float:
    return math.sin(2 * math.pi * freq * t)


def triangle(freq: float, t: float) -> float:
    phase = (t * freq) % 1.0
    return 4 * abs(phase - 0.5) - 1


def noise(rng: random.Random) -> float:
    return rng.uniform(-1.0, 1.0)


def note(freq: float, duration: float, volume: float = 0.4, wave_type: str = "sine") -> list[float]:
    total = int(SAMPLE_RATE * duration)
    values: list[float] = []
    for index in range(total):
        t = index / SAMPLE_RATE
        progress = index / max(1, total - 1)
        osc = sine(freq, t) if wave_type == "sine" else triangle(freq, t)
        values.append(osc * volume * envelope(progress))
    return values


def mix(tracks: list[list[float]]) -> list[float]:
    length = max(len(track) for track in tracks)
    values = [0.0] * length
    for track in tracks:
        for index, sample in enumerate(track):
            values[index] += sample
    return [max(-1.0, min(1.0, sample)) for sample in values]


def concatenate(parts: list[list[float]]) -> list[float]:
    values: list[float] = []
    for part in parts:
        values.extend(part)
    return values


def add_reverb(samples: list[float], decay: float = 0.35, delay: float = 0.09) -> list[float]:
    result = samples[:]
    delay_samples = int(SAMPLE_RATE * delay)
    for index in range(delay_samples, len(samples)):
        result[index] += result[index - delay_samples] * decay
    return [max(-1.0, min(1.0, value)) for value in result]


def write_wav(path: Path, samples: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(2)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for sample in samples:
            value = int(max(-1.0, min(1.0, sample)) * 32767)
            frames.extend(struct.pack("<hh", value, value))
        handle.writeframes(bytes(frames))


def build_button() -> list[float]:
    return add_reverb(mix([note(880, 0.09, 0.18), note(1320, 0.05, 0.11)]), decay=0.18, delay=0.05)


def build_swap() -> list[float]:
    first = note(560, 0.09, 0.2, wave_type="triangle")
    second = note(720, 0.12, 0.16)
    padding = [0.0] * int(SAMPLE_RATE * 0.04)
    return add_reverb(concatenate([first, padding, second]), decay=0.22, delay=0.06)


def build_match() -> list[float]:
    return add_reverb(mix([note(660, 0.22, 0.22), note(990, 0.22, 0.15), note(1320, 0.18, 0.12)]), decay=0.28, delay=0.07)


def build_explode() -> list[float]:
    rng = random.Random(7)
    total = int(SAMPLE_RATE * 0.32)
    values: list[float] = []
    for index in range(total):
        t = index / SAMPLE_RATE
        progress = index / max(1, total - 1)
        low = sine(110 - progress * 50, t) * 0.22
        hiss = noise(rng) * 0.14 * envelope(progress, attack=0.01, release=0.35)
        values.append((low + hiss) * envelope(progress, attack=0.02, release=0.42))
    return add_reverb(values, decay=0.24, delay=0.08)


def build_combo() -> list[float]:
    parts = [
        note(660, 0.12, 0.18),
        note(880, 0.12, 0.18),
        note(1108, 0.14, 0.18),
    ]
    return add_reverb(concatenate(parts), decay=0.3, delay=0.06)


def build_win() -> list[float]:
    parts = [
        mix([note(523.25, 0.2, 0.18), note(783.99, 0.2, 0.1)]),
        mix([note(659.25, 0.2, 0.18), note(987.77, 0.2, 0.1)]),
        mix([note(783.99, 0.22, 0.2), note(1174.66, 0.22, 0.12)]),
    ]
    return add_reverb(concatenate(parts), decay=0.32, delay=0.08)


def build_lose() -> list[float]:
    parts = [
        note(392, 0.18, 0.15),
        note(349, 0.18, 0.14),
        note(294, 0.26, 0.13),
    ]
    return add_reverb(concatenate(parts), decay=0.22, delay=0.07)


def build_music_loop() -> list[float]:
    sequence = [
        (220.0, 0.8),
        (261.63, 0.8),
        (329.63, 0.8),
        (293.66, 0.8),
    ]
    values: list[float] = []
    for freq, duration in sequence * 2:
        pad = mix([note(freq, duration, 0.08), note(freq * 1.5, duration, 0.04)])
        bell = note(freq * 2, duration * 0.4, 0.05)
        segment = mix([pad, bell + [0.0] * max(0, len(pad) - len(bell))])
        values.extend(segment)
    return add_reverb(values, decay=0.25, delay=0.11)


def main() -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    sounds = {
        "button.wav": build_button(),
        "swap.wav": build_swap(),
        "match.wav": build_match(),
        "explode.wav": build_explode(),
        "combo.wav": build_combo(),
        "win.wav": build_win(),
        "lose.wav": build_lose(),
        "music_loop.wav": build_music_loop(),
    }
    for name, samples in sounds.items():
        write_wav(AUDIO_DIR / name, samples)


if __name__ == "__main__":
    main()
