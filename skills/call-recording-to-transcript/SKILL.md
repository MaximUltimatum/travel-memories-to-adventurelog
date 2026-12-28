---
name: Call Recording to Transcript
description: Transcribe a phone call recording (such as an .m4a exported from the Pixel Google Phone app) into a timestamped, speaker-aware transcript using local faster-whisper
---

# Call Recording to Transcript

Turn a phone call recording into a clean transcript on this machine with local `faster-whisper` — audio never leaves the computer. `scripts/transcribe_call.py` handles one-time setup, ffmpeg normalization, channel detection, transcription, and output formats. Paths below are relative to this skill's base directory.

## 1. Get the recording off the Pixel

The native Google Phone call recorder keeps recordings in a private app directory, so they generally don't appear when browsing `/sdcard` in a file manager. The reliable route:

1. **Phone app → Recents → tap the call → tap the recording → Share / Save to Files** (or share to Drive / Quick Share). Exports are typically `.m4a` (AAC), named after the caller and date.
2. Move the exported file here — USB `adb pull`, Quick Share, Drive download, `scp`, etc. For example:
   `adb pull /sdcard/Download/Call\ recording\ -\ Name\ -\ 2026-12-28.m4a ~/projects/temp/`
3. If the user hasn't given a path, ask for it. Verify the file with:
   `ffprobe -v error -show_entries format=duration,format_name -show_entries stream=codec_name,channels,sample_rate -of default=noprint_wrappers=1 <file>`

## 2. Bootstrap (once)

`python3 scripts/transcribe_call.py --setup`

Creates `~/.venvs/asr` and installs `faster-whisper`. This machine has an RTX 5070 Ti, so CUDA/float16 is used automatically; the script falls back to CPU/int8 if CUDA is unavailable. The default `large-v3-turbo` model (~1.6 GB) downloads on first run.

## 3. Transcribe

`~/.venvs/asr/bin/python scripts/transcribe_call.py <recording.m4a> --hotwords "Alice Smith, Bob Jones, Project Apollo"`

Useful flags:
- `--hotwords "..."` — names, addresses, jargon, account terms (biggest accuracy win on calls)
- `--prompt "..."` — extra context for the model; combined with `--hotwords` if both are given
- `--model large-v3` — slower, maximum accuracy
- `--language en` — skip language auto-detection
- `--prepare-only` — inspect channels and write the normalized WAV without loading a model
- `--split-channels` / `--mono` — force or disable two-channel speaker separation
- `--no-cleanup` / `--bandpass` — gentler filtering for already-clean audio or very noisy lines
- `--output-dir <dir>`, `--device cpu|cuda`

Outputs are written beside the input (or `--output-dir`):
- `<stem>.txt` — `[MM:SS]` timestamped lines, with `Speaker 1` / `Speaker 2` when channels are separated
- `<stem>.srt` — subtitles
- `<stem>.json` — segments with `start`, `end`, `text`, `speaker`
- `<stem>.16k.wav` — normalized audio, kept so re-runs skip ffmpeg

The script uses `vad_filter=True` and `condition_on_previous_text=False` to reduce silence hallucinations and repetition loops on line noise.

## 4. Speaker labels

- If the recording has both parties on separate channels, the script detects distinct left/right audio (or force with `--split-channels`), transcribes each channel separately, and merges them chronologically as `Speaker 1` / `Speaker 2`. Use `--prepare-only` first to confirm the channel layout.
- A mono mix of two speakers is **not** handled by Whisper — it produces one continuous stream. For diarization, offer `whisperx --diarize` in a separate venv (requires a free HuggingFace token and accepting `pyannote/speaker-diarization-3.1` terms), or do a manual labeling pass over the timestamped `.txt`.

## 5. Verify before handing it over

- Spot-check names, phone numbers, addresses, amounts and dates against the audio — Whisper's most common errors on phone calls.
- Watch for repeated or gibberish lines (hallucinations on hold music, static, or silence). If quality is poor, re-run with `--model large-v3` or `--bandpass`; if the source is already high quality, try `--no-cleanup`.
- Report the output paths and flag any low-confidence or overlapping-speech sections.

Privacy/legal: everything runs locally. When the user wasn't a party to the call, remind them to confirm recording/transcription consent under applicable local law.
