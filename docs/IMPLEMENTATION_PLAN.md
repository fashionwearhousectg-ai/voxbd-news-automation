# VoxBD News Automation — Implementation Plan

## Phase 1 — RSS intake (current)
- Collect RSS metadata from configured publishers.
- Skip entries without publication timestamps.
- Keep recent items and deduplicate by URL.
- Upload a review queue artifact.
- No Facebook publishing.

## Phase 2 — Editorial verification
- Treat feeds as story leads, not proof.
- Verify important claims against independent sources.
- Require corroboration for disputed or high-impact claims.
- Preserve original source URL and timestamps.
- Fail closed when facts cannot be verified.

## Phase 3 — Image sourcing
- Use only images owned by VoxBD, licensed, public-domain, or explicitly authorized.
- Verify image-story match, credit, and reuse permission.
- Do not scrape publisher photos by default.
- If no suitable authorized image exists, do not publish a card.

## Phase 4 — Photo-card renderer
- Obtain an editable blank template or layered source file from VoxBD.
- Preserve logo, layout, colors, typography, and brand elements.
- Render only verified stories with authorized images.

## Phase 5 — Facebook Page publishing
- Use Meta Graph API and a Page access token stored in GitHub Actions Secrets.
- Verify the exact Page and required permissions.
- Test with a controlled test Page/draft workflow first.
- Add rate limits, retries, logs, and duplicate-post protection.
- Keep publishing disabled until all checks pass.

## Free-tier limitations
GitHub Actions and free inference services have quotas. If a feed, model, or
verification step fails, the system must not invent facts or publish unverified content.
