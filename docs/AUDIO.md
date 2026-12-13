# Few Turns audio

Pip rolls through a plucked strings, soft drums, and mallet tones. The music has a short,
separate arrangement for the cover and for each chapter. Their tempos, motifs,
and harmony live in `tools/synth_audio.py`. The music and effects are
synthesised without recorded samples.

```sh
.venv/bin/python -I tools/synth_audio.py
.venv/bin/python -I tools/synth_audio.py --check
.venv/bin/python -I tools/synth_audio.py --only menu pop
```

The tool requires NumPy and writes 16-bit mono PCM at 32 kHz. Music wraps note
tails and short echoes across the loop point and includes a forward-loop marker
for Godot. The filenames stay stable so the game and web exporter can pick up
the corresponding tracks. The check reports each file’s duration and validates
its peak and RMS levels. A limiter on the master bus protects overlapping cues.
