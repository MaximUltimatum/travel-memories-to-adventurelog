# A note:
_This is the output of a few hours of tinkering and throwing together scripts with an LLM.
I make no claims about efficiency or correctness of the result, and while I have reviewed each
line in good faith, Python is not the langauge I am most familiar with. Use at your own risk._

_I am publishing because I found it helpful for recording the travels of older relatives, for archival
and easy lookup in adventurelog when I am next in the state in question and think to myself:
"didn't grandpa foobar have some amazing waterfall he always mentioned in this state?"_


# OpenCode skills

Personal OpenCode skills. Registered in `~/.config/opencode/opencode.jsonc` via `skills`.

## Skills

- `transcript-to-adventurelog` — archives older relatives' journeys from a conversation transcript into AdventureLog collections, trips, locations, visits, notes and photos, filling approximate details generously. Server origin and sharing target default to `skills/transcript-to-adventurelog/config.sample.json` (override with a local `config.json`). Includes `scripts/al_api.py` for authenticated API calls.
- `call-recording-to-transcript` — transcribes phone call recordings (e.g. exported from the Pixel Google Phone app) locally with `faster-whisper` into timestamped, speaker-aware TXT/SRT/JSON. Includes `scripts/transcribe_call.py` for setup, audio normalization and channel detection.
