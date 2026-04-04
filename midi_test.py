#!/usr/bin/env python3
"""Plays each RD-78 voice one at a time. Note which ones you hear."""

import time
import mido

port_name = None
for name in mido.get_output_names():
    if "RD" in name or "Behringer" in name:
        port_name = name
        break

if not port_name:
    print("No RD-78 found.")
    exit(1)

print(f"Using: {port_name}")
print("Each voice plays once with a 2s gap. Note which ones you hear.\n")

voices = [
    (36, "Bass Drum"),
    (37, "Rim Shot"),
    (39, "Handclap"),
    (40, "Snare"),
    (46, "Hi-Hat"),
    (49, "Cymbal"),
    (54, "Tambourine"),
    (56, "Cowbell"),
    (60, "High Bongo"),
    (61, "Low Bongo"),
    (64, "Low Conga"),
    (70, "Maracas"),
    (73, "Guiro"),
    (75, "Claves"),
    (80, "Metallic"),
]

with mido.open_output(port_name) as port:
    for note, name in voices:
        print(f"  Note {note:3d} — {name}")
        port.send(mido.Message('note_on', channel=0, note=note, velocity=127))
        time.sleep(0.4)
        port.send(mido.Message('note_off', channel=0, note=note, velocity=0))
        time.sleep(1.6)

print("\nDone. Which voices made sound and which were silent?")
