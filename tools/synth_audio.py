#!/usr/bin/env python3
"""Render Few Turns' plucked melodies, soft drums, and responsive game cues."""

import argparse
from pathlib import Path
import struct
import wave

import numpy as np


RATE = 32000
AUDIO = Path(__file__).resolve().parents[1] / "assets" / "audio"

# A four-chord loop and a short motif for each chapter. Both change with the
# chapter so the music has its own pace and character without burying the board.
SCORES = {
    "menu": (96, (48, 52, 45, 53), (0, 4, 7, 11, 9, 7, 4, 2)),
    "ch1": (104, (50, 54, 47, 55), (7, 9, 4, 2, 0, 4, 11, 9)),
    "ch2": (112, (53, 57, 50, 58), (12, 9, 5, 7, 4, 0, 2, 4)),
    "ch3": (87, (48, 51, 56, 53), (0, 7, 10, 5, 3, 0, 12, 10)),
    "ch4": (100, (45, 50, 53, 48), (7, 0, 3, 7, 12, 10, 7, 5)),
    "ch5": (116, (55, 59, 52, 60), (2, 7, 4, 11, 9, 12, 7, 4)),
    "ch6": (84, (47, 50, 54, 52), (12, 15, 7, 3, 10, 5, 3, 0)),
    "ch7": (92, (43, 48, 51, 46), (3, 0, 7, 5, 10, 7, 3, 2)),
    "ch8": (108, (52, 55, 48, 50), (0, 2, 7, 9, 14, 11, 7, 4)),
    "ch9": (90, (45, 53, 48, 55), (7, 5, 0, 3, 10, 7, 12, 5)),
}

# Each cue has its own register and rhythm so placement, collisions, and a
# clear remain recognisable even when the player turns the music up.
CUES = {
    "aim_tick": ([(0.0, 69, .095, .8), (.018, 81, .060, .19)], "mallet", .72),
    "ui_tap": ([(0.0, 64, .09, .7)], "pluck", .43),
    "ui_back": ([(0.0, 57, .105, .7)], "pluck", .48),
    "ui_toggle": ([(0.0, 62, .10, .60), (.045, 69, .13, .52)], "pluck", .53),
    "pop": ([(0.0, 76, .20, .8), (.022, 88, .13, .25)], "mallet", .68),
    "bounce": ([(0.0, 51, .15, .75)], "drum", .62),
    "bounce_glass": ([(0.0, 83, .17, .55), (.035, 76, .12, .35)], "mallet", .62),
    "glass_break": ([(0.0, 86, .12, .63), (.037, 80, .11, .50), (.068, 72, .16, .3)], "mallet", .65),
    "bumper": ([(0.0, 53, .14, .7), (.06, 65, .09, .36)], "drum", .62),
    "portal": ([(0.0, 69, .27, .68), (.077, 76, .31, .56), (.154, 83, .28, .37)], "pluck", .66),
    "absorb": ([(0.0, 60, .19, .5), (.075, 43, .31, .73)], "drum", .64),
    "split": ([(0.0, 67, .15, .62), (.055, 74, .19, .55), (.115, 81, .20, .30)], "mallet", .63),
    "shield": ([(0.0, 63, .13, .70), (.03, 56, .135, .38)], "drum", .63),
    "launch": ([(0.0, 52, .17, .68), (.038, 64, .19, .57), (.075, 71, .15, .29)], "pluck", .70),
    "fizzle": ([(0.0, 62, .115, .63), (.065, 55, .21, .56)], "drum", .53),
    "win": ([(0.0, 67, .48, .70), (.105, 71, .42, .58), (.21, 74, .42, .55),
             (.32, 79, .51, .50), (.32, 67, .57, .30)], "pluck", .71),
    "star": ([(0.0, 86, .30, .6), (.035, 93, .20, .25)], "mallet", .55),
    "fail": ([(0.0, 60, .20, .63), (.143, 55, .29, .69)], "pluck", .62),
    "unlock": ([(0.0, 67, .21, .55), (.088, 74, .28, .56), (.176, 83, .39, .48)], "pluck", .65),
    "hint": ([(0.0, 69, .19, .58), (.088, 76, .27, .59)], "mallet", .63),
    "undo": ([(0.0, 69, .11, .55), (.046, 62, .19, .51)], "pluck", .52),
}


def note(midi, duration, material):
    t = np.arange(round(duration * RATE)) / RATE
    frequency = 440 * 2 ** ((midi - 69) / 12)
    if material == "drum":
        phase = 2 * np.pi * frequency * (t + .027 * (1 - np.exp(-t / .020)))
        tone = np.sin(phase) * np.exp(-t / (duration * .22))
        transient = np.sin(2 * np.pi * 1820 * t) * np.exp(-t / .010)
        sound = .88 * tone + .12 * transient
    else:
        partials = ((1, .78, .51), (2.0, .30, .22), (3.0, .13, .14), (4.98, .07, .075))
        if material == "mallet":
            partials = ((1, .82, .35), (2.97, .20, .14), (5.44, .12, .06))
        sound = sum(gain * np.sin(2 * np.pi * frequency * ratio * t) * np.exp(-t / (duration * decay))
                    for ratio, gain, decay in partials)
    return sound * np.minimum(t / .003, 1) * np.minimum((duration - t) / .023, 1)


def add_note(mix, when, midi, duration, gain, material):
    at = round(when * RATE) % len(mix)
    voice = note(midi, duration, material) * gain
    split = min(len(voice), len(mix) - at)
    mix[at:at + split] += voice[:split]
    if split < len(voice):
        mix[:len(voice) - split] += voice[split:]


def music(score, seed):
    bpm, roots, motif = score
    beat = 60 / bpm
    bars = 16
    mix = np.zeros(round(bars * 4 * beat * RATE))
    rng = np.random.default_rng(seed)
    for bar in range(bars):
        root = roots[bar // 2 % len(roots)]
        when = bar * 4 * beat
        add_note(mix, when, root, beat * 1.8, .24, "pluck")
        add_note(mix, when + 2 * beat, root + (7 if bar % 2 else 12), beat, .14, "pluck")
        for i, step in enumerate((0, .75, 1.5, 2.5, 3.25)):
            if (bar + 3 * i) % 9 == 4:
                continue
            pitch = root + 12 + motif[(bar * 3 + i) % len(motif)]
            velocity = rng.uniform(.12, .23)
            add_note(mix, when + (step + rng.uniform(.0, .025)) * beat, pitch, beat * 1.4, velocity, "pluck")
        for step in (1.0, 3.0):
            add_note(mix, when + step * beat, 42 + (bar % 2), beat * .34, .09, "drum")
        if bar % 4 in (1, 3):
            add_note(mix, when + beat * 3.5, root + 24, beat * .63, .08, "mallet")
    return mix + np.roll(mix, round(RATE * .109)) * .14 + np.roll(mix, round(RATE * .218)) * .065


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
            write_pcm(path, music(score, 5507 + index), 0.67, loop=True)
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
        samples = np.frombuffer(audio.readframes(frames), dtype="<i2").astype(np.float64) / 32768
        assert .35 < np.max(np.abs(samples)) < .90, path
        assert np.sqrt(np.mean(np.square(samples))) > .035, path
        print(f"{path.name:18} {frames / RATE:6.2f}s")


if __name__ == "__main__":
    main()
