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

# Set your API key
export ANTHROPIC_API_KEY="sk-ant-..."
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

## MIDI Note Map

| Voice        | MIDI Note | Note Name |
|--------------|-----------|-----------|
| Bass Drum    | 36        | C2        |
| Snare        | 38        | D2        |
| Clap         | 39        | D#2       |
| Rim Shot     | 37        | C#2       |
| Metallic     | 56        | G#3       |
| Maracas      | 70        | A#4       |
| Tambourine   | 54        | F#3       |
| Guiro        | 73        | C#5       |
| Clave        | 75        | D#5       |
| Cowbell      | 56        | G#3       |
| Low Conga    | 64        | E4        |
| Low Bongo    | 61        | C#4       |
| High Bongo   | 60        | C4        |

These follow the General MIDI drum layout. If your RD-78 responds differently, adjust the `DRUM_MAP` dictionary in the script. Refer to the MIDI implementation chart in the RD-78 manual.

## Troubleshooting

- **No MIDI ports found** — Make sure the RD-78 is connected via USB and powered on. On macOS it should appear automatically; on Linux you may need `sudo modprobe snd-usb-audio`.
- **Port not auto-detected** — The script looks for "RD", "Behringer", or "rd78" in the port name. If yours differs, select it manually from the numbered list.
- **JSON parse errors** — Occasionally Claude's response may not be valid JSON. Just try again with a rephrased prompt.

## License

MIT
