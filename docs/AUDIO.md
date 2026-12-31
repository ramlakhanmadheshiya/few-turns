# Audio

Every sound is synthesised by `tools/synth_audio.py` (numpy + scipy), so nothing is licensed from anyone.

```sh
.venv/bin/python -I tools/synth_audio.py            # render everything
.venv/bin/python -I tools/synth_audio.py --only pop win
.venv/bin/python -I tools/synth_audio.py --check    # verify the files on disk
```

**The sound of the game:** a small toy on a wooden table. Soft, round, never harsh.

- **Music** (`assets/audio/music/`, stereo, 32 kHz, seamless loops of 16 bars): one track for the menu and one per chapter, each in its own key and tempo (72 to 92 bpm). Four layers: a soft electric piano playing rolled seventh chords, a kalimba tune on the pentatonic scale (phrases A A' A B B A' A), a slow pad, a round bass, plus a quiet shaker. A little room reverb, folded round the loop so the seam can't be heard.
- **Cues** (`assets/audio/sfx/`, mono, 44.1 kHz):

  | File | When | What it is |
  |---|---|---|
  | `aim_tick` | laying or turning an arrow | a wooden tile set down |
  | `bounce` | the orb turns on an arrow, sign, bend or spinner | a glass marble ticking on wood |
  | `roll` | while the orb rolls (looped, very quiet) | a marble rolling on wood |
  | `launch` | Roll is pressed | a soft push |
  | `pop` | a dot is taken | a little bell; each dot in a run plays the next note of a pentatonic ladder |
  | `unlock` | home opens, a switch flips, a purchase | two bells, a fifth apart |
  | `star`, `win` | getting home, the result card | bells, then a rising chord |
  | `fail`, `absorb`, `fizzle` | a miss: the "uh-oh", the bump, going round in circles | muted kalimba, a dull thud, a wobble |
  | `portal`, `glass_break`, `hint`, `undo` | portals, crumbling floor, hints, a star lost | |
  | `ui_tap`, `ui_back`, `ui_toggle` | buttons | small wooden ticks |

Levels are set in `game/autoload/audio_manager.gd` (`MUSIC_DB`, `ROLL_DB`) and where each cue is played. Godot imports the WAVs with QOA compression; on the web the music is left out of the pack and streamed as Ogg (see the rules file, section 8).
