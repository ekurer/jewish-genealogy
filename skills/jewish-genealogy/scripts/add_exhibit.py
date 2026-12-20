"""Store a record image set and its metadata as an exhibit in a family project.

Usage:
    python3 add_exhibit.py [--project DIR] [--move] <exhibit_id> <metadata.json> [image ...]

The images are copied in the given order to <project>/data/exhibits/<id>/image-1.<ext>,
image-2.<ext> and so on. With --move, the source files are deleted after a successful copy.
The script refuses an ID that is already in use.
"""

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
REQUIRED = ("title", "record_date", "people", "citation", "transcription")
LEVELS = {"proven", "probable", "possible", "unresolved", "disproven"}


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description="Store a record as an exhibit in a family project.")
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--move", action="store_true", help="delete the source images after copying")
    parser.add_argument("exhibit_id")
    parser.add_argument("metadata", type=Path)
    parser.add_argument("images", nargs="*", type=Path)
    args = parser.parse_args()

    if not ID.match(args.exhibit_id):
        sys.exit(f"invalid exhibit ID: {args.exhibit_id} (use lowercase letters, digits and hyphens)")
    metadata = json.loads(args.metadata.read_text(encoding="utf-8"))
    missing = [key for key in REQUIRED if not metadata.get(key)]
    if missing:
        sys.exit(f"metadata is missing: {', '.join(missing)}")
    if not isinstance(metadata["transcription"], dict):
        sys.exit("transcription must be an object of part name to text")
    if "status" in metadata and metadata["status"] not in LEVELS:
        sys.exit(f"status must be one of: {', '.join(sorted(LEVELS))}")
    sources = [image.expanduser() for image in args.images]
    absent = [str(image) for image in sources if not image.is_file()]
    if absent:
        sys.exit(f"image not found: {', '.join(absent)}")

    folder = args.project / "data" / "exhibits" / args.exhibit_id
    if folder.exists():
        sys.exit(f"exhibit already exists: {folder}")
    folder.mkdir(parents=True)

    stored = []
    for index, source in enumerate(sources, start=1):
        target = folder / f"image-{index}{source.suffix.lower()}"
        shutil.copy2(source, target)
        stored.append(target)

    metadata["id"] = args.exhibit_id
    metadata["images"] = [path.name for path in stored] or metadata.get("images", [])
    if stored:
        metadata["image_sha256s"] = [sha256(path) for path in stored]
    (folder / "exhibit.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.move:
        for source in sources:
            source.unlink()
    print(f"{args.exhibit_id}: {len(stored)} image(s) stored in {folder}")


if __name__ == "__main__":
    main()
