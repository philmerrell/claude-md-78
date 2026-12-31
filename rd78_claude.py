#!/usr/bin/env python3
"""
Claude → RD-78 MIDI Proof of Concept
Generates drum patterns from natural language and sends them to the Behringer RD-78.

Requirements:
    pip install mido python-rtmidi anthropic

Usage:
    python rd78_claude.py
    python rd78_claude.py --play patterns/kick-kick-snare.json --loops 4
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

STEPS = 16  # 16-step sequencer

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


def find_rd78_port():
    """Try to auto-detect the RD-78 port by name."""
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


def print_pattern(pattern: dict):
    """Print the pattern in a readable grid."""
    print("\n  Step:      1 2 3 4  5 6 7 8  9 0 1 2  3 4 5 6")
    print("  " + "─" * 48)
    for voice, steps in pattern.items():
        hits = ""
        for i, s in enumerate(steps):
            if i % 4 == 0 and i > 0:
                hits += " "
            hits += "█ " if s else "· "
        print(f"  {voice:<12} {hits}")


def send_pattern(pattern: dict, bpm: float, port_name: str, loops: int = 2):
    """Send the pattern to the RD-78 via MIDI."""
    step_duration = 60 / bpm / 4  # 16th note duration in seconds

    print(f"\n🥁 Sending pattern to RD-78 at {bpm} BPM ({loops} loops)...")
    print("   Press Ctrl+C to stop early.\n")

    with mido.open_output(port_name) as port:
        # Schedule every step from one start time so sleep overshoot can't add up
        start = time.perf_counter()
        for loop in range(loops):
            print(f"   Loop {loop + 1}/{loops}")
            for step in range(STEPS):
                for voice, steps in pattern.items():
                    velocity = steps[step]
                    if velocity:
                        note = DRUM_MAP.get(voice)
                        if note:
                            # Note on
                            port.send(mido.Message(
                                'note_on',
                                channel=MIDI_CHANNEL,
                                note=note,
                                velocity=min(int(velocity * 1.27) if velocity > 1 else 100, 127)
                            ))

                # Short note duration then note off
                time.sleep(0.02)
                for voice, steps in pattern.items():
                    if steps[step] and DRUM_MAP.get(voice):
                        port.send(mido.Message(
                            'note_off',
                            channel=MIDI_CHANNEL,
                            note=DRUM_MAP[voice],
                            velocity=0
                        ))

                # Wait until the next step is due
                next_step = start + (loop * STEPS + step + 1) * step_duration
                remaining = next_step - time.perf_counter()
                if remaining > 0:
                    time.sleep(remaining)

    print("\n✅ Done!")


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
    args = parser.parse_args()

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
        print_pattern(saved["pattern"])
        try:
            send_pattern(saved["pattern"], saved["bpm"], port_name, args.loops)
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
