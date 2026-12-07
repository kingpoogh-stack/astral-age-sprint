#!/usr/bin/env python3
"""Build the "Astral Age Sprint" pilot video from this entry's own assets.

Everything in the video is made here, from material this repository ships:
the eight scene stills in assets/ (original generated art of one hooded
traveller's journey) and an original synth-pad soundtrack synthesised with
ffmpeg's tone generators. No borrowed footage, art or music.

Pipeline:
  1. Each still becomes a 6-second vertical clip (1080x1920, 30 fps) with a
     slow zoom and gentle fade in/out, so the stills play as shots.
  2. The eight clips are concatenated into a silent 48-second cut.
  3. A New Age pad soundtrack (four slow chords, crossfaded, with a soft
     high shimmer and a breath of pink noise) is synthesised.
  4. Picture and sound are muxed into video.mp4 (H.264 + AAC).

Run:  python3 build_video.py
It writes video.mp4 at the repository root and prints its path.
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
WORK = os.path.join(HERE, ".build")
OUT = os.path.join(HERE, "video.mp4")

SCENES = 8
SCENE_SECONDS = 6
FPS = 30
FRAMES = SCENE_SECONDS * FPS
WIDTH, HEIGHT = 1080, 1920

# Four slow New Age chords, one per pair of scenes: Am(add9), Fmaj7,
# Cmaj7, G(add9). Frequencies in Hz.
CHORDS = [
    [110.00, 164.81, 246.94, 329.63],   # A2  E3  B3  E4
    [87.31, 130.81, 220.00, 329.63],    # F2  C3  A3  E4
    [130.81, 196.00, 246.94, 329.63],   # C3  G3  B3  E4
    [98.00, 146.83, 220.00, 246.94],    # G2  D3  A3  B3
]
CHORD_SECONDS = 13.5
CROSSFADE = 2.0
TOTAL_SECONDS = SCENES * SCENE_SECONDS  # 48


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def scene_clip(index):
    """One still -> one 6 s zooming clip."""
    src = os.path.join(ASSETS, "scene-%d.png" % index)
    dst = os.path.join(WORK, "clip-%d.mp4" % index)
    if index % 2 == 0:
        zoom = "1+0.08*on/%d" % FRAMES          # slow push-in
    else:
        zoom = "1.08-0.08*on/%d" % FRAMES       # slow pull-out
    vf = (
        "scale=2160:3840,"
        "zoompan=z='%s':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        ":d=%d:s=%dx%d:fps=%d,"
        "fade=t=in:st=0:d=0.4,fade=t=out:st=%.1f:d=0.4,"
        "format=yuv420p"
        % (zoom, FRAMES, WIDTH, HEIGHT, FPS, SCENE_SECONDS - 0.4)
    )
    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", src,
         "-vf", vf, "-t", str(SCENE_SECONDS), "-r", str(FPS),
         "-c:v", "libx264", "-crf", "19", "-preset", "medium", dst])
    return dst


def chord_mix(index, freqs):
    """One chord -> one stereo pad segment (slightly detuned pair per note)."""
    dst = os.path.join(WORK, "chord-%d.wav" % index)
    cmd = ["ffmpeg", "-v", "error", "-y"]
    filters = []
    labels = []
    for n, f in enumerate(freqs):
        for side, detune in enumerate((1.0, 1.003)):
            cmd += ["-f", "lavfi", "-i",
                    "sine=frequency=%.2f:sample_rate=44100" % (f * detune)]
            lab = "s%d_%d" % (n, side)
            filters.append("[%d:a]atrim=0:%.1f,asetpts=N/SR/TB,"
                           "volume=0.05,pan=stereo|c0=%.2f*c0|c1=%.2f*c0[%s]"
                           % (len(labels), CHORD_SECONDS,
                              0.8 if side == 0 else 0.35,
                              0.35 if side == 0 else 0.8, lab))
            labels.append(lab)
    mix = "".join("[%s]" % lab for lab in labels)
    filters.append("%samix=inputs=%d:normalize=0,"
                   "tremolo=f=0.1:d=0.25,lowpass=f=3200[pad]"
                   % (mix, len(labels)))
    cmd += ["-filter_complex", ";".join(filters),
            "-map", "[pad]", "-t", "%.1f" % CHORD_SECONDS, dst]
    run(cmd)
    return dst


def soundtrack(chord_files):
    """Crossfade the chords, add shimmer and air, fade the whole bed."""
    dst = os.path.join(WORK, "pad.wav")
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for f in chord_files:
        cmd += ["-i", f]
    # A soft high shimmer: the root notes two octaves up, very quiet.
    cmd += ["-f", "lavfi", "-i",
            "sine=frequency=440:sample_rate=44100"]
    cmd += ["-f", "lavfi", "-i",
            "anoisesrc=color=pink:sample_rate=44100:amplitude=0.5"]
    n = len(chord_files)
    filters = []
    cur = "[0:a]"
    for i in range(1, n):
        out = "[x%d]" % i
        filters.append("%s[%d:a]acrossfade=d=%.1f%s"
                       % (cur, i, CROSSFADE, out))
        cur = out
    filters.append("%satrim=0:%d,asetpts=N/SR/TB[bed]" % (cur, TOTAL_SECONDS))
    filters.append("[%d:a]atrim=0:%d,volume=0.012,tremolo=f=0.13:d=0.6[shimmer]"
                   % (n, TOTAL_SECONDS))
    filters.append("[%d:a]atrim=0:%d,lowpass=f=420,volume=0.006[air]"
                   % (n + 1, TOTAL_SECONDS))
    filters.append("[bed][shimmer][air]amix=inputs=3:normalize=0,"
                   "afade=t=in:st=0:d=1.5,afade=t=out:st=%d:d=3,"
                   "alimiter=limit=0.9[aout]" % (TOTAL_SECONDS - 3))
    cmd += ["-filter_complex", ";".join(filters),
            "-map", "[aout]", "-t", str(TOTAL_SECONDS), dst]
    run(cmd)
    return dst


def main():
    os.makedirs(WORK, exist_ok=True)
    clips = [scene_clip(i) for i in range(SCENES)]
    listfile = os.path.join(WORK, "clips.txt")
    with open(listfile, "w") as fh:
        for c in clips:
            fh.write("file '%s'\n" % c)
    silent = os.path.join(WORK, "silent.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0",
         "-i", listfile, "-c", "copy", silent])
    pad = soundtrack([chord_mix(i, ch) for i, ch in enumerate(CHORDS)])
    run(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", pad,
         "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
         "-shortest", OUT])
    verify(OUT)
    print(OUT)
    return 0


def verify(path):
    """Fail loudly if the result breaks the contest's video rules."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,codec_name,width,height",
         "-show_entries", "format=duration",
         "-of", "json", path],
        check=True, capture_output=True, text=True)
    import json
    info = json.loads(probe.stdout)
    kinds = {(s["codec_type"], s["codec_name"]) for s in info["streams"]}
    assert ("video", "h264") in kinds, kinds
    assert any(t == "audio" for t, _ in kinds), kinds
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert video["height"] > video["width"], video
    duration = float(info["format"]["duration"])
    assert 30 <= duration <= 90, duration
    assert os.path.getsize(path) <= 100 * 1024 * 1024
    print("verified: %.1fs, %dx%d, %.1f MiB"
          % (duration, video["width"], video["height"],
             os.path.getsize(path) / 1048576.0))


if __name__ == "__main__":
    sys.exit(main())
