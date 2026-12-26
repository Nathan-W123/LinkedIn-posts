"""Frames + words + sound -> films.  python3 video/assemble.py FRAMES_DIR MIX.mp3 OUT_DIR
Writes reel.mp4 (1080x1920), reel_4x5.mp4 (1080x1350, rows 285-1635) and preview.mp4 (360x640, under 4 MB)."""
import os
import subprocess
import sys
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import text  # noqa: E402
from shots import FPS, FRAMES  # noqa: E402


def main(src, mix, out):
    os.makedirs(out, exist_ok=True)
    missing = [f for f in range(FRAMES) if not os.path.exists(f"{src}/{f:04d}.png")]
    if missing:
        sys.exit(f"{len(missing)} frames missing, first {missing[:5]}")
    aac = ["-c:a", "aac", "-b:a", "256k"]
    x264 = ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart"]
    length = ["-t", f"{FRAMES / FPS:.3f}"]
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS), "-i", "-",
                          "-i", mix, "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-map", "0:v", "-map", "1:a", *x264, *aac, *length,
                          f"{out}/reel.mp4"], stdin=subprocess.PIPE)
    for f in range(FRAMES):
        p.stdin.write(text.draw(Image.open(f"{src}/{f:04d}.png"), f).tobytes())
    p.stdin.close()
    if p.wait():
        sys.exit("ffmpeg failed")
    run = lambda *a: subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{out}/reel.mp4", *a], check=True)
    run("-vf", "crop=1080:1350:0:285", *x264, "-c:a", "copy", f"{out}/reel_4x5.mp4")
    run("-vf", "scale=360:640:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-b:v", "330k", "-maxrate", "420k", "-bufsize", "840k",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", f"{out}/preview.mp4")
    for n in ("reel", "reel_4x5", "preview"):
        print(n, f"{os.path.getsize(f'{out}/{n}.mp4') / 1e6:.1f} MB")


if __name__ == "__main__":
    main(*sys.argv[1:4])
