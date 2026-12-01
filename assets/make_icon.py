"""Generate assets/locutor.ico (one bold waveform, legible at 16 px)."""
from pathlib import Path

from PIL import Image, ImageDraw

PAPER = (244, 235, 221, 255)
INK = (36, 31, 28, 255)
TEAL = (31, 111, 107, 255)
RUST = (166, 61, 42, 255)

size = 256
img = Image.new("RGBA", (size, size), PAPER)
d = ImageDraw.Draw(img)
border = 14
d.rectangle([border // 2, border // 2, size - border // 2 - 1, size - border // 2 - 1],
            outline=INK, width=border)

heights = [0.30, 0.46, 0.62, 0.46, 0.30]
colors = [TEAL, INK, RUST, INK, TEAL]
bar_w = 26
gap = 14
total = len(heights) * bar_w + (len(heights) - 1) * gap
x = (size - total) // 2
baseline = int(size * 0.73)
for ratio, color in zip(heights, colors):
    h = int(size * ratio)
    d.rectangle([x, baseline - h, x + bar_w - 1, baseline], fill=color)
    x += bar_w + gap

out = Path(__file__).parent / "locutor.ico"
img.save(out, sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)])
print(f"wrote {out} ({out.stat().st_size} bytes)")
img.resize((256, 256)).save(Path(__file__).parent / "locutor-256.png")
