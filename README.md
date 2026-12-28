# OpenCode skills

Personal OpenCode skills. Registered in `~/.config/opencode/opencode.jsonc` via `skills`.

## Skills

- `transcript-to-adventurelog` — archives older relatives' journeys from a conversation transcript into AdventureLog collections, trips, locations, visits, notes and photos, filling approximate details generously. Server origin and sharing target default to `skills/transcript-to-adventurelog/config.sample.json` (override with a local `config.json`). Includes `scripts/al_api.py` for authenticated API calls.
- `call-recording-to-transcript` — transcribes phone call recordings (e.g. exported from the Pixel Google Phone app) locally with `faster-whisper` into timestamped, speaker-aware TXT/SRT/JSON. Includes `scripts/transcribe_call.py` for setup, audio normalization and channel detection.
