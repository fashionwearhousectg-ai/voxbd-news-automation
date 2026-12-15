from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import feedparser

ROOT = Path(__file__).resolve().parents[1]
SOURCE_FILE = ROOT / "config" / "sources.json"
OUTPUT_FILE = ROOT / "data" / "news_queue.json"
MAX_AGE_HOURS = 36


def parse_entry_date(entry):
    for field in ("published", "updated", "created"):
        value = entry.get(field)
        if not value:
            continue
        try:
            dt = parsedate_to_datetime(value)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except (TypeError, ValueError, OverflowError):
            continue
    return None


def main():
    config = json.loads(SOURCE_FILE.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    collected = []
    seen_urls = set()

    for source in config.get("sources", []):
        if not source.get("enabled"):
            continue
        parsed = feedparser.parse(source["feed_url"])
        if parsed.bozo and not parsed.entries:
            print(f"[WARN] Feed unavailable: {source['name']}: {parsed.bozo_exception}")
            continue

        for entry in parsed.entries:
            title = " ".join((entry.get("title") or "").split())
            url = (entry.get("link") or "").strip()
            published = parse_entry_date(entry)
            if not title or not url or not published:
                continue

            age_hours = (now - published).total_seconds() / 3600
            if age_hours < -1 or age_hours > MAX_AGE_HOURS:
                continue

            canonical_url = url.split("#", 1)[0].split("?", 1)[0].rstrip("/")
            if canonical_url in seen_urls:
                continue
            seen_urls.add(canonical_url)

            item_id = hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()
            collected.append({
                "id": item_id,
                "source": source["name"],
                "original_headline": title,
                "source_url": url,
                "published_at_utc": published.isoformat(),
                "collected_at_utc": now.isoformat(),
                "editorial_status": "needs_verification",
                "image_status": "not_checked",
                "publishing_status": "not_published"
            })

    collected.sort(key=lambda item: item["published_at_utc"], reverse=True)
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(json.dumps(collected, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Collected {len(collected)} recent unique RSS items.")
    print("Dry run only: no AI rewriting, image downloading, or Facebook publishing.")


if __name__ == "__main__":
    main()
