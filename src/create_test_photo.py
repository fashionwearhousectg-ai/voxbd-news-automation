"""Create a synthetic photo for safe renderer tests; never used for publication."""
from pathlib import Path
from PIL import Image, ImageDraw

out = Path("output/test-photo.jpg")
out.parent.mkdir(parents=True, exist_ok=True)
im = Image.new("RGB", (1600, 1000))
px = im.load()
for y in range(im.height):
    for x in range(im.width):
        px[x, y] = (int(30 + 80*x/im.width), int(80 + 90*y/im.height), int(150 + 70*(1-x/im.width)))
draw = ImageDraw.Draw(im)
draw.ellipse((980, 90, 1450, 560), fill=(235, 190, 90))
draw.rectangle((0, 700, 1600, 1000), fill=(35, 90, 70))
draw.text((70, 70), "VOXBD TEMPLATE TEST IMAGE", fill="white")
im.save(out, quality=90)
print(f"Created synthetic test photo: {out}")
