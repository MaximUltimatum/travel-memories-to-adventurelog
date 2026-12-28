#!/usr/bin/env python3
"""Normalize and transcribe a phone call recording with local faster-whisper."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

VENV = Path.home() / ".venvs" / "asr"
AUDIO_EXTENSIONS = {
    ".m4a", ".mp3", ".wav", ".ogg", ".aac", ".amr", ".flac",
    ".opus", ".wma", ".3gp", ".mp4", ".webm", ".mkv",
}


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def probe(path):
    out = run([
        "ffprobe", "-v", "error",
        "-show_entries", "stream=codec_type,channels,sample_rate,channel_layout",
        "-show_entries", "format=duration,format_name",
        "-of", "json", str(path),
    ]).stdout
    data = json.loads(out)
    stream = next((s for s in data["streams"] if s.get("codec_type") == "audio"), None)
    if stream is None:
        raise ValueError(f"No audio stream found in {path}")
    return stream, float(data.get("format", {}).get("duration", 0) or 0)


def channels_distinct(path):
    """True when L and R differ enough to plausibly be two call participants."""
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-af", "pan=mono|c0=c0-c1,volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    match = re.search(r"mean_volume:\s*([-\d.]+) dB", proc.stderr)
    if not match:
        return False
    return float(match.group(1)) > -35.0


def prepare(src, dst, *, channel=None, cleanup=True, bandpass=False):
    filters = []
    if channel is not None:
        filters.append(f"pan=mono|c0=c{channel}")
    if cleanup:
        filters.append("highpass=f=70")
        if bandpass:
            filters.append("lowpass=f=4000")
        filters.append("loudnorm=I=-16:TP=-1.5:LRA=11")
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src)]
    if filters:
        cmd += ["-af", ",".join(filters)]
    cmd += ["-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(dst)]
    run(cmd)


def setup():
    if not (VENV / "bin" / "python").exists():
        print(f"Creating virtualenv at {VENV}")
        run([sys.executable, "-m", "venv", str(VENV)])
    print("Installing / upgrading faster-whisper ...")
    subprocess.run(
        [str(VENV / "bin" / "pip"), "install", "--upgrade", "faster-whisper"],
        check=True,
    )
    print(f"Ready. Run: {VENV / 'bin' / 'python'} {Path(__file__)} <recording.m4a>")


def format_timestamp(seconds, *, srt=False):
    ms = int(round(seconds * 1000))
    hours, rem = divmod(ms, 3600000)
    minutes, rem = divmod(rem, 60000)
    secs, millis = divmod(rem, 1000)
    if srt:
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
    return f"{hours:02d}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


def load_and_transcribe(wav, args):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit(f"faster-whisper missing from {VENV}; run: python3 {Path(__file__)} --setup")

    kwargs = {}
    if args.language:
        kwargs["language"] = args.language
    if args.hotwords and args.prompt:
        kwargs["initial_prompt"] = f"{args.prompt} Key terms: {args.hotwords}"
    elif args.hotwords:
        kwargs["hotwords"] = args.hotwords
    elif args.prompt:
        kwargs["initial_prompt"] = args.prompt

    candidates = (
        [("cuda", "float16"), ("cpu", "int8")] if args.device == "auto"
        else [(args.device, "float16" if args.device == "cuda" else "int8")]
    )
    last_error = None
    for device, compute_type in candidates:
        try:
            model = WhisperModel(args.model, device=device, compute_type=compute_type)
            segments, info = model.transcribe(
                str(wav),
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 500},
                condition_on_previous_text=False,
                beam_size=5,
                **kwargs,
            )
            rows = [
                {"start": s.start, "end": s.end, "text": s.text.strip(), "speaker": None}
                for s in segments
            ]
            print(f"Transcribed with {args.model} on {device}/{compute_type} ({info.language})")
            return rows, info.language
        except Exception as exc:  # noqa: BLE001 - CUDA init can fail in several ways
            last_error = exc
            print(f"Warning: {device}/{compute_type} failed ({exc}); trying next device", file=sys.stderr)
    raise RuntimeError(f"Transcription failed on all devices: {last_error}")


def write_outputs(base, rows, meta):
    txt = []
    srt = []
    for i, row in enumerate(rows, 1):
        prefix = f"{row['speaker']}: " if row.get("speaker") else ""
        txt.append(f"[{format_timestamp(row['start'])}] {prefix}{row['text']}")
        srt += [
            str(i),
            f"{format_timestamp(row['start'], srt=True)} --> {format_timestamp(row['end'], srt=True)}",
            f"{prefix}{row['text']}",
            "",
        ]
    (base.with_suffix(".txt")).write_text("\n".join(txt) + "\n", encoding="utf-8")
    (base.with_suffix(".srt")).write_text("\n".join(srt), encoding="utf-8")
    payload = dict(meta, segments=rows)
    (base.with_suffix(".json")).write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def merge_channels(left, right):
    """Interleave two channel transcripts in chronological order."""
    rows = [
        dict(row, speaker=f"Speaker {index}")
        for index, channel_rows in enumerate((left, right), 1)
        for row in channel_rows
    ]
    return sorted(rows, key=lambda r: r["start"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, help="phone call recording")
    parser.add_argument("--setup", action="store_true", help="create ~/.venvs/asr and install faster-whisper")
    parser.add_argument("--model", default="large-v3-turbo", help="Whisper model (default: large-v3-turbo)")
    parser.add_argument("--language", help="language code, e.g. en (default: auto-detect)")
    parser.add_argument("--hotwords", help="comma-separated names / jargon to bias recognition")
    parser.add_argument("--prompt", help="additional transcription context")
    parser.add_argument("--output-dir", type=Path, help="where to write outputs (default: input's directory)")
    parser.add_argument("--device", choices=["auto", "cuda", "cpu"], default="auto")
    parser.add_argument("--split-channels", action="store_true", help="treat stereo L/R as two speakers")
    parser.add_argument("--mono", action="store_true", help="always downmix to mono")
    parser.add_argument("--prepare-only", action="store_true", help="only normalize audio and report channel layout")
    parser.add_argument("--no-cleanup", action="store_true", help="skip highpass and loudnorm filters")
    parser.add_argument("--bandpass", action="store_true", help="also apply a 4 kHz lowpass for noisy lines")
    args = parser.parse_args()

    if args.setup:
        setup()
        return
    if args.input is None:
        parser.error("input recording is required (or use --setup)")

    src = args.input.expanduser().resolve()
    if not src.is_file():
        sys.exit(f"File not found: {src}")
    if src.suffix.lower() not in AUDIO_EXTENSIONS:
        print(f"Warning: unexpected extension {src.suffix}; trying anyway", file=sys.stderr)

    out_dir = (args.output_dir or src.parent).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    base = out_dir / src.stem

    stream, duration = probe(src)
    channels = int(stream.get("channels", 1))
    print(f"Input: {src.name} | {duration / 60:.1f} min | {channels} ch | {stream.get('sample_rate', '?')} Hz")

    if channels > 1 and args.split_channels:
        split = True
    elif channels > 1 and args.mono:
        split = False
    elif channels > 1:
        split = channels_distinct(src)
        print(f"Stereo channels appear {'distinct (two parties)' if split else 'the same (downmixing)'}")
    else:
        split = False

    cleanup_opts = {"cleanup": not args.no_cleanup, "bandpass": args.bandpass}

    if split:
        wavs = []
        for idx in (0, 1):
            wav = base.with_name(f"{base.name}.ch{idx + 1}.16k.wav")
            prepare(src, wav, channel=idx, **cleanup_opts)
            wavs.append(wav)
        if args.prepare_only:
            print("Prepared:", *wavs, sep="\n  ")
            return
        results = [load_and_transcribe(wav, args) for wav in wavs]
        rows = merge_channels(results[0][0], results[1][0])
        language = results[0][1]
        mode = "split-channels"
    else:
        wav = base.with_name(f"{base.name}.16k.wav")
        prepare(src, wav, **cleanup_opts)
        if args.prepare_only:
            print(f"Prepared: {wav}")
            return
        rows, language = load_and_transcribe(wav, args)
        mode = "mono"

    write_outputs(base, rows, {
        "source": str(src),
        "model": args.model,
        "language": language,
        "duration_seconds": round(duration, 2),
        "speaker_mode": mode,
    })
    print(f"Wrote {base.with_suffix('.txt')}, {base.with_suffix('.srt')}, {base.with_suffix('.json')} ({len(rows)} segments)")


if __name__ == "__main__":
    main()
