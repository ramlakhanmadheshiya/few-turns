# Few Turns audio

Pip rolls through a wooden and ceramic soundscape. The music has a short,
separate arrangement for the cover and for each chapter. Their tempos, meters,
motifs, and harmony live in `tools/synth_audio.py`. The music and effects are
synthesised without recorded samples.

```sh
.venv/bin/python -I tools/synth_audio.py
.venv/bin/python -I tools/synth_audio.py --check
.venv/bin/python -I tools/synth_audio.py --only menu pop
```

The tool requires NumPy and writes 16-bit mono PCM at 32 kHz. Music wraps note
tails and short echoes across the loop point and includes a forward-loop marker
for Godot. The filenames stay stable so the game and web exporter can pick up
the corresponding tracks.
