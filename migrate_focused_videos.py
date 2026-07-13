from __future__ import annotations

import csv
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
CATALOG = DATA_DIR / "focused_video_catalog.csv"

TRACKS = {
    "DSA": ("dsa_resources.csv", "topic_order"),
    "AWS ML": ("aws_ml_track.csv", "lesson_order"),
    "Full Stack": ("fullstack_track.csv", "lesson_order"),
    "Career": ("career_track.csv", "lesson_order"),
}


def read_rows(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader), list(reader.fieldnames or [])


def write_rows(path: Path, rows, fields):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    catalog_rows, _ = read_rows(CATALOG)
    catalog = {(row["track"], row["item_id"]): row for row in catalog_rows}

    for track, (filename, id_column) in TRACKS.items():
        path = DATA_DIR / filename
        rows, fields = read_rows(path)
        if "video_minutes" not in fields:
            fields.insert(fields.index("video_url") + 1, "video_minutes")

        updated = 0
        for row in rows:
            replacement = catalog.get((track, row[id_column]))
            if not replacement:
                continue
            row["video_title"] = replacement["video_title"]
            row["video_url"] = replacement["video_url"]
            row["video_minutes"] = replacement["video_minutes"]
            updated += 1

        write_rows(path, rows, fields)
        print(f"{filename}: updated {updated} videos; existing progress and notes preserved")


if __name__ == "__main__":
    main()
