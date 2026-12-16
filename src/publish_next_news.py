from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse

import feedparser
import requests
from PIL import Image
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "config" / "sources.json"
STATE = ROOT / "data" / "posted_news.json"
OUT = ROOT / "output"
TZ = ZoneInfo("Asia/Dhaka")
GRAPH_VERSION = "v27.0"
MAX_AGE_HOURS = 30
BANGLA = re.compile(r"[\u0980-\u09FF]")
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp")


def entry_date(entry):
    for field in ("published", "updated", "created"):
        value = entry.get(field)
        if value:
            try:
                dt = parsedate_to_datetime(value)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc)
            except (TypeError, ValueError, OverflowError):
                pass
    return None


def image_candidates(entry):
    urls = []
    for item in entry.get("media_content", []) or []:
        if item.get("url"):
            urls.append(item["url"])
    for item in entry.get("media_thumbnail", []) or []:
        if item.get("url"):
            urls.append(item["url"])
    for item in entry.get("links", []) or []:
        if item.get("rel") == "enclosure" and item.get("type", "").startswith("image/"):
            urls.append(item.get("href", ""))
    for item in entry.get("content", []) or []:
        html = item.get("value", "")
        urls.extend(re.findall(r"<img[^>]+src=['\"]([^'\"]+)", html, flags=re.I))
    summary = entry.get("summary", "") or ""
    urls.extend(re.findall(r"<img[^>]+src=['\"]([^'\"]+)", summary, flags=re.I))
    clean, seen = [], set()
    for url in urls:
        if url.startswith("http") and url not in seen:
            seen.add(url)
            clean.append(url)
    return clean


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"posted_ids": [], "daily_categories": {}}


def bengali_digits(value):
    return str(value).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def download_photo(url, destination):
    headers = {"User-Agent": "VoxBDNewsBot/1.0 (news-card publisher)"}
    response = requests.get(url, headers=headers, timeout=30, stream=True)
    response.raise_for_status()
    content_type = response.headers.get("Content-Type", "").lower()
    if not content_type.startswith("image/"):
        raise ValueError("RSS image URL did not return an image.")
    with destination.open("wb") as f:
        for chunk in response.iter_content(1024 * 64):
            if chunk:
                f.write(chunk)
    with Image.open(destination) as im:
        im.verify()
    with Image.open(destination) as im:
        if im.width < 500 or im.height < 300:
            raise ValueError("Image is too small for a news card.")
        # Normalize every RSS image to a real JPEG because the renderer embeds
        # the file according to its .jpg extension.
        normalized = im.convert("RGB")
        normalized.save(destination, format="JPEG", quality=92, optimize=True)


def main():
    page_id = os.environ.get("META_PAGE_ID", "").strip()
    token = os.environ.get("META_PAGE_ACCESS_TOKEN", "").strip()
    if not page_id or not token:
        raise RuntimeError("Missing META_PAGE_ID or META_PAGE_ACCESS_TOKEN GitHub secrets.")

    # Verify the Page token belongs to the configured Page before any publishing.
    identity_response = requests.get(
        f"https://graph.facebook.com/{GRAPH_VERSION}/me",
        params={"fields": "id,name", "access_token": token},
        timeout=30,
    )
    if not identity_response.ok:
        raise RuntimeError(
            f"Facebook token identity check failed ({identity_response.status_code}): "
            f"{identity_response.text[:1000]}"
        )
    token_identity = identity_response.json()
    token_page_id = str(token_identity.get("id", "")).strip()
    if token_page_id != page_id:
        raise RuntimeError(
            "Facebook Page ID mismatch. META_PAGE_ID does not match the Page "
            f"identified by META_PAGE_ACCESS_TOKEN. Configured Page ID: {page_id}; "
            f"token Page ID: {token_page_id or 'not returned'}. No post was published."
        )
    print(f"Facebook Page token verified for Page ID {page_id} ({token_identity.get('name', 'Page')}).")
    config = json.loads(SOURCES.read_text(encoding="utf-8"))
    state = load_state()
    posted = set(state.get("posted_ids", []))
    now = datetime.now(timezone.utc)
    candidates = []

    for source in config.get("sources", []):
        if not source.get("enabled", True):
            continue
        try:
            parsed = feedparser.parse(source["feed_url"])
        except Exception as exc:
            print(f"[WARN] {source.get('name')}: {exc}")
            continue
        for entry in parsed.entries:
            title = " ".join((entry.get("title") or "").split())
            url = (entry.get("link") or "").strip()
            published = entry_date(entry)
            if not title or not url or not published or not BANGLA.search(title):
                continue
            age = (now - published).total_seconds() / 3600
            if age < -1 or age > MAX_AGE_HOURS:
                continue
            canonical = url.split("#", 1)[0].split("?", 1)[0].rstrip("/")
            item_id = hashlib.sha256(canonical.encode()).hexdigest()
            if item_id in posted:
                continue
            images = image_candidates(entry)
            if not images:
                continue
            candidates.append({
                "id": item_id, "title": title, "url": url,
                "published": published, "images": images,
                "source": source.get("name", "News source"),
                "category": source.get("category", "দেশ-বিদেশ"),
            })

    if not candidates:
        print("No new Bengali RSS story with an attached image. Nothing was published.")
        return

    today = datetime.now(TZ).date().isoformat()
    daily = state.setdefault("daily_categories", {})
    counts = daily.setdefault(today, {})
    # Prefer the least-used category today, then the newest story.
    candidates.sort(key=lambda x: (counts.get(x["category"], 0), -x["published"].timestamp()))

    OUT.mkdir(exist_ok=True)
    photo_path = OUT / "source-news-photo.jpg"
    card_path = OUT / "voxbd-news-card.png"
    local_now = datetime.now(TZ)
    date_text = bengali_digits(local_now.strftime("%d-%m-%Y"))
    import subprocess

    selected = None
    last_errors = []
    # If a story has no image, or every image URL is broken/unusable,
    # immediately try the next news story. Never wait for an AI image.
    for candidate in candidates:
        usable_photo = False
        for image_url in candidate["images"]:
            try:
                download_photo(image_url, photo_path)
                usable_photo = True
                break
            except Exception as exc:
                last_errors.append(f'{candidate["title"]}: image unavailable ({exc})')
                photo_path.unlink(missing_ok=True)
        if not usable_photo:
            print(f'[SKIP] No usable photo for: {candidate["title"]}')
            continue

        try:
            subprocess.run([
                sys.executable, str(ROOT / "src" / "render_card.py"),
                "--template", "template_1",
                "--headline", candidate["title"],
                "--date", date_text,
                "--photo", str(photo_path),
                "--output", str(card_path),
            ], check=True, timeout=120)
            with Image.open(card_path) as card:
                if card.size != (1080, 1350):
                    raise RuntimeError(f"Unexpected card dimensions: {card.size}")
            selected = candidate
            break
        except Exception as exc:
            last_errors.append(f'{candidate["title"]}: card render failed ({exc})')
            card_path.unlink(missing_ok=True)
            print(f'[SKIP] Could not render card for: {candidate["title"]}; trying next story.')

    if selected is None:
        print("No candidate had a usable photo and renderable card. No post was published.")
        for error in last_errors[-10:]:
            print(f"[WARN] {error}")
        return

    # Publish the card as one native Page photo post.
    # A single /photos request with published=true and message avoids the
    # separate unpublished-photo + /feed attachment flow.
    photos_endpoint = f"https://graph.facebook.com/{GRAPH_VERSION}/{page_id}/photos"
    with card_path.open("rb") as photo:
        publish_response = requests.post(
            photos_endpoint,
            data={
                "published": "true",
                "caption": selected["title"],
                "access_token": token,
            },
            files={"source": ("voxbd-news-card.png", photo, "image/png")},
            timeout=90,
        )
    if not publish_response.ok:
        raise RuntimeError(
            f"Facebook Page photo post failed ({publish_response.status_code}): "
            f"{publish_response.text[:1000]}"
        )
    publish_result = publish_response.json()
    photo_id = publish_result.get("id")
    post_id = publish_result.get("post_id")
    if not photo_id:
        raise RuntimeError(
            "Facebook Page photo publishing response did not include a photo ID: "
            f"{publish_result}"
        )

    # Record the story as used immediately after Facebook confirms publication.
    # This prevents duplicate publishing if post read-back is unavailable.
    posted.add(selected["id"])
    state["posted_ids"] = list(posted)[-1000:]
    counts[selected["category"]] = counts.get(selected["category"], 0) + 1
    for old_day in sorted(daily)[:-8]:
        daily.pop(old_day, None)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    if not post_id:
        raise RuntimeError(
            "Facebook accepted the Page photo upload but did not return post_id, "
            "so the Timeline post could not be verified. "
            f"Photo ID: {photo_id}; response: {publish_result}"
        )

    # Verify the native Page post returned by the /photos publishing endpoint.
    verify_response = requests.get(
        f"https://graph.facebook.com/{GRAPH_VERSION}/{post_id}",
        params={
            "fields": "id,is_published,is_hidden,from,permalink_url",
            "access_token": token,
        },
        timeout=30,
    )
    if not verify_response.ok:
        raise RuntimeError(
            f"Facebook Page post read-back failed ({verify_response.status_code}): "
            f"{verify_response.text[:1000]}"
        )
    post_status = verify_response.json()
    actual_page_id = str((post_status.get("from") or {}).get("id") or "")
    expected_page_id = str(page_id)
    if not actual_page_id or actual_page_id != expected_page_id:
        raise RuntimeError(
            "Facebook post publisher Page ID mismatch: "
            f"expected Page ID {expected_page_id}, got {actual_page_id or 'missing'}. "
            "The post was not verified as belonging to the configured Voxbd Page."
        )
    if post_status.get("is_published") is False or post_status.get("is_hidden") is True:
        raise RuntimeError(f"Facebook created a post that is unpublished or hidden: {post_status}")
    if not post_status.get("permalink_url"):
        raise RuntimeError(
            "Facebook returned the post but did not provide a permalink URL; "
            f"read-back result: {post_status}"
        )

    print(json.dumps({
        "status": "published",
        "photo_id": photo_id,
        "page_post_id": post_id,
        "permalink_url": post_status["permalink_url"],
        "facebook_post_verification": post_status,
        "headline": selected["title"],
        "source": selected["source"],
        "category": selected["category"],
        "published_at": selected["published"].isoformat(),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
