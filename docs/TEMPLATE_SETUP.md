# VoxBD News card template setup

## Template 1 — prepared from the supplied SVG

The prepared render file is `assets/templates/renderable/template-1.svg`.
It was generated from the original `assets/templates/Voxbd news Ads 1.svg`
without changing the original SVG or AI master.

Verified from the supplied SVG structure:
- Photo area: the white rectangle at x=0, y=0, width=1080, height=770.29.
- The white rectangle has been replaced in the prepared copy by an SVG image element with ID `VOXBD_PHOTO`.
- The original `VOXBD_PHOTO` placeholder label has been removed from the prepared copy.
- Headline and date text elements have IDs `VOXBD_HEADLINE` and `VOXBD_DATE`.
- The image element uses centered `xMidYMid slice` cropping (cover behavior).
- Existing artwork, decorative elements, logo paths, and the original master files are retained.

## Template 1 render test

A manual GitHub Actions workflow named **Validate VoxBD Template 1 (no publishing)**
creates a synthetic test photo, renders a Bengali test headline/date, verifies
the PNG is 1080×1350, and uploads a preview artifact. It does not post to Facebook.

Run it from GitHub:
1. Open the repository's **Actions** tab.
2. Select **Validate VoxBD Template 1 (no publishing)**.
3. Click **Run workflow**.
4. Open the completed run and download the `voxbd-template-1-render-test` artifact.

## Template 2

Template 2 has not been inspected or prepared yet. Do not assume its photo
coordinates or object IDs match template 1. It remains disabled for rendering
until its own SVG geometry and dynamic text elements are validated.

## Publishing safety

Publishing remains disabled. A card may only move to the publishing stage after
the news facts are verified, the photo's usage rights are confirmed, the
rendered output is visually checked, and Meta Page credentials and permissions
are configured securely.
