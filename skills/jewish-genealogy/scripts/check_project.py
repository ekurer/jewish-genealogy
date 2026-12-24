"""Check a family project against the data format in ../format.

Usage:
    python3 check_project.py <project>

Checks collection.json, people.json and every data/exhibits/<id>/exhibit.json, and the links
between them. A person's document can also be a key of supplement.json, if that file exists. Prints one line per problem and exits with status 1 if it finds any.
"""

import json
import re
import sys
from pathlib import Path

ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LEVELS = {"proven", "probable", "possible", "unresolved", "disproven"}
ROLES = {"father", "mother", "spouse", "child", "sibling", "fatherInLaw", "sonInLaw", "nephew"}
EXHIBIT_KEYS = ("title", "record_date", "people", "citation", "transcription")


def load(path, problems):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        problems.append(f"{path}: missing")
    except json.JSONDecodeError as error:
        problems.append(f"{path}: invalid JSON ({error})")
    return None


def check_exhibits(root, problems):
    found = set()
    for path in sorted((root / "data" / "exhibits").glob("*/exhibit.json")):
        exhibit = load(path, problems)
        if exhibit is None:
            continue
        key = path.parent.name
        found.add(key)
        where = f"exhibit {key}"
        if exhibit.get("id") != key:
            problems.append(f"{where}: id does not match its folder name")
        for field in EXHIBIT_KEYS:
            if not exhibit.get(field):
                problems.append(f"{where}: missing {field}")
        if "transcription" in exhibit and not isinstance(exhibit["transcription"], dict):
            problems.append(f"{where}: transcription is not an object")
        if exhibit.get("status") and exhibit["status"] not in LEVELS:
            problems.append(f"{where}: unknown status {exhibit['status']}")
        for image in exhibit.get("images", []):
            if not (path.parent / image).is_file():
                problems.append(f"{where}: image file {image} is missing")
    return found


def check_people(people, lines, exhibits, problems):
    for key, person in people.items():
        where = f"person {key}"
        if not ID.match(key):
            problems.append(f"{where}: invalid ID")
        if not person.get("name"):
            problems.append(f"{where}: missing name")
        if person.get("line") not in lines:
            problems.append(f"{where}: line {person.get('line')!r} is not in collection.json")
        if not isinstance(person.get("living", False), bool):
            problems.append(f"{where}: living must be true or false")
        for document in person.get("documents", []):
            if document not in exhibits:
                problems.append(f"{where}: document {document} has no exhibit")
        for document, level in person.get("documentLevels", {}).items():
            if level not in LEVELS:
                problems.append(f"{where}: unknown level {level} for {document}")
        for link in person.get("family", []):
            if link.get("role") not in ROLES:
                problems.append(f"{where}: unknown family role {link.get('role')!r}")
            if link.get("person") not in people:
                problems.append(f"{where}: relative {link.get('person')!r} is not in people.json")
            if link.get("level") and link["level"] not in LEVELS:
                problems.append(f"{where}: unknown level {link['level']} for a relative")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1])
    problems = []
    collection = load(root / "collection.json", problems) or {}
    people = load(root / "people.json", problems) or {}
    lines = collection.get("lines", {})
    if not lines:
        problems.append("collection.json: no lines")
    for key in collection.get("roots", []):
        if key not in people:
            problems.append(f"collection.json: root {key} is not in people.json")
    exhibits = check_exhibits(root, problems)
    supplement = root / "supplement.json"
    if supplement.is_file():
        exhibits |= set(load(supplement, problems) or {})
    check_people(people, lines, exhibits, problems)
    for problem in problems:
        print(problem)
    print(f"{len(people)} people, {len(exhibits)} exhibits, {len(problems)} problem(s)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
