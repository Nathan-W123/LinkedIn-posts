"""python3 video/assemble.py FRAMES_DIR mix.mp3 OUT_DIR  -> reel.mp4 (1080x1920), reel_4x5.mp4 (1080x1350, y 285-1635), preview.mp4 (360x640, < 4 MB)
Text is drawn on the fly from audio/beats.json, so a wording change needs no re-render."""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from PIL import Image
import text
src, mix, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
N, FPS = text.B["frames"], text.B["fps"]
miss = [i for i in range(N) if not os.path.exists(f"{src}/f{i:04d}.jpg")]
if miss: sys.exit(f"{len(miss)} frames missing, first {miss[0]}")
R = os.path.join(out, "reel.mp4")
A = ["-c:a", "aac", "-b:a", "256k", "-ar", "48000"]
V = ["-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS), "-movflags", "+faststart", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
bt = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS), "-i", "-", "-i", mix, "-t", f"{N / FPS:.4f}", "-map", "0:v", "-map", "1:a", "-vf", bt] + V + A + [R], stdin=subprocess.PIPE)
for i in range(N): p.stdin.write(text.overlay(Image.open(f"{src}/f{i:04d}.jpg"), i).tobytes())
p.stdin.close()
if p.wait(): sys.exit("ffmpeg failed")
subprocess.check_call(["ffmpeg", "-y", "-v", "error", "-i", R, "-vf", "crop=1080:1350:0:285"] + V + ["-c:a", "copy", os.path.join(out, "reel_4x5.mp4")])
P = os.path.join(out, "preview.mp4")
for kb in (400, 340, 280):
    subprocess.check_call(["ffmpeg", "-y", "-v", "error", "-i", R, "-vf", "scale=360:640:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-b:v", f"{kb}k", "-maxrate", f"{kb * 2}k", "-bufsize", f"{kb * 4}k", "-pix_fmt", "yuv420p", "-af", "volume=-0.7dB", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", P])
    if os.path.getsize(P) < 4e6: break
for f in (R, os.path.join(out, "reel_4x5.mp4"), P): print(f, round(os.path.getsize(f) / 1e6, 2), "MB")
