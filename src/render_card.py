"""Render VoxBD news cards from editable SVG templates.

This renderer is intentionally fail-closed: it only renders SVG templates that
contain the required named elements. It never edits the original AI files and
does not publish anything to Facebook.
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

import cairosvg

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "templates.json"


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def find_by_id(root: ET.Element, element_id: str) -> ET.Element | None:
    for element in root.iter():
        if element.attrib.get("id") == element_id:
            return element
    return None


def replace_text(element: ET.Element, value: str, *, centered: bool = False) -> None:
    # Keep SVG styling while wrapping Bengali headlines into readable lines.
    for child in list(element):
        element.remove(child)
    element.text = None
    if not centered:
        element.text = value
        return

    words = value.split()
    lines: list[str] = []
    current = ""
    max_chars = 20
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and len(candidate) > max_chars:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)

    # Very long headlines get a smaller font rather than being merged into
    # two over-wide lines that can be clipped by the card edges.
    if len(lines) > 6:
        max_chars = 24
        lines = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if current and len(candidate) > max_chars:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)

    line_count = len(lines)
    font_size = 58 if line_count <= 3 else 50 if line_count == 4 else 44 if line_count == 5 else 40
    line_height = round(font_size * 1.25)
    element.set("style", f"font-size:{font_size}px")
    first_y = -((line_count - 1) * line_height) / 2
    for index, line in enumerate(lines):
        span = ET.SubElement(element, "{http://www.w3.org/2000/svg}tspan")
        span.set("x", "0")
        span.set("y", f"{first_y + index * line_height:.1f}")
        span.text = line

def embed_photo(element: ET.Element, photo_path: Path) -> None:
    if local_name(element.tag) != "image":
        raise ValueError("VOXBD_PHOTO must identify an SVG image element, not text or a shape.")
    mime = mimetypes.guess_type(photo_path.name)[0] or "image/jpeg"
    encoded = base64.b64encode(photo_path.read_bytes()).decode("ascii")
    uri = f"data:{mime};base64,{encoded}"
    # Keep the template's fixed photo-frame geometry and crop the photo to fill it.
    # xMidYMid slice is equivalent to a centered cover crop.
    element.set("preserveAspectRatio", "xMidYMid slice")
    element.set("href", uri)
    element.set("{http://www.w3.org/1999/xlink}href", uri)


def safe_filename(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-")
    return value[:60] or "news-card"


def render(template_key: str, headline: str, date_text: str,
           photo_path: Path, output_path: Path) -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    if template_key not in config["templates"]:
        raise ValueError(f"Unknown template: {template_key}")

    template = ROOT / config["templates"][template_key]["svg"]
    if not template.is_file():
        raise FileNotFoundError(
            f"SVG template is not ready: {template}. Export the AI artboard "
            "to SVG and add the required element IDs first."
        )
    if not photo_path.is_file():
        raise FileNotFoundError(f"Photo not found: {photo_path}")

    tree = ET.parse(template)
    root = tree.getroot()
    required = {
        "photo": "VOXBD_PHOTO",
        "headline": "VOXBD_HEADLINE",
        "date": "VOXBD_DATE",
    }
    elements = {key: find_by_id(root, element_id)
                for key, element_id in required.items()}
    missing = [required[key] for key, value in elements.items() if value is None]
    if missing:
        raise ValueError("Template is missing required SVG IDs: " + ", ".join(missing))

    embed_photo(elements["photo"], photo_path)
    replace_text(elements["headline"], headline, centered=True)
    replace_text(elements["date"], date_text)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    svg_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)

    # CairoSVG's basic text renderer does not perform full complex-script
    # shaping. Bengali conjuncts/vowel signs can therefore appear as boxes.
    # Prefer Inkscape (Pango/HarfBuzz shaping) for Bengali text rendering.
    inkscape = shutil.which("inkscape")
    if inkscape:
        with tempfile.NamedTemporaryFile(suffix=".svg", delete=False) as tmp:
            tmp.write(svg_bytes)
            temp_svg = Path(tmp.name)
        try:
            subprocess.run(
                [inkscape, str(temp_svg), "--export-filename", str(output_path),
                 "--export-width=1080"],
                check=True,
                capture_output=True,
                text=True,
            )
        finally:
            temp_svg.unlink(missing_ok=True)
    else:
        # Local fallback; install Inkscape for correct Bengali shaping.
        cairosvg.svg2png(bytestring=svg_bytes, write_to=str(output_path), output_width=1080)
    print(f"Rendered preview: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a VoxBD news card (no publishing).")
    parser.add_argument("--template", required=True, choices=["template_1", "template_2"])
    parser.add_argument("--headline", required=True)
    parser.add_argument("--date", required=True)
    parser.add_argument("--photo", required=True, type=Path)
    parser.add_argument("--output", default="output/preview.png")
    args = parser.parse_args()
    output = Path(args.output)
    if not output.is_absolute():
        output = ROOT / output
    render(args.template, args.headline, args.date, args.photo, output)


if __name__ == "__main__":
    main()
