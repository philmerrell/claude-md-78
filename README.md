# Claude MD-78

A proof-of-concept that connects Claude to the Behringer RD-78 drum machine via MIDI. Describe a groove in plain English, and Claude generates a 16-step drum pattern that plays on real hardware.

## How It Works

1. You describe a groove (e.g., "classic 808 trap beat" or "minimal techno kick pattern")
2. Claude interprets your description and generates a 16-step pattern as JSON
3. The pattern is sent to the RD-78 over USB MIDI

## Requirements

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (Python package manager)
- Behringer RD-78 connected via USB
- An [Anthropic API key](https://console.anthropic.com/)

## Setup

```bash
# Clone the repo
git clone https://github.com/philmerrell/claude-md-78.git
cd claude-md-78

# Install uv (if you don't have it)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install dependencies
uv sync

# Set your API key in .env
cp .env.example .env
# Edit .env and add your key
```

## Usage

```bash
uv run python rd78_claude.py
```

The script will auto-detect the RD-78 if connected. Then enter groove descriptions at the prompt:

```
Describe a groove (or 'quit'): four on the floor house beat with open hihats on the offbeats
```

You'll see a visual grid of the pattern, confirm, and it plays on the RD-78.

### Save and replay patterns

After each groove, type a name to save it in `patterns/`, or press Enter to skip. Existing files are never overwritten; a repeated name gets a number added.

Saved patterns play without an API key:

```bash
uv run python rd78_claude.py --play patterns/kick-kick-snare.json --loops 4
```

A pattern can have any number of steps, as long as every voice has the same number. Steps are 16th notes unless the file sets `"steps_per_beat"` (for example, `1` makes each step a full beat). In each row, `0` is a rest, `1` a normal hit, and `2`–`100` sets how hard the hit is.

Add `--button` to start and stop the pattern with the RD-78's own start/stop button, at the tempo set on the machine:

```bash
uv run python rd78_claude.py --play patterns/kick-kick-snare.json --button
```

Select an empty pattern on the RD-78 first, or its own pattern plays at the same time. The script has to stay running; press Ctrl+C to quit.

## MIDI Note Map

Sends on MIDI Channel 1. Note mapping from the [RD-78 MIDI implementation](http://notebook.zoeblade.com/Behringer_RD_MIDI_map.html):

| Voice        | MIDI Note |
|--------------|-----------|
| Bass Drum    | 36        |
| Rim Shot     | 37        |
| Handclap     | 39        |
| Snare        | 40        |
| Hi-Hat       | 46        |
| Cymbal       | 49        |
| Tambourine   | 54        |
| Cowbell      | 56        |
| High Bongo   | 60        |
| Low Bongo    | 61        |
| Low Conga    | 64        |
| Maracas      | 70        |
| Guiro        | 73        |
| Claves       | 75        |
| Metallic     | 80        |

If your RD-78 responds differently (e.g., custom mappings via SynthTribe), adjust the `DRUM_MAP` dictionary in the script.

## Troubleshooting

- **No MIDI ports found** — Make sure the RD-78 is connected via USB and powered on. On macOS it should appear automatically; on Linux you may need `sudo modprobe snd-usb-audio`.
- **Port not auto-detected** — The script looks for "RD", "Behringer", or "rd78" in the port name. If yours differs, select it manually from the numbered list.
- **JSON parse errors** — Occasionally Claude's response may not be valid JSON. Just try again with a rephrased prompt.

## License

MIT
