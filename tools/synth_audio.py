#!/usr/bin/env python3
"""Render Few Turns' wooden percussion, ceramic tones, and chapter music."""

import argparse
from pathlib import Path
import struct
import wave

import numpy as np


RATE = 32000
AUDIO = Path(__file__).resolve().parents[1] / "assets" / "audio"

# Each edition has its own meter, roots, and short phrase. Offbeats and varied
# note velocities make the loops sound played, while all events wrap cleanly.
SCORES = {
    "menu": (78, 3, (48, 53, 50, 55), (0, 7, 9, 4, 2, 7)),
    "ch1": (88, 3, (50, 55, 47, 57), (0, 4, 7, 2, 9, 4)),
    "ch2": (90, 4, (55, 52, 48, 50), (7, 4, 0, 2, 9, 7)),
    "ch3": (74, 4, (53, 50, 46, 48), (0, 2, 7, 12, 9, 4)),
    "ch4": (82, 3, (45, 48, 50, 43), (0, 3, 7, 10, 7, 3)),
    "ch5": (98, 3, (49, 54, 47, 56), (12, 7, 9, 4, 7, 2)),
    "ch6": (73, 4, (47, 43, 50, 45), (0, 7, 10, 14, 12, 7)),
    "ch7": (84, 4, (43, 46, 48, 41), (0, 3, 7, 5, 10, 3)),
    "ch8": (94, 4, (48, 55, 46, 53), (0, 2, 4, 7, 9, 12)),
    "ch9": (72, 3, (45, 53, 48, 43), (7, 3, 0, 10, 5, 7)),
}

# File names match the IDs the game uses for sound cue playback.
CUES = {
    "pop": ([(0.0, 72, 0.20, 0.75)], "ceramic", 0.53),
    "bounce": ([(0.0, 43, 0.16, 0.8)], "wood", 0.44),
    "bounce_glass": ([(0.0, 78, 0.20, 0.7), (0.015, 89, 0.08, 0.22)], "ceramic", 0.48),
    "glass_break": ([(0.0, 73, 0.22, 0.55), (0.021, 82, 0.12, 0.50), (0.048, 92, 0.12, 0.3)], "ceramic", 0.41),
    "bumper": ([(0.0, 50, 0.13, 0.7), (0.04, 55, 0.13, 0.27)], "wood", 0.43),
    "portal": ([(0.0, 60, 0.29, 0.6), (0.055, 67, 0.32, 0.38), (0.095, 74, 0.30, 0.26)], "ceramic", 0.44),
    "absorb": ([(0.0, 62, 0.11, 0.45), (0.055, 48, 0.34, 0.70)], "wood", 0.48),
    "split": ([(0.0, 64, 0.23, 0.55), (0.041, 76, 0.28, 0.46)], "ceramic", 0.48),
    "shield": ([(0.0, 55, 0.14, 0.6), (0.018, 67, 0.12, 0.35)], "wood", 0.43),
    "launch": ([(0.0, 52, 0.13, 0.48), (0.028, 64, 0.2, 0.46)], "wood", 0.49),
    "fizzle": ([(0.0, 64, 0.17, 0.5), (0.06, 55, 0.24, 0.56)], "wood", 0.36),
    "win": ([(0.0, 60, 0.58, 0.63), (0.09, 64, 0.52, 0.52), (0.18, 67, 0.49, 0.43), (0.29, 74, 0.65, 0.34)], "ceramic", 0.55),
    "star": ([(0.0, 84, 0.37, 0.6)], "ceramic", 0.48),
    "fail": ([(0.0, 57, 0.27, 0.56), (0.105, 53, 0.40, 0.64)], "wood", 0.37),
    "aim_tick": ([(0.0, 61, 0.09, 0.55)], "wood", 0.14),
    "ui_tap": ([(0.0, 56, 0.10, 0.62)], "wood", 0.28),
    "ui_back": ([(0.0, 46, 0.11, 0.55)], "wood", 0.27),
    "ui_toggle": ([(0.0, 57, 0.09, 0.5), (0.035, 64, 0.12, 0.34)], "wood", 0.29),
    "unlock": ([(0.0, 60, 0.32, 0.55), (0.10, 67, 0.37, 0.47), (0.21, 76, 0.48, 0.37)], "ceramic", 0.44),
    "hint": ([(0.0, 67, 0.28, 0.62), (0.12, 72, 0.35, 0.51)], "ceramic", 0.40),
    "undo": ([(0.0, 64, 0.16, 0.45), (0.04, 57, 0.18, 0.42)], "wood", 0.33),
}


def note(midi, duration, material):
    t = np.arange(round(duration * RATE)) / RATE
    frequency = 440 * 2 ** ((midi - 69) / 12)
    partials = ((1, 0.78, 0.34), (2.01, 0.22, 0.14), (4.13, 0.09, 0.09))
    if material == "wood":
        partials = ((1, 0.70, 0.27), (2.74, 0.28, 0.09), (5.08, 0.11, 0.045))
    y = sum(gain * np.sin(2 * np.pi * frequency * ratio * t) * np.exp(-t / (duration * decay))
            for ratio, gain, decay in partials)
    return y * np.minimum(t / 0.007, 1) * np.minimum((duration - t) / 0.035, 1)


def add_note(mix, when, midi, duration, gain, material):
    at = round(when * RATE) % len(mix)
    voice = note(midi, duration, material) * gain
    split = min(len(voice), len(mix) - at)
    mix[at:at + split] += voice[:split]
    if split < len(voice):
        mix[:len(voice) - split] += voice[split:]


def music(score, seed):
    bpm, meter, roots, motif = score
    beat = 60 / bpm
    bars = 16
    mix = np.zeros(round(bars * meter * beat * RATE))
    rng = np.random.default_rng(seed)
    for bar in range(bars):
        root = roots[bar // 2 % len(roots)]
        when = bar * meter * beat
        add_note(mix, when, root, beat * 1.65, 0.24, "wood")
        add_note(mix, when + (meter - 1) * beat, root + 7, beat * 1.35, 0.12, "wood")
        for step in range(meter):
            if (bar + step * 2) % 7 == 5:
                continue
            offset = (step + (0.45 if (step + bar) % 3 == 1 else 0.0)) * beat
            pitch = root + 12 + motif[(bar * 2 + step) % len(motif)]
            gain = rng.uniform(0.11, 0.22)
            add_note(mix, when + offset + rng.uniform(0.003, 0.027), pitch, beat * 1.4, gain, "ceramic")
        if bar % 4 in (1, 3):
            add_note(mix, when + beat * 0.80, root + 19, beat * 0.65, 0.075, "wood")
    return (mix + np.roll(mix, round(RATE * 0.084)) * 0.13
            + np.roll(mix, round(RATE * 0.161)) * 0.09)


def write_pcm(path, mix, peak, loop):
    samples = np.rint(32767 * peak * mix / np.max(np.abs(mix))).astype("<i2")
    data = samples.tobytes()
    fmt = struct.pack("<4sIHHIIHH", b"fmt ", 16, 1, 1, RATE, RATE * 2, 2, 16)
    chunks = fmt + struct.pack("<4sI", b"data", len(data)) + data
    if loop:
        marker = struct.pack("<9I", 0, 0, round(1e9 / RATE), 60, 0, 0, 0, 1, 0)
        marker += struct.pack("<6I", 0, 0, 0, len(samples) - 1, 0, 0)
        chunks += struct.pack("<4sI", b"smpl", len(marker)) + marker
    path.write_bytes(struct.pack("<4sI4s", b"RIFF", 4 + len(chunks), b"WAVE") + chunks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", help="only process these WAV file stems")
    parser.add_argument("--check", action="store_true", help="verify existing WAV files")
    args = parser.parse_args()
    for index, (name, score) in enumerate(SCORES.items()):
        if args.only and name not in args.only:
            continue
        path = AUDIO / "music" / f"{name}.wav"
        if not args.check:
            write_pcm(path, music(score, 5507 + index), 0.44, loop=True)
        check(path)
    for name, (notes, material, peak) in CUES.items():
        if args.only and name not in args.only:
            continue
        path = AUDIO / "sfx" / f"{name}.wav"
        if not args.check:
            mix = np.zeros(round((max(when + duration for when, _, duration, _ in notes) + 0.03) * RATE))
            for when, pitch, duration, gain in notes:
                add_note(mix, when, pitch, duration, gain, material)
            write_pcm(path, mix, peak, loop=False)
        check(path)


def check(path):
    with wave.open(str(path), "rb") as audio:
        assert audio.getparams()[:3] == (1, 2, RATE), path
        frames = audio.getnframes()
        assert frames > 0, path
        print(f"{path.name:18} {frames / RATE:6.2f}s")


if __name__ == "__main__":
    main()
