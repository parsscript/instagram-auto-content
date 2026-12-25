"""Soundtrack: real CC0 recordings from the music/ folder. No synth, no voiceover."""
import hashlib
import subprocess
from pathlib import Path

MUSIC = Path(__file__).parent / "music"  # add or delete mp3 files here to change the sound


def tracks():
    return sorted(p for p in MUSIC.glob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a"))


def pick(day_number, slot):
    """Rotate through every track, so neighbouring videos and days never share one."""
    files = tracks()
    if not files:
        raise RuntimeError("music/ is empty: add at least one royalty-free mp3")
    # stable shuffle, independent of file names
    files.sort(key=lambda p: hashlib.md5(p.name.encode()).hexdigest())
    return files[(day_number * 5 + slot) % len(files)]


def soundtrack(path, seconds, day_number, slot):
    fade_out = max(0, seconds - 1.2)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-i", str(pick(day_number, slot)),
                    "-t", f"{seconds:.2f}", "-af",
                    f"afade=t=in:d=0.3,afade=t=out:st={fade_out:.2f}:d=1.2",
                    "-ar", "44100", "-ac", "2", str(path)], check=True, timeout=180)
    return Path(path)
