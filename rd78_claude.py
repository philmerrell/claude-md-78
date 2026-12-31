#!/usr/bin/env python3
"""
Claude → RD-78 MIDI Proof of Concept
Generates drum patterns from natural language and sends them to the Behringer RD-78.

Requirements:
    pip install mido python-rtmidi anthropic

Usage:
    python rd78_claude.py
    python rd78_claude.py --play patterns/kick-kick-snare.json --loops 4
    python rd78_claude.py --play patterns/kick-kick-snare.json --button
"""

import argparse
import json
import re
import time
from pathlib import Path

import mido
import anthropic
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────────
# RD-78 MIDI note map
# Source: http://notebook.zoeblade.com/Behringer_RD_MIDI_map.html
# ─────────────────────────────────────────────
DRUM_MAP = {
    "bass_drum":    36,
    "rim_shot":     37,
    "clap":         39,
    "snare":        40,
    "hihat":        46,
    "cymbal":       49,
    "tambourine":   54,
    "cowbell":      56,
    "high_bongo":   60,
    "low_bongo":    61,
    "low_conga":    64,
    "maracas":      70,
    "guiro":        73,
    "clave":        75,
    "metallic":     80,
}

MIDI_CHANNEL = 0  # Channel 1 (0-indexed)

STEPS_PER_BEAT = 4  # default step is a 16th note
CLOCKS_PER_BEAT = 24  # MIDI clock rate

PATTERNS_DIR = Path(__file__).resolve().parent / "patterns"


def list_midi_ports():
    """Print available MIDI output ports."""
    ports = mido.get_output_names()
    if not ports:
        print("No MIDI output ports found. Is the RD-78 plugged in via USB?")
        return []
    print("\nAvailable MIDI output ports:")
    for i, name in enumerate(ports):
        print(f"  [{i}] {name}")
    return ports


def find_rd78_port(ports: list | None = None):
    """Try to auto-detect the RD-78 by name (searches output ports by default)."""
    if ports is None:
        ports = mido.get_output_names()
    for port in ports:
        if "RD" in port or "Behringer" in port or "rd78" in port.lower():
            return port
    return None


def ask_claude_for_pattern(prompt: str, client: anthropic.Anthropic) -> dict:
    """
    Send a natural language groove description to Claude.
    Returns a dict of { voice: [bool * 16] } step sequences.
    """
    system = """You are a drum machine programmer. Given a groove description, 
output a 16-step drum pattern as JSON. 

Return ONLY valid JSON with this exact structure — no markdown, no explanation:
{
  "bpm": <integer 60-180>,
  "pattern": {
    "bass_drum":  [1,0,0,0, 1,0,0,0, 1,0,0,0, 1,0,0,0],
    "rim_shot":   [0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0],
    "clap":       [0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0],
    "snare":      [0,0,0,0, 1,0,0,0, 0,0,0,0, 1,0,0,0],
    "hihat":      [0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0],
    "cymbal":     [0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0],
    "tambourine": [0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0],
    "cowbell":    [0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0],
    "high_bongo": [0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0],
    "low_bongo":  [0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0],
    "low_conga":  [0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0],
    "maracas":    [0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0],
    "guiro":      [0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0],
    "clave":      [0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0],
    "metallic":   [0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0]
  }
}

Each array has exactly 16 values: 1 = hit, 0 = rest.
Use 1-127 instead of just 1 to indicate accent/velocity if helpful."""

    print(f"\n🤖 Asking Claude: \"{prompt}\"...")
    response = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": prompt}]
    )

    raw = response.content[0].text.strip()
    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1]  # remove opening ```json
        raw = raw.rsplit("```", 1)[0]  # remove closing ```
        raw = raw.strip()
    try:
        data = json.loads(raw)
        return data
    except json.JSONDecodeError as e:
        print(f"Failed to parse Claude's response as JSON: {e}")
        print("Raw response:", raw)
        raise


def pattern_length(pattern: dict) -> int:
    """Return the number of steps, checking that every voice has the same number."""
    lengths = {len(steps) for steps in pattern.values()}
    if len(lengths) != 1 or 0 in lengths:
        raise ValueError(f"Every voice needs the same number of steps (found {sorted(lengths)})")
    return lengths.pop()


def print_pattern(pattern: dict):
    """Print the pattern in a readable grid."""
    header = ""
    for i in range(pattern_length(pattern)):
        if i % 4 == 0 and i > 0:
            header += " "
        header += f"{(i + 1) % 10} "
    print(f"\n  {'Step:':<12} {header.rstrip()}")
    print("  " + "─" * (13 + len(header)))
    for voice, steps in pattern.items():
        hits = ""
        for i, s in enumerate(steps):
            if i % 4 == 0 and i > 0:
                hits += " "
            hits += "█ " if s else "· "
        print(f"  {voice:<12} {hits}")


def step_notes(pattern: dict, step: int) -> list:
    """Return the (note, velocity) pairs that hit on a step."""
    notes = []
    for voice, steps in pattern.items():
        velocity = steps[step]
        note = DRUM_MAP.get(voice)
        if velocity and note:
            notes.append((note, min(int(velocity * 1.27) if velocity > 1 else 100, 127)))
    return notes


def send_pattern(pattern: dict, bpm: float, port_name: str, loops: int = 2,
                 steps_per_beat: int = STEPS_PER_BEAT):
    """Send the pattern to the RD-78 via MIDI."""
    step_duration = 60 / bpm / steps_per_beat  # seconds
    length = pattern_length(pattern)

    print(f"\n🥁 Sending pattern to RD-78 at {bpm} BPM ({loops} loops)...")
    print("   Press Ctrl+C to stop early.\n")

    with mido.open_output(port_name) as port:
        # Schedule every step from one start time so sleep overshoot can't add up
        start = time.perf_counter()
        for loop in range(loops):
            print(f"   Loop {loop + 1}/{loops}")
            for step in range(length):
                notes = step_notes(pattern, step)
                for note, velocity in notes:
                    port.send(mido.Message('note_on', channel=MIDI_CHANNEL, note=note, velocity=velocity))

                # Short note duration then note off
                time.sleep(0.02)
                for note, _ in notes:
                    port.send(mido.Message('note_off', channel=MIDI_CHANNEL, note=note, velocity=0))

                # Wait until the next step is due
                next_step = start + (loop * length + step + 1) * step_duration
                remaining = next_step - time.perf_counter()
                if remaining > 0:
                    time.sleep(remaining)

    print("\n✅ Done!")


def follow_button(pattern: dict, in_name: str, out_name: str,
                  steps_per_beat: int = STEPS_PER_BEAT):
    """Play the pattern whenever the RD-78 is running, in time with its MIDI clock."""
    print("\n🎛  Press start/stop on the RD-78 to play. Its tempo control sets the speed.")
    print("   Select an empty pattern on the RD-78, or its own pattern will play too.")
    print("   Press Ctrl+C to quit.\n")

    clocks_per_step = CLOCKS_PER_BEAT // steps_per_beat
    length = pattern_length(pattern)
    playing = False
    tick = 0
    sounding = []

    with mido.open_input(in_name) as inp, mido.open_output(out_name) as out:
        def release():
            for note in sounding:
                out.send(mido.Message('note_off', channel=MIDI_CHANNEL, note=note, velocity=0))
            sounding.clear()

        try:
            for msg in inp:
                if msg.type in ("start", "continue"):
                    if msg.type == "start":
                        tick = 0
                    playing = True
                    print("   ▶ Start")
                elif msg.type == "stop":
                    playing = False
                    release()
                    print("   ■ Stop")
                elif msg.type == "clock" and playing:
                    if tick % clocks_per_step == 0:
                        for note, velocity in step_notes(pattern, tick // clocks_per_step % length):
                            out.send(mido.Message('note_on', channel=MIDI_CHANNEL, note=note, velocity=velocity))
                            sounding.append(note)
                    else:
                        release()
                    tick += 1
        finally:
            release()


def save_pattern(name: str, pattern: dict, bpm: float) -> Path:
    """Save a pattern as JSON in patterns/, without overwriting an existing file."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "groove"
    rows = ",\n".join(f"    {json.dumps(v)}: {json.dumps(s)}" for v, s in pattern.items())
    text = f'{{\n  "bpm": {json.dumps(bpm)},\n  "pattern": {{\n{rows}\n  }}\n}}\n'

    PATTERNS_DIR.mkdir(exist_ok=True)
    n = 1
    while True:
        path = PATTERNS_DIR / (f"{slug}.json" if n == 1 else f"{slug}-{n}.json")
        try:
            with open(path, "x") as f:
                f.write(text)
            return path
        except FileExistsError:
            n += 1


def main():
    parser = argparse.ArgumentParser(description="Play drum patterns on the RD-78.")
    parser.add_argument("--play", metavar="FILE", help="play a saved pattern (JSON) without calling Claude")
    parser.add_argument("--loops", type=int, default=2, help="loops for --play (default: 2)")
    parser.add_argument("--button", action="store_true",
                        help="with --play: start and stop using the RD-78's own button, at its tempo")
    args = parser.parse_args()
    if args.button and not args.play:
        parser.error("--button needs --play FILE")

    print("╔══════════════════════════════════════╗")
    print("║   Claude → Behringer RD-78 MIDI POC  ║")
    print("╚══════════════════════════════════════╝")

    # 1. Find MIDI port
    ports = list_midi_ports()
    if not ports:
        return

    rd78 = find_rd78_port()
    if rd78:
        print(f"\n✅ Auto-detected RD-78: \"{rd78}\"")
        port_name = rd78
    else:
        idx = int(input("\nEnter port number to use: "))
        port_name = ports[idx]

    if args.play:
        with open(args.play) as f:
            saved = json.load(f)
        steps_per_beat = saved.get("steps_per_beat", STEPS_PER_BEAT)
        if steps_per_beat not in (1, 2, 3, 4, 6, 8, 12):
            parser.error("steps_per_beat must be 1, 2, 3, 4, 6, 8 or 12")
        print_pattern(saved["pattern"])
        try:
            if args.button:
                in_name = find_rd78_port(mido.get_input_names())
                if not in_name:
                    print("Can't find the RD-78's MIDI input, so its button can't be read.")
                    return
                follow_button(saved["pattern"], in_name, port_name, steps_per_beat)
            else:
                send_pattern(saved["pattern"], saved["bpm"], port_name, args.loops, steps_per_beat)
        except KeyboardInterrupt:
            print("\nStopped.")
        return

    # 2. Set up Claude client
    # Reads ANTHROPIC_API_KEY from environment automatically
    client = anthropic.Anthropic()

    # 3. Main loop
    while True:
        print("\n" + "─" * 44)
        groove = input("Describe a groove (or 'quit'): ").strip()
        if groove.lower() in ("quit", "exit", "q"):
            break

        try:
            result = ask_claude_for_pattern(groove, client)
            bpm = result.get("bpm", 120)
            pattern = result.get("pattern", {})

            print_pattern(pattern)
            print(f"\n  BPM: {bpm}")

            confirm = input("\nSend to RD-78? (y/n): ").strip().lower()
            if confirm == "y":
                loops = input("How many loops? [2]: ").strip()
                loops = int(loops) if loops.isdigit() else 2
                try:
                    send_pattern(pattern, bpm, port_name, loops)
                except KeyboardInterrupt:
                    print("\nStopped.")

            name = input("\nName to save this groove (Enter to skip): ").strip()
            if name:
                path = save_pattern(name, pattern, bpm)
                print(f"Saved to {path}")

        except KeyboardInterrupt:
            print("\nStopped.")
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    main()
