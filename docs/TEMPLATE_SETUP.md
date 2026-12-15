# VoxBD News card template setup

## Current state

The two original Illustrator files and their two JPG previews are stored in
`assets/templates/`. The JPG named `Voxbd news Ads 1-02.jpg` is the preview
for the second design, as confirmed by the project owner.

GitHub Actions cannot run Adobe Illustrator. The original `.ai` files remain
the editable masters; the cloud renderer uses SVG exports.

## Prepare each SVG in Illustrator

For each AI master:

1. Open the AI file in Adobe Illustrator.
2. Keep the logo, background, brand elements and fixed decorations unchanged.
3. Identify the existing photo frame and make sure it can be replaced by an SVG
   image element. Give that image element the exact ID `VOXBD_PHOTO`.
4. Give the headline text object the exact ID `VOXBD_HEADLINE`.
5. Give the date/time text object the exact ID `VOXBD_DATE`.
6. Keep these three objects editable and keep their visual styling.
7. Export the complete artboard as SVG into `assets/templates/renderable/`:
   - first design: `template-1.svg`
   - second design: `template-2.svg`

Do not convert the dynamic headline/date text to outlines. Static logo and
decorative artwork may remain outlined. Ensure the photo placeholder is an
SVG `image` element, not merely a rasterized preview.

## Render test (after SVGs are added)

Install dependencies and run:

```bash
pip install -r requirements.txt
python src/render_card.py --template template_1 --headline "পরীক্ষামূলক শিরোনাম" --date "১৫ ডিসেম্বর ২০২৬" --photo path/to/authorized-photo.jpg --output output/template-1-test.png
```

The renderer fails closed if an SVG or required element is missing. It only
creates a local preview; it does not publish to Facebook.

## Publishing safety

Publishing remains disabled. A card may only move to the publishing stage
after the news facts are verified, the photo's usage rights are confirmed,
the rendered output is visually checked, and Meta Page credentials and
permissions are configured securely.
