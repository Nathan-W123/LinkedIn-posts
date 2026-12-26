"""Frames + words + sound -> films.  python3 video/assemble.py FRAMES_DIR MIX.mp3 OUT_DIR
Writes reel.mp4 (1080x1920), reel_4x5.mp4 (1080x1350) and preview.mp4 (360x640, under 4 MB).
Add --words audio/beats-jam.json for the second-voice cut (reel_jam.mp4 ...).
python3 video/assemble.py --draft FRAMES_DIR MIX.mp3 OUT.mp4   small film from every 2nd or 3rd frame"""
import os
import subprocess
import sys
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import text  # noqa: E402
from shots import FPS, FRAMES  # noqa: E402


def sound(mix):
    """ffmpeg input for the soundtrack; "none" gives silence."""
    return ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"] if mix == "none" else ["-i", mix]


def main(src, mix, out, tag=""):
    os.makedirs(out, exist_ok=True)
    missing = [f for f in range(FRAMES) if not os.path.exists(f"{src}/{f:04d}.png")]
    if missing:
        sys.exit(f"{len(missing)} frames missing, first {missing[:5]}")
    aac = ["-c:a", "aac", "-b:a", "256k"]
    x264 = ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart"]
    length = ["-t", f"{FRAMES / FPS:.3f}"]
    for name, h, wide in ((f"reel{tag}", 1920, False), (f"reel_4x5{tag}", 1350, True)):
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"1080x{h}", "-r", str(FPS), "-i", "-",
                              *sound(mix), "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-map", "0:v", "-map", "1:a", *x264, *aac, *length,
                              f"{out}/{name}.mp4"], stdin=subprocess.PIPE)
        for f in range(FRAMES):
            p.stdin.write(text.draw(Image.open(f"{src}/{f:04d}.png"), f, wide).tobytes())
        p.stdin.close()
        if p.wait():
            sys.exit("ffmpeg failed")
    run = lambda *a: subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{out}/reel{tag}.mp4", *a], check=True)
    run("-vf", "scale=360:640:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-b:v", "330k", "-maxrate", "420k", "-bufsize", "840k",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", f"{out}/preview{tag}.mp4")
    for n in ("reel", "reel_4x5", "preview"):
        print(n, f"{os.path.getsize(f'{out}/{n}{tag}.mp4') / 1e6:.1f} MB")


def draft(src, mix, path):
    """Small film from a partial render: each missing frame repeats the last one there is. Words and sound are exact."""
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "360x640", "-r", str(FPS), "-i", "-",
                          "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-b:v", "370k", "-maxrate", "480k",
                          "-bufsize", "960k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-t", f"{FRAMES / FPS:.3f}",
                          "-movflags", "+faststart", path], stdin=subprocess.PIPE)
    im = None
    for f in range(FRAMES):
        if os.path.exists(f"{src}/{f:04d}.png"):
            im = Image.open(f"{src}/{f:04d}.png")
        p.stdin.write(text.draw(im, f).resize((360, 640), Image.LANCZOS).tobytes())
    p.stdin.close()
    if p.wait():
        sys.exit("ffmpeg failed")
    print(path, f"{os.path.getsize(path) / 1e6:.2f} MB")


if __name__ == "__main__":
    tag = ""
    if "--words" in sys.argv:                      # second-voice cut: same frames, other captions, files end in _jam
        i = sys.argv.index("--words")
        text.use(sys.argv[i + 1])
        tag = "_jam"
        del sys.argv[i:i + 2]
    if sys.argv[1] == "--draft":
        draft(*sys.argv[2:5])
    else:
        main(*sys.argv[1:4], tag)
