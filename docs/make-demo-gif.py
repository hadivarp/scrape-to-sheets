#!/usr/bin/env python3
"""Record a real run of the scraper and render it as an animated GIF.

    python3 docs/make-demo-gif.py

It runs the scraper for real, keeps each output line with the moment it appeared, draws one
frame per line with ImageMagick, and assembles them with the same pauses the run had. Nothing
is staged: what the GIF shows is what the command printed.
"""
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "demo.gif"
W, H = 920, 300
BG, INK, DIM, ACCENT = "#1c1c1c", "#f1f1ef", "#949494", "#8fa68e"
def pick_font():
    """A real monospace face, by name as ImageMagick lists it. The default fallback on macOS
    renders as an oblique serif, which makes a terminal recording look like a quotation."""
    try:
        listed = subprocess.run(["magick", "-list", "font"], capture_output=True, text=True).stdout
    except Exception:
        return "Courier"
    names = re.findall(r"Font:\s*(\S+)", listed)
    for want in (".SF-NS-Mono", "Menlo-Regular", "Menlo", "DejaVu-Sans-Mono-Book",
                 "DejaVu-Sans-Mono", "Courier"):
        if want in names:
            return want
    return names[0] if names else "Courier"


FONT = pick_font()

PROMPT = "$ python3 src/scrape.py configs/books.json --check-robots"


def run():
    """Run the scraper, returning (line, seconds_since_start) pairs."""
    t0 = time.time()
    proc = subprocess.Popen(
        [sys.executable, "src/scrape.py", "configs/books.json", "--check-robots", "--max-pages", "3"],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
    )
    lines = []
    for line in proc.stdout:
        lines.append((line.rstrip("\n"), time.time() - t0))
    proc.wait()
    return lines


def draw(frame_lines, path):
    """One frame: the prompt, then the lines printed so far."""
    args = ["magick", "-size", f"{W}x{H}", f"xc:{BG}", "-font", FONT, "-pointsize", "17"]
    y = 38
    args += ["-fill", ACCENT, "-annotate", f"+28+{y}", PROMPT]
    y += 34
    for text in frame_lines:
        colour = INK
        if text.startswith("["):
            colour = DIM
        elif text.startswith("wrote"):
            colour = ACCENT
        args += ["-fill", colour, "-annotate", f"+28+{y}", text]
        y += 26
        if y > H - 20:
            break
    args.append(str(path))
    subprocess.run(args, check=True)


def main():
    if not shutil.which("magick"):
        sys.exit("ImageMagick (magick) is required to render the GIF")

    print("running the scraper for real…")
    lines = run()
    if not lines:
        sys.exit("the scraper printed nothing")

    frames_dir = ROOT / "docs" / "_frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True)

    # one frame per printed line, held for the gap until the next line appeared
    specs = []
    for i, (_, t) in enumerate(lines):
        nxt = lines[i + 1][1] if i + 1 < len(lines) else t + 2.2
        hold = max(0.35, min(2.2, nxt - t))
        path = frames_dir / f"f{i:03d}.png"
        draw([l for l, _ in lines[: i + 1]], path)
        specs.append((path, hold))

    cmd = ["magick", "-loop", "0"]
    for path, hold in specs:
        cmd += ["-delay", str(int(hold * 100)), str(path)]
    cmd += ["-layers", "Optimize", str(OUT)]
    subprocess.run(cmd, check=True)
    shutil.rmtree(frames_dir)
    print(f"wrote {OUT}  ({OUT.stat().st_size // 1024} KB, {len(specs)} frames)")


if __name__ == "__main__":
    main()
