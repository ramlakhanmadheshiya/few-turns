#!/usr/bin/env python3
"""Render every sound in Few Turns: ten music loops and the game's cues.

Everything is synthesised here, so there is nothing to license. The sound is a
small toy on a wooden table: a soft electric piano, a kalimba, a warm pad and a
quiet shaker for the music; wood, glass and little bells for the cues.

    .venv/bin/python -I tools/synth_audio.py              render everything
    .venv/bin/python -I tools/synth_audio.py --only pop   render some files
    .venv/bin/python -I tools/synth_audio.py --check      verify what's on disk
"""

import argparse
from pathlib import Path
import struct
import wave

import numpy as np
from scipy import signal


RATE = 44100
# Music is stored at 32 kHz: nothing in it lives above 16 kHz, and it keeps the
# ten loops small in the app.
MUSIC_RATE = 32000
AUDIO = Path(__file__).resolve().parents[1] / "assets" / "audio"


# --- Building blocks -----------------------------------------------------------

def axis(seconds):
    return np.arange(int(round(seconds * RATE))) / RATE


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def edges(sound, attack=0.004, release=0.03):
    """Fade the ends so nothing clicks."""
    n = len(sound)
    a = min(n, max(1, int(attack * RATE)))
    r = min(n, max(1, int(release * RATE)))
    out = sound.copy()
    out[:a] *= np.linspace(0, 1, a)
    out[-r:] *= np.linspace(1, 0, r)
    return out


def lowpass(sound, cutoff, order=2):
    return signal.sosfilt(signal.butter(order, cutoff, "low", fs=RATE, output="sos"), sound)


def highpass(sound, cutoff, order=2):
    return signal.sosfilt(signal.butter(order, cutoff, "high", fs=RATE, output="sos"), sound)


def bandpass(sound, low, high, order=2):
    return signal.sosfilt(signal.butter(order, (low, high), "band", fs=RATE, output="sos"), sound)


def modal(seconds, modes):
    """Struck wood or glass: a few sine modes, each ringing down at its own pace."""
    t = axis(seconds)
    return sum(gain * np.sin(2 * np.pi * f * t) * np.exp(-t / decay) for f, decay, gain in modes)


def click(rng, seconds=0.02, cutoff=5000.0, decay=0.002):
    """The contact itself: a tiny burst of filtered noise."""
    t = axis(seconds)
    return lowpass(rng.standard_normal(len(t)), cutoff) * np.exp(-t / decay)


def bell(midi, seconds, bright=1.0):
    """A small glockenspiel bar: pure, slightly inharmonic, quick to fade up top."""
    t = axis(seconds)
    f = hz(midi)
    parts = ((1.0, 1.0, 0.42), (2.0, 0.26, 0.24), (3.01, 0.16 * bright, 0.12),
             (5.42, 0.09 * bright, 0.06), (8.9, 0.035 * bright, 0.03))
    sound = sum(g * np.sin(2 * np.pi * f * r * t) * np.exp(-t / (seconds * d))
                for r, g, d in parts if f * r < 16000)
    return edges(sound, 0.002, 0.04)


def kalimba(midi, seconds, velocity=1.0):
    """A thumb piano tine: a round fundamental with a short metallic ping on top."""
    t = axis(seconds)
    f = hz(midi)
    sound = (np.sin(2 * np.pi * f * t) * np.exp(-t / (seconds * 0.34))
             + 0.20 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / (seconds * 0.16))
             + 0.22 * velocity * np.sin(2 * np.pi * 5.42 * f * t) * np.exp(-t / 0.045)
             + 0.07 * velocity * np.sin(2 * np.pi * 9.1 * f * t) * np.exp(-t / 0.02))
    return edges(sound, 0.003, 0.05)


def piano(midi, seconds, velocity=1.0):
    """A soft electric piano: FM with a bell-like tine that settles into a warm hum."""
    t = axis(seconds)
    f = hz(midi)
    index = (1.5 * velocity) * np.exp(-t / 0.30) + 0.22
    body = np.sin(2 * np.pi * f * t + index * np.sin(2 * np.pi * f * t))
    tine = np.sin(2 * np.pi * f * 7.0 * t) * np.exp(-t / 0.05) * 0.10 * velocity if f * 7 < 12000 else 0.0
    envelope = np.exp(-t / (seconds * 0.5))
    return edges((body + tine) * envelope, 0.006, 0.08)


def pad(midi, seconds):
    """A slow, breathing string pad, three voices a few cents apart."""
    t = axis(seconds)
    f = hz(midi)
    sound = np.zeros(len(t))
    for cents, phase in ((-7, 0.0), (0, 1.3), (8, 2.1)):
        fd = f * 2 ** (cents / 1200)
        sound += (np.sin(2 * np.pi * fd * t + phase) + 0.28 * np.sin(2 * np.pi * 2 * fd * t + phase)
                  + 0.10 * np.sin(2 * np.pi * 3 * fd * t))
    swell = np.minimum(t / (seconds * 0.35), 1.0) * np.minimum((seconds - t) / (seconds * 0.40), 1.0)
    return sound / 3.0 * swell


def bass(midi, seconds):
    t = axis(seconds)
    f = hz(midi)
    sound = np.sin(2 * np.pi * f * t) + 0.32 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.25)
    return edges(sound * np.exp(-t / (seconds * 0.7)), 0.012, 0.10)


def shaker(rng, seconds=0.07):
    t = axis(seconds)
    grain = bandpass(rng.standard_normal(len(t)), 5200, 11000)
    return grain * np.minimum(t / 0.008, 1.0) * np.exp(-t / 0.022)


def room(seconds, rng, tone=5200.0):
    """A small room's echo, left and right, to convolve with."""
    t = axis(seconds)
    out = []
    for _ in range(2):
        tail = rng.standard_normal(len(t)) * np.exp(-t / (seconds * 0.22))
        tail = highpass(lowpass(tail, tone), 220)
        tail[: int(0.012 * RATE)] *= 0.0
        out.append(tail / np.sqrt(np.sum(tail ** 2)))
    return out


def soft_clip(mix, drive=1.0):
    return np.tanh(mix * drive) / np.tanh(drive)


# --- Music ---------------------------------------------------------------------

MAJ7, MIN7, ADD9, SIX, SUS = (0, 4, 7, 11), (0, 3, 7, 10), (0, 4, 7, 14), (0, 4, 7, 9), (0, 5, 7, 10)
PENTATONIC = (0, 2, 4, 7, 9)

# Each track: tempo, key (MIDI note of the tonic), eight chords (two bars each) as
# (semitones above the tonic, chord shape), and how busy the tune is (0..1).
SCORES = {
    "menu": (78, 60, [(0, MAJ7), (9, MIN7), (5, MAJ7), (7, SIX), (0, MAJ7), (4, MIN7), (5, MAJ7), (7, SUS)], 0.50),
    "ch1": (84, 62, [(0, ADD9), (9, MIN7), (5, MAJ7), (7, SIX), (0, ADD9), (9, MIN7), (2, MIN7), (7, SUS)], 0.58),
    "ch2": (88, 65, [(5, MAJ7), (0, MAJ7), (2, MIN7), (7, SIX), (5, MAJ7), (4, MIN7), (2, MIN7), (7, SUS)], 0.62),
    "ch3": (76, 58, [(0, MAJ7), (4, MIN7), (5, MAJ7), (2, MIN7), (0, MAJ7), (9, MIN7), (5, MAJ7), (7, SUS)], 0.52),
    "ch4": (82, 57, [(9, MIN7), (5, MAJ7), (0, MAJ7), (7, SIX), (9, MIN7), (5, MAJ7), (2, MIN7), (7, SUS)], 0.56),
    "ch5": (92, 67, [(0, ADD9), (5, MAJ7), (9, MIN7), (7, SIX), (0, ADD9), (5, MAJ7), (2, MIN7), (7, SUS)], 0.68),
    "ch6": (72, 59, [(0, MAJ7), (5, MAJ7), (4, MIN7), (9, MIN7), (5, MAJ7), (0, MAJ7), (2, MIN7), (7, SUS)], 0.46),
    "ch7": (80, 55, [(9, MIN7), (4, MIN7), (5, MAJ7), (0, MAJ7), (9, MIN7), (5, MAJ7), (2, MIN7), (4, MIN7)], 0.54),
    "ch8": (86, 64, [(0, ADD9), (4, MIN7), (9, MIN7), (5, MAJ7), (0, ADD9), (2, MIN7), (5, MAJ7), (7, SIX)], 0.60),
    "ch9": (74, 61, [(5, MAJ7), (7, SIX), (9, MIN7), (0, MAJ7), (5, MAJ7), (7, SIX), (0, MAJ7), (0, ADD9)], 0.50),
}


class Mix:
    """A stereo loop. Notes that run past the end wrap round to the start."""

    def __init__(self, seconds):
        self.n = int(round(seconds * RATE))
        self.dry = np.zeros((2, self.n))
        self.wet = np.zeros((2, self.n))

    def add(self, when, voice, gain, pan=0.0, send=0.25):
        at = int(round(when * RATE)) % self.n
        left = gain * np.cos((pan + 1) * np.pi / 4)
        right = gain * np.sin((pan + 1) * np.pi / 4)
        index = (at + np.arange(len(voice))) % self.n
        for channel, level in ((0, left), (1, right)):
            np.add.at(self.dry[channel], index, voice * level)
            np.add.at(self.wet[channel], index, voice * level * send)

    def render(self, rng, tail=1.9, amount=1.0):
        out = self.dry.copy()
        for channel, impulse in enumerate(room(tail, rng)):
            echo = signal.fftconvolve(self.wet[channel], impulse)
            folded = echo[: self.n].copy()
            extra = echo[self.n:]
            folded[: len(extra)] += extra
            out[channel] += folded * amount * 2.2
        return out


def tune(rng, busy):
    """A two-bar phrase on the pentatonic scale: (eighth-note slot, scale step)."""
    notes = []
    step = rng.integers(2, 6)
    for slot in range(16):
        strong = slot % 4 == 0
        if rng.random() > (busy + (0.25 if strong else 0.0)):
            continue
        step = int(np.clip(step + rng.choice((-2, -1, -1, 0, 1, 1, 2)), 0, 9))
        notes.append((slot, step))
    return notes


def music(score, seed):
    bpm, key, chords, busy = score
    rng = np.random.default_rng(seed)
    beat = 60.0 / bpm
    bar = 4 * beat
    mix = Mix(16 * bar)
    # A, A again a little varied, B, then A to close: the loop feels like a song.
    phrase_a, phrase_b = tune(rng, busy), tune(rng, busy * 0.85)
    varied = [(slot, step + (1 if rng.random() < 0.25 else 0)) for slot, step in phrase_a if rng.random() > 0.12]
    phrases = [phrase_a, varied, phrase_a, phrase_b, phrase_b, varied, phrase_a, [n for n in varied if n[0] < 9]]
    for section, (root, shape) in enumerate(chords):
        start = section * 2 * bar
        tonic = key + root
        low = tonic - 12 if tonic - 12 >= 45 else tonic
        tones = [low + interval for interval in shape]
        # Pad: the whole chord, breathing over two bars.
        for i, note in enumerate(tones):
            mix.add(start, pad(note, 2 * bar + 0.6), 0.050, pan=(-0.6, 0.6, -0.25, 0.25)[i % 4], send=0.5)
        # Bass: the root on one, and a lift into the next bar.
        bass_note = low - 12 if low - 12 >= 36 else low
        for k in range(2):
            mix.add(start + k * bar, bass(bass_note, beat * 2.6), 0.20, send=0.05)
            mix.add(start + k * bar + 2.5 * beat, bass(bass_note + 7, beat * 1.1), 0.11, send=0.05)
        # Electric piano: a rolled chord, then a gentle answer.
        for k in range(2):
            at = start + k * bar
            for i, note in enumerate(tones):
                mix.add(at + i * 0.022 + rng.uniform(0, 0.006), piano(note, beat * 3.2, 0.7), 0.085, pan=-0.3 + 0.2 * i, send=0.35)
            for i, slot in enumerate((2.5, 3.5) if k == 0 else (1.5, 3.0)):
                note = tones[(section + i + k) % len(tones)] + 12
                mix.add(at + slot * beat + rng.uniform(0, 0.012), piano(note, beat * 1.6, 0.5), 0.060, pan=0.3, send=0.4)
        # Kalimba: the tune, an octave above the chords, nudged onto the chord
        # where it lands on the beat.
        scale = [key + 12 + octave * 12 + step for octave in range(2) for step in PENTATONIC]
        chord_classes = {(tonic + interval) % 12 for interval in shape}
        for slot, step in phrases[section]:
            note = scale[int(np.clip(step, 0, len(scale) - 1))]
            if slot % 4 == 0 and note % 12 not in chord_classes:
                note = min((n for n in scale if n % 12 in chord_classes), key=lambda n: abs(n - note), default=note)
            swing = 0.035 * beat if slot % 2 else 0.0
            when = start + slot * beat * 0.5 + swing + rng.uniform(0, 0.010)
            velocity = rng.uniform(0.70, 1.0) * (1.0 if slot % 4 == 0 else 0.82)
            mix.add(when, kalimba(note, beat * 2.4, velocity), 0.150 * velocity, pan=rng.uniform(-0.35, 0.35), send=0.45)
        # Shaker and a soft wooden tap: just enough pulse to keep it moving.
        for k in range(8):
            at = start + k * beat
            if section % 4 != 0 or k >= 4:
                mix.add(at + 0.5 * beat, shaker(rng), 0.020 + 0.008 * (k % 2), pan=0.45, send=0.2)
            if k % 4 == 2:
                tap = modal(0.12, ((620, 0.030, 1.0), (1480, 0.016, 0.4))) + 0.4 * click(rng, 0.12, 3000)
                mix.add(at, tap, 0.030, pan=-0.4, send=0.3)
    out = mix.render(rng)
    out = highpass(out, 38)
    return soft_clip(out / np.max(np.abs(out)) * 1.15, 1.2)


# --- Cues ----------------------------------------------------------------------

def place(parts, seconds):
    """Lay voices on a timeline: (when, sound, gain)."""
    mix = np.zeros(int(round(seconds * RATE)))
    for when, sound, gain in parts:
        at = int(round(when * RATE))
        end = min(len(mix), at + len(sound))
        mix[at:end] += sound[: end - at] * gain
    return mix


def echo(mix, rng, amount=0.18, tail=0.5):
    """A touch of room on a cue, so it sits with the music."""
    impulse = room(tail, rng, 6000.0)[0]
    return mix + signal.fftconvolve(mix, impulse)[: len(mix)] * amount * 2.0


def wood(scale=1.0, body=1.0):
    """A wooden tile set down on a board."""
    return modal(0.16, ((430 * scale, 0.050 * body, 1.0), (1120 * scale, 0.028 * body, 0.50),
                        (2380 * scale, 0.016, 0.26), (3900 * scale, 0.009, 0.10)))


def marble(scale=1.0):
    """A glass marble touching wood: a bright tick over a small knock."""
    return (0.55 * modal(0.14, ((1850 * scale, 0.020, 1.0), (3120 * scale, 0.013, 0.60),
                                (4700 * scale, 0.008, 0.34), (6400 * scale, 0.005, 0.18)))
            + 0.42 * modal(0.14, ((430 * scale, 0.034, 0.80), (910 * scale, 0.022, 0.45))))


def glide(start, end, seconds, vibrato=0.0):
    t = axis(seconds)
    f = start * (end / start) ** (t / seconds)
    if vibrato:
        f = f * (1 + 0.02 * np.sin(2 * np.pi * vibrato * t))
    return np.sin(2 * np.pi * np.cumsum(f) / RATE)


def cue_aim_tick(rng):
    return echo(place([(0, wood(), 1.0), (0, click(rng, 0.03, 4200), 0.55)], 0.24), rng, 0.10, 0.25)


def cue_ui_tap(rng):
    tick = modal(0.09, ((880, 0.026, 1.0), (2100, 0.014, 0.36), (3600, 0.008, 0.16)))
    return place([(0, tick, 1.0), (0, click(rng, 0.02, 5200), 0.28)], 0.12)


def cue_ui_back(rng):
    tock = modal(0.12, ((520, 0.036, 1.0), (1300, 0.018, 0.38), (2500, 0.010, 0.13)))
    return place([(0, tock, 1.0), (0, click(rng, 0.02, 3500), 0.25)], 0.15)


def cue_ui_toggle(rng):
    return place([(0, wood(1.5, 0.6), 0.8), (0.075, wood(2.0, 0.6), 1.0), (0.075, click(rng, 0.02), 0.3)], 0.26)


def cue_bounce(rng):
    return echo(place([(0, marble(), 1.0), (0, click(rng, 0.015, 7000, 0.0012), 0.35)], 0.22), rng, 0.12, 0.22)


def cue_launch(rng):
    t = axis(0.26)
    whoosh = bandpass(rng.standard_normal(len(t)), 500, 2600) * np.sin(np.pi * t / 0.26) ** 2
    thump = modal(0.26, ((150, 0.085, 1.0), (96, 0.110, 0.6)))
    return place([(0, thump, 0.9), (0.01, whoosh, 0.20), (0, marble(0.8), 0.35)], 0.30)


def cue_pop(rng):
    # The dot ladder is this note pitched up along a pentatonic scale in the game.
    sparkle = highpass(click(rng, 0.03, 9000, 0.004), 3000)
    return echo(place([(0, bell(72, 0.55), 1.0), (0, bell(84, 0.30, 0.6), 0.22), (0, sparkle, 0.25)], 0.62), rng, 0.20, 0.45)


def cue_star(rng):
    return echo(place([(0, bell(88, 0.5), 0.9), (0.055, bell(95, 0.45), 0.7), (0.11, bell(100, 0.4, 0.5), 0.35)], 0.75), rng, 0.30, 0.6)


def cue_win(rng):
    parts = [(0.00, bell(72, 0.6), 0.75), (0.09, bell(76, 0.6), 0.75), (0.18, bell(79, 0.6), 0.80),
             (0.28, bell(84, 1.1), 1.0), (0.28, bell(91, 0.9, 0.6), 0.35)]
    for note in (60, 64, 67, 72):
        parts.append((0.28, piano(note, 1.2, 0.8), 0.26))
    parts.append((0.28, bass(48, 1.0), 0.30))
    return echo(place(parts, 1.7), rng, 0.34, 0.9)


def cue_fail(rng):
    first = lowpass(kalimba(64, 0.32, 0.5), 2400)
    second = lowpass(kalimba(59, 0.50, 0.4), 2000)
    return echo(place([(0, first, 0.9), (0.15, second, 1.0)], 0.72), rng, 0.22, 0.5)


def cue_absorb(rng):
    t = axis(0.28)
    drop = glide(170, 78, 0.28) * np.exp(-t / 0.065)
    dull = lowpass(rng.standard_normal(len(t)), 700) * np.exp(-t / 0.030)
    return place([(0, drop, 1.0), (0, dull, 0.55), (0, modal(0.1, ((410, 0.028, 1.0), (980, 0.014, 0.3))), 0.45)], 0.32)


def cue_fizzle(rng):
    t = axis(0.5)
    wobble = glide(520, 250, 0.5, 14.0) * np.exp(-t / 0.20)
    return echo(place([(0, edges(lowpass(wobble, 3000), 0.01, 0.1), 1.0)], 0.6), rng, 0.2, 0.4)


def cue_portal(rng):
    t = axis(0.34)
    rise = glide(380, 1250, 0.34) * np.sin(np.pi * t / 0.34) ** 1.5
    air = bandpass(rng.standard_normal(len(t)), 1800, 6500) * np.sin(np.pi * t / 0.34) ** 2
    return echo(place([(0, rise, 0.55), (0, air, 0.16), (0.26, bell(91, 0.4, 0.7), 0.6)], 0.72), rng, 0.32, 0.6)


def cue_unlock(rng):
    return echo(place([(0, click(rng, 0.02, 5000), 0.4), (0, wood(1.3, 0.7), 0.5),
                       (0.02, bell(79, 0.45), 0.8), (0.11, bell(86, 0.55), 1.0)], 0.72), rng, 0.26, 0.55)


def cue_hint(rng):
    return echo(place([(0, bell(76, 0.45, 0.6), 0.75), (0.08, bell(83, 0.45, 0.6), 0.75),
                       (0.16, bell(88, 0.6, 0.6), 0.85)], 0.85), rng, 0.34, 0.7)


def cue_undo(rng):
    t = axis(0.13)
    return place([(0, edges(glide(760, 430, 0.13) * np.exp(-t / 0.05), 0.003, 0.03), 1.0), (0, wood(1.2, 0.5), 0.25)], 0.17)


def cue_glass_break(rng):
    # A cracked tile giving way: a handful of small stones, then a low settle.
    parts = [(0, modal(0.22, ((165, 0.075, 1.0), (240, 0.05, 0.5))), 0.7)]
    for i in range(11):
        when = rng.uniform(0.0, 0.26) ** 1.2
        grain = click(rng, 0.05, rng.uniform(1500, 4200), rng.uniform(0.004, 0.011))
        parts.append((when, grain, 0.9 * (1.0 - when / 0.4)))
        parts.append((when, modal(0.05, ((rng.uniform(700, 1900), 0.012, 1.0),)), 0.22))
    return echo(place(parts, 0.44), rng, 0.15, 0.3)


def cue_roll(rng):
    """A marble rolling on wood, as a seamless two-second loop."""
    seconds, overlap = 2.0, 0.25
    t = axis(seconds + overlap)
    rumble = bandpass(np.cumsum(rng.standard_normal(len(t))) * 0.02, 190, 880)
    grain = bandpass(rng.standard_normal(len(t)), 900, 2600) * 0.16
    bumps = 0.62 + 0.20 * np.sin(2 * np.pi * 6.0 * t) + 0.12 * np.sin(2 * np.pi * 9.5 * t + 1.0) + 0.06 * np.sin(2 * np.pi * 15.0 * t + 2.0)
    sound = (rumble / np.max(np.abs(rumble)) + grain) * bumps
    n, k = int(seconds * RATE), int(overlap * RATE)
    fade = np.linspace(0, 1, k)
    loop = sound[:n].copy()
    loop[:k] = loop[:k] * fade + sound[n:n + k] * (1 - fade)
    return loop


# name: (builder, peak, loops)
CUES = {
    "aim_tick": (cue_aim_tick, 0.62, False), "ui_tap": (cue_ui_tap, 0.36, False),
    "ui_back": (cue_ui_back, 0.40, False), "ui_toggle": (cue_ui_toggle, 0.42, False),
    "bounce": (cue_bounce, 0.56, False), "launch": (cue_launch, 0.56, False),
    "pop": (cue_pop, 0.60, False), "star": (cue_star, 0.50, False), "win": (cue_win, 0.66, False),
    "fail": (cue_fail, 0.50, False), "absorb": (cue_absorb, 0.60, False),
    "fizzle": (cue_fizzle, 0.44, False), "portal": (cue_portal, 0.56, False),
    "unlock": (cue_unlock, 0.56, False), "hint": (cue_hint, 0.52, False),
    "undo": (cue_undo, 0.40, False), "glass_break": (cue_glass_break, 0.56, False),
    "roll": (cue_roll, 0.40, True),
}


# --- Files ---------------------------------------------------------------------

def write_pcm(path, mix, peak, loop, rate=RATE):
    """16-bit WAV; mono for a 1-D mix, stereo for a (2, n) one."""
    mix = np.atleast_2d(mix)
    if rate != RATE:
        mix = signal.resample_poly(mix, rate, RATE, axis=1)
    channels, frames = mix.shape
    samples = np.rint(32767 * peak * mix / np.max(np.abs(mix))).astype("<i2")
    data = samples.T.tobytes()
    fmt = struct.pack("<4sIHHIIHH", b"fmt ", 16, 1, channels, rate, rate * 2 * channels, 2 * channels, 16)
    chunks = fmt + struct.pack("<4sI", b"data", len(data)) + data
    if loop:
        marker = struct.pack("<9I", 0, 0, round(1e9 / rate), 60, 0, 0, 0, 1, 0)
        marker += struct.pack("<6I", 0, 0, 0, frames - 1, 0, 0)
        chunks += struct.pack("<4sI", b"smpl", len(marker)) + marker
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<4sI4s", b"RIFF", 4 + len(chunks), b"WAVE") + chunks)


def check(path, channels, rate=RATE):
    with wave.open(str(path), "rb") as audio:
        assert audio.getparams()[:3] == (channels, 2, rate), path
        frames = audio.getnframes()
        assert frames > 0, path
        samples = np.frombuffer(audio.readframes(frames), dtype="<i2").astype(np.float64) / 32768
        peak = np.max(np.abs(samples))
        rms = np.sqrt(np.mean(np.square(samples)))
        assert 0.30 < peak < 0.92, (path, peak)
        assert rms > 0.012, (path, rms)
        # No clicks at the ends of a one-shot.
        if "sfx" in path.parts and path.stem != "roll":
            assert abs(samples[-1]) < 0.02, path
        print(f"{path.name:16} {frames / rate:6.2f}s  peak {peak:.2f}  rms {rms:.3f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="*", help="only these file stems")
    parser.add_argument("--check", action="store_true", help="verify the files on disk")
    args = parser.parse_args()
    for index, (name, score) in enumerate(SCORES.items()):
        if args.only and name not in args.only:
            continue
        path = AUDIO / "music" / f"{name}.wav"
        if not args.check:
            write_pcm(path, music(score, 4100 + index), 0.72, loop=True, rate=MUSIC_RATE)
        check(path, 2, MUSIC_RATE)
    for index, (name, (build, peak, loop)) in enumerate(CUES.items()):
        if args.only and name not in args.only:
            continue
        path = AUDIO / "sfx" / f"{name}.wav"
        if not args.check:
            sound = build(np.random.default_rng(900 + index))
            if not loop:
                sound = edges(sound, 0.0005, 0.03)
            write_pcm(path, sound, peak, loop)
        check(path, 1)


if __name__ == "__main__":
    main()
