"""Decide who may be living, and reduce those people to a name and family links."""
from datetime import date
import re

from trees import PARENTS

MAX_AGE = 110
PARENT_AGE = 15
HIDDEN = {"unresolved", "disproven"}
MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
DAY = rf"(?:(?:c\.|ca\.|about|before|after)\s*)?(?:\d{{1,2}}\s+)?(?:{MONTH}\s+)?\d{{4}}\??"
LIFESPAN = re.compile(rf"^\s*{DAY}\s*[–—-]\s*{DAY}\s*$", re.I)
DEATH = re.compile(r"†|\b(?:died|murdered|killed|perished|buried)\b|\bd\.\s*(?=\D{0,12}\d{4})", re.I)
YEAR = re.compile(r"(?<!after )\b(?:1\d|20)\d{2}\b", re.I)
DETAILS = ("dates", "years", "maiden", "maidenLevel", "nameLevel", "aliases", "featured",
           "documentLevels", "residences")


def possibly_living(people, graph, deceased=(), record_dates=None):
    """Return the people with no sign of death. An explicit `living` value always wins."""
    record_dates = record_dates or {}
    texts = {key: [p.get("dates", ""), p.get("years", "")] for key, p in people.items()}
    born_by = {key: min((int(match[0]) for text in values if (match := YEAR.search(text))), default=9999)
               for key, values in texts.items()}
    # An undated person was already alive when a linked record was made.
    for key, person in people.items():
        if born_by[key] == 9999:
            for record in person["documents"]:
                years = YEAR.findall(record_dates.get(record, ""))
                if years and person.get("documentLevels", {}).get(record) not in HIDDEN:
                    born_by[key] = min(born_by[key], max(map(int, years)))

    # A child's dates also limit how recently a parent can have been born.
    pending = list(people)
    while pending:
        key = pending.pop()
        for role in PARENTS:
            for parent, level in graph[key].get(role, {}).items():
                limit = born_by[key] - PARENT_AGE
                if not level and born_by[key] != 9999 and limit < born_by[parent]:
                    # Limits only fall, and a cycle in the data must not lower them forever.
                    if limit >= 1000:
                        born_by[parent] = limit
                        pending.append(parent)

    oldest = date.today().year - MAX_AGE
    living = set()
    for key, person in people.items():
        if "living" in person:
            if not isinstance(person["living"], bool):
                raise ValueError(f"living must be true or false for {key}")
            if person["living"]:
                living.add(key)
        elif not (key in deceased or born_by[key] < oldest
                  or any(LIFESPAN.search(text) or DEATH.search(text) for text in texts[key])):
            living.add(key)
    return living


def linked_records(people, living):
    return {record for key in living for record in people[key]["documents"]
            if people[key].get("documentLevels", {}).get(record) not in HIDDEN}


def names_living(record, key, people, living):
    """Check the names on a record that has no link to the living person."""
    names = {name.casefold() for name in record.get("people", [])}

    def matches(person):
        p = people[person]
        forms = [p["name"], p.get("treeName", "")]
        forms += [a["name"] for a in p.get("aliases", []) if a.get("level") != "disproven"]
        return any(form.casefold() in names for form in forms)

    linked = {person for person in people if key in people[person]["documents"]}
    # A linked relative with the same name explains the match.
    explained = {people[person]["name"].casefold() for person in linked - living}
    return any(matches(person) and people[person]["name"].casefold() not in explained
               for person in living)


def redact(people, living):
    for key, person in people.items():
        for edge in person.get("family", []):
            if key in living or edge["person"] in living:
                edge.pop("date", None)
        if key in living:
            for field in DETAILS:
                person.pop(field, None)
            person["documents"] = []
            person["private"] = True
