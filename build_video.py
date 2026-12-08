#!/usr/bin/env python3
"""Build the Astral Age Sprint entry video from its materials.

"Nara and the Heart Star" — a 30-second vertical pilot for an 80s New Age
space magic fantasy series. Everything in this entry is original: the eight
stills (assets/shot-1.png .. shot-8.png) were generated for this entry by an
AI image model from the entry's own prompts, and the soundtrack is
synthesised from scratch below (no samples, no sample packs).

What this script does, in order:
  1. Synthesises the original New Age soundtrack (slow synth pad chords +
     bell arpeggio) to assets/audio.wav (44.1 kHz stereo 16-bit PCM).
  2. Normalises the eight stills to 1080x1920 and gives each a slow
     zoom (in on even shots, out on odd shots) with ffmpeg's zoompan,
     113 frames per shot at 30 fps, so each shot plays for ~3.77 s.
  3. Concatenates the shots and muxes the soundtrack in as AAC,
     writing video.mp4 (H.264, yuv420p, 1080x1920, ~30.13 s) at the
     repository root.
  4. Makes keyframes.jpg with exactly the commands from the bounty brief
     (ffprobe duration, eight stills sampled at (i + 0.5) * D / 8, tiled
     4x2 with -q:v 3; -q:v 8 if the sheet would exceed 1 MiB). The
     intermediate still-*.png files live in a temporary directory and are
     never written into the repository.

Requirements: python3 with numpy and Pillow, ffmpeg + ffprobe on PATH.
Deterministic: the audio is pure numpy synthesis and the video encode uses
fixed parameters, so re-running this script reproduces video.mp4.

Usage: python3 build_video.py
"""

import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(ROOT, "assets")
VIDEO_OUT = os.path.join(ROOT, "video.mp4")
SHEET_OUT = os.path.join(ROOT, "keyframes.jpg")

FPS = 30
SHOT_FRAMES = 113            # 113 frames at 30 fps = 3.7667 s per shot
N_SHOTS = 8
DURATION = N_SHOTS * SHOT_FRAMES / FPS   # 30.1333 s
WIDTH, HEIGHT = 1080, 1920

SR = 44100


def run(cmd, cwd=None):
    """Run a command, raising on failure, with the command printed."""
    print("+ " + " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, check=True)


# ---------------------------------------------------------------- audio

# Four slow pad chords, one per ~7.53 s, in A minor (New Age dreaminess).
# Frequencies in Hz.
CHORDS = [
    # Am9:  A2 C3 E3 G3 B3
    [110.00, 130.81, 164.81, 196.00, 246.94],
    # Fmaj7: F2 A2 C3 E3
    [87.31, 110.00, 130.81, 164.81],
    # Cmaj7: C3 E3 G3 B3
    [130.81, 164.81, 196.00, 246.94],
    # G6:    G2 B2 D3 E3
    [98.00, 123.47, 146.83, 164.81],
]

# Bell arpeggio notes (A minor pentatonic, two octaves), one every 0.375 s.
ARP_NOTES = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00,
             783.99, 659.25, 587.33, 523.25]
ARP_STEP = 0.375


def synth_audio(path):
    """Synthesise the 30.13 s New Age soundtrack and write it as WAV."""
    n = int(SR * DURATION)
    t = np.arange(n, dtype=np.float64) / SR
    pad = np.zeros(n)
    chord_len = DURATION / len(CHORDS)

    for k, chord in enumerate(CHORDS):
        start = k * chord_len
        end = min((k + 1) * chord_len + 1.5, DURATION)
        i0 = int(start * SR)
        i1 = int(end * SR)
        seg_t = t[i0:i1]
        # Raised-cosine attack (1.5 s) and release (last 1.5 s): crossfades.
        env = np.ones(i1 - i0)
        atk = int(1.5 * SR)
        rel = int(1.5 * SR)
        env[:atk] = 0.5 - 0.5 * np.cos(np.pi * np.arange(atk) / atk)
        env[-rel:] = 0.5 + 0.5 * np.cos(np.pi * np.arange(rel) / rel)
        for f in chord:
            tone = (np.sin(2 * np.pi * f * seg_t)
                    + 0.35 * np.sin(2 * np.pi * f * 1.003 * seg_t)
                    + 0.25 * np.sin(2 * np.pi * f * 2.0 * seg_t))
            pad[i0:i1] += tone * env
    pad *= 0.30 / max(len(c) for c in CHORDS)
    # Slow shimmer LFO on the pad.
    pad *= 1.0 + 0.08 * np.sin(2 * np.pi * 0.08 * t)

    # Bell arpeggio, alternating slightly left / right.
    arp_l = np.zeros(n)
    arp_r = np.zeros(n)
    note_idx = 0
    t0 = 0.5
    while t0 < DURATION - 0.5:
        f = ARP_NOTES[note_idx % len(ARP_NOTES)]
        j0 = int(t0 * SR)
        j1 = min(int((t0 + 2.0) * SR), n)
        dt = t[j0:j1] - t0
        bell = (np.sin(2 * np.pi * f * dt) * np.exp(-dt / 0.45)
                + 0.3 * np.sin(2 * np.pi * f * 3.01 * dt)
                * np.exp(-dt / 0.20))
        if note_idx % 2 == 0:
            arp_l[j0:j1] += bell * 0.20
            arp_r[j0:j1] += bell * 0.13
        else:
            arp_l[j0:j1] += bell * 0.13
            arp_r[j0:j1] += bell * 0.20
        note_idx += 1
        t0 += ARP_STEP

    stereo = np.stack([pad + arp_l, pad + arp_r], axis=1)
    # Master fades: 0.8 s in, 2.5 s out (cosine).
    fade_in = int(0.8 * SR)
    fade_out = int(2.5 * SR)
    stereo[:fade_in] *= (0.5 - 0.5 * np.cos(
        np.pi * np.arange(fade_in) / fade_in))[:, None]
    stereo[-fade_out:] *= (0.5 + 0.5 * np.cos(
        np.pi * np.arange(fade_out) / fade_out))[:, None]
    peak = np.max(np.abs(stereo))
    stereo *= 0.85 / peak
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"wrote {path} ({os.path.getsize(path)} bytes, {DURATION:.3f} s)")


# ---------------------------------------------------------------- video

def normalise_stills(tmpdir):
    """Centre-crop/resize every still to exactly 1080x1920."""
    norm = os.path.join(tmpdir, "norm")
    os.makedirs(norm)
    for i in range(1, N_SHOTS + 1):
        src = os.path.join(ASSETS, f"shot-{i}.png")
        dst = os.path.join(norm, f"shot-{i}.png")
        im = Image.open(src).convert("RGB")
        # Already 9:16; scale to 1080x1920 with a centre crop if ever needed.
        w, h = im.size
        scale = max(WIDTH / w, HEIGHT / h)
        im = im.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
        left = (im.width - WIDTH) // 2
        top = (im.height - HEIGHT) // 2
        im.crop((left, top, left + WIDTH, top + HEIGHT)).save(dst)
    return norm


def build_segments(norm, tmpdir):
    """One zoompan segment per shot, 113 frames each at 30 fps."""
    segs = []
    for i in range(1, N_SHOTS + 1):
        seg = os.path.join(tmpdir, f"seg-{i}.mp4")
        # Even shots zoom in, odd shots zoom out, for gentle variety.
        if i % 2 == 0:
            zoom = "1+0.0009*on"
        else:
            zoom = "1.10-0.0009*on"
        run([
            "ffmpeg", "-v", "error", "-y", "-loop", "1",
            "-i", os.path.join(norm, f"shot-{i}.png"),
            "-vf", (f"zoompan=z='{zoom}':d={SHOT_FRAMES}:"
                    f"s={WIDTH}x{HEIGHT}:fps={FPS}"),
            "-frames:v", str(SHOT_FRAMES),
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p",
            seg,
        ])
        segs.append(seg)
    return segs


def concat_and_mux(segs, audio_path, tmpdir):
    """Concatenate the segments, mux the soundtrack, write video.mp4."""
    lst = os.path.join(tmpdir, "segments.txt")
    with open(lst, "w") as f:
        for seg in segs:
            f.write(f"file '{seg}'\n")
    silent = os.path.join(tmpdir, "silent.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0",
         "-i", lst, "-c", "copy", silent])
    run(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", audio_path,
         "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac",
         "-b:a", "160k", "-movflags", "+faststart", VIDEO_OUT])
    print(f"wrote {VIDEO_OUT} ({os.path.getsize(VIDEO_OUT)} bytes)")


# ------------------------------------------------------------- keyframes

def make_keyframes():
    """Make keyframes.jpg with exactly the brief's commands.

    The intermediate still-*.png files live in a temporary directory and
    are deleted afterwards: they must not enter the repository.
    """
    duration = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", VIDEO_OUT],
        capture_output=True, text=True, check=True).stdout.strip())
    print(f"video duration: {duration:.3f} s")
    with tempfile.TemporaryDirectory() as tmpdir:
        for i in range(8):
            tval = f"{(i + 0.5) * duration / 8:.3f}"
            run(["ffmpeg", "-v", "error", "-y", "-ss", tval,
                 "-i", VIDEO_OUT, "-frames:v", "1",
                 "-vf", ("scale=248:441:force_original_aspect_ratio=decrease,"
                         "pad=248:441:(ow-iw)/2:(oh-ih)/2:black"),
                 os.path.join(tmpdir, f"still-{i}.png")])
        quality = "3"
        run(["ffmpeg", "-v", "error", "-y", "-i",
             os.path.join(tmpdir, "still-%d.png"),
             "-vf", "tile=4x2:padding=4:color=black",
             "-frames:v", "1", "-q:v", quality, SHEET_OUT])
        if os.path.getsize(SHEET_OUT) > 1_048_576:
            print("sheet over 1 MiB, retrying with -q:v 8")
            run(["ffmpeg", "-v", "error", "-y", "-i",
                 os.path.join(tmpdir, "still-%d.png"),
                 "-vf", "tile=4x2:padding=4:color=black",
                 "-frames:v", "1", "-q:v", "8", SHEET_OUT])
    print(f"wrote {SHEET_OUT} ({os.path.getsize(SHEET_OUT)} bytes)")


def main():
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            print(f"error: {tool} not on PATH", file=sys.stderr)
            sys.exit(1)
    audio_path = os.path.join(ASSETS, "audio.wav")
    synth_audio(audio_path)
    with tempfile.TemporaryDirectory() as tmpdir:
        norm = normalise_stills(tmpdir)
        segs = build_segments(norm, tmpdir)
        concat_and_mux(segs, audio_path, tmpdir)
    make_keyframes()
    print("done.")


if __name__ == "__main__":
    main()
