"""Build a bilingual offline site from a reviewed family project."""
import argparse
import classic
import json
import os
import privacy
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html import escape
from itertools import combinations
from maps import places_panel
from privacy import HIDDEN
from residences import flag_guide
from trees import candle, local_tree, pedigree, profile_name_note, relationships
from pathlib import Path
from string import Template
from urllib.parse import quote, urlsplit

HERE = Path(__file__).resolve().parent
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


SHELL = Template((HERE / "page.html").read_text())


def optional(name, default=None):
    path = DATA / (name + ".json")
    if path.exists():
        return read(path)
    return {} if default is None else default


def setup(project, include_living=False):
    global ROOT, DATA, UI, PEOPLE, MEMORIAL, LINES, PLACES, PROFILES, ROOTS, VISIBLE, FAMILY, CONFIG, PORTRAITS
    global LIVING, WITHHELD
    ROOT = project.resolve(strict=True)
    DATA = ROOT if (ROOT / "collection.json").is_file() else ROOT / "data/site"
    collection = read(DATA / "collection.json")
    PEOPLE = read(DATA / "people.json")
    ROOTS = collection["roots"]
    LINES = collection["lines"]
    if not 1 <= len(ROOTS) <= 2 or not set(ROOTS) <= PEOPLE.keys():
        raise ValueError("Choose one or two existing people as roots")
    if not LINES or "all" in LINES or any(not ID.fullmatch(k) for k in LINES):
        raise ValueError("Invalid family line ID or reserved ID 'all'")
    for key, person in PEOPLE.items():
        if not ID.fullmatch(key) or key in {"index", "documents", "remembrance"} or person["line"] not in LINES:
            raise ValueError(f"Invalid person ID or line for {key}")
        if not person["name"].strip() or any(not ID.fullmatch(d) for d in person["documents"]):
            raise ValueError(f"Invalid name or document ID for {key}")
    UI = read(HERE / "en.json")
    CONFIG = optional("website")
    for name in ("mergedRecords", "movedRecords"):
        UI[name] = CONFIG.get(name, {})
    MEMORIAL = optional("remembrance")
    PLACES = optional("places", {"locations": {}, "journeys": {}})
    PROFILES = optional("profiles")
    PORTRAITS = optional("sample-portraits")
    VISIBLE = set()
    FAMILY = relationships(PEOPLE, collection.get("siblingOrder"))
    LIVING = set() if include_living else privacy.possibly_living(PEOPLE, FAMILY, MEMORIAL, record_dates())
    WITHHELD = privacy.linked_records(PEOPLE, LIVING)


def record_dates():
    supplement, dates = optional("supplement"), {}
    for key in {key for person in PEOPLE.values() for key in person["documents"]}:
        path = ROOT / "data" / "exhibits" / key / "exhibit.json"
        record = supplement.get(key) or (read(path) if path.is_file() else {})
        if record.get("status", "").lower() not in HIDDEN:
            dates[key] = record.get("record_date", "")
    return dates


def protect_living():
    """Remove details after the records are chosen, because the choice depends on them."""
    privacy.redact(PEOPLE, LIVING)
    for settings in (PROFILES, PORTRAITS, PLACES["journeys"],
                     *(CONFIG.get(name, {}) for name in ("searchNames", "highlights", "featuredPages"))):
        for key in LIVING:
            settings.pop(key, None)
    for name in ("mergedRecords", "movedRecords"):
        UI[name] = {old: new for old, new in UI[name].items()
                    if not {str(value).split("/")[0] for value in (old, new)} & WITHHELD}
    if LIVING:
        print(f"May be living, so only the name is shown ({len(LIVING)}): {', '.join(sorted(LIVING))}")
        print('Set "living": false in people.json for anyone who has died.')
    if WITHHELD:
        print(f"Records left out for that reason ({len(WITHHELD)}): {', '.join(sorted(WITHHELD))}")


def search_names(key):
    terms = classic.search_names(key, PEOPLE[key], PROFILES.get(key, {}), CONFIG.get("hebrew", {}))
    return terms + " " + CONFIG.get("searchNames", {}).get(key, "")


def t(key, **values):
    return escape(UI[key].format(**values))


def embed(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def pretty_date(value):
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return value or UI["undated"]
    return UI["dateFormat"].format(day=day.day, month=UI["months"][day.month - 1], year=day.year)


def record_button(key, label, style="", attr=""):
    return f'<button type="button" class="{style}" data-doc="{key}" {attr}>{label}</button>'


def image(src, alt="", lazy=True):
    loading = ' loading="lazy"' if lazy else ''
    return f'<img src="{escape(src)}" alt="{escape(alt)}"{loading} decoding="async">'


def convert(job):
    source, full, thumb, scan, omitted = job
    if source.suffix.lower() == ".pdf":
        if omitted:
            subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", str(HERE / "pdf-reading-copy.js"),
                            str(source), str(full), json.dumps(omitted)], check=True)
        else:
            shutil.copyfile(source, full)
        return
    shutil.copyfile(source, scan)
    if full != scan:
        for target, size in ((full, 1600), (thumb, 540)):
            subprocess.run(["magick", str(source), "-auto-orient", "-thumbnail", f"{size}x{size}>",
                            "-background", "white", "-alpha", "remove", "-strip", "-quality", "82",
                            str(target)], check=True)


def apply_editorial(out, docs):
    seen = set()
    for path in sorted((DATA / "editorial").glob("*.json")):
        for key, text in read(path).items():
            if key not in docs:
                continue
            if key in seen or not text["title"].strip() or not text["caption"].strip():
                raise ValueError(f"Duplicate or empty caption for {key}")
            seen.add(key)
            doc = docs[key]
            if text.get("showMatchLabel") is False:
                doc["status"] = ""
            if "connection" in text:
                doc["connection"] = text["connection"]
            if "seeAlso" in text and text["seeAlso"] not in WITHHELD:
                if text["seeAlso"] not in docs or not text["seeAlsoLabel"].strip():
                    raise ValueError(f"Invalid companion exhibit for {key}")
                doc.update(seeAlso=text["seeAlso"], seeAlsoLabel=text["seeAlsoLabel"])
            if "views" in text:
                for item, label in zip(doc["media"], text["views"], strict=True):
                    item["label"] = label
            doc.update(catalogueTitle=doc["title"], title=text["title"], caption=text["caption"], reading="")

    # Coordinates refer to the displayed scans, including any privacy edits.
    for key, detail in optional("excerpts").items():
        if key not in docs:
            continue
        media = docs[key]["media"]
        if detail["pages"]:
            for item, label in zip(media, detail["pages"], strict=True):
                item["label"] = label
        parts = []
        for n, part in enumerate(detail["parts"], 1):
            source = out / media[part["page"] - 1]["original"]
            target = f"media/{key}-detail-{n}.jpg"
            subprocess.run(["magick", "-regard-warnings", str(source), "-crop", part["crop"],
                            "+repage", "-strip", "-quality", "94", str(out / target)], check=True)
            parts.append(dict(src=target, label=part["label"]))
        thumb = f"media/{key}-detail-small.jpg"
        subprocess.run(["magick", *[str(out / part["src"]) for part in parts], "-append",
                        "-resize", "540x540>", str(out / thumb)], check=True)
        media.insert(0, dict(src=parts[0]["src"], original=parts[0]["src"], thumb=thumb,
                             label=detail["label"], parts=parts, pdf=False))


def apply_translations(docs):
    for key, doc in docs.items():
        transcript = doc["transcript"]
        if isinstance(transcript, dict) and "byPage" in transcript:
            pages = transcript["byPage"]
            if (not isinstance(pages, list) or not pages or
                    len(pages) != sum(not item["pdf"] for item in doc["media"]) or
                    not all(isinstance(group, dict) and group and
                            all(isinstance(v, str) and v.strip() for v in group.values()) for group in pages)):
                raise ValueError(f"Transcription does not match the views of {key}")
    for key, translation in optional("translations").items():
        if key not in docs:
            continue
        doc = docs[key]
        forms = [field for field in ("excerpts", "full", "pages") if translation.get(field)]
        if len(forms) != 1 or not translation.get("language"):
            raise ValueError(f"Invalid translation for {key}")
        fields = translation[forms[0]]
        groups = fields if forms[0] == "pages" else [fields]
        if not isinstance(groups, list) or not all(
            isinstance(group, dict) and group and all(isinstance(v, str) and v.strip() for v in group.values())
            for group in groups
        ):
            raise ValueError(f"Invalid translation text for {key}")
        if forms[0] == "pages":
            views = [item for item in doc["media"] if not item["pdf"]]
            if len(views) != len(groups):
                raise ValueError(f"Translation does not match the views of {key}")
        # A few earlier transcriptions already contain translated fields.
        if forms[0] == "excerpts" and isinstance(doc["transcript"], dict):
            doc["transcript"] = {name: value for name, value in doc["transcript"].items()
                                 if not (name.endswith(" (translated)") and
                                         value in fields.values())}
        doc["translation"] = translation


def load_records(out, media_base=None):
    directory = out / "media"
    directory.mkdir()
    resize = shutil.which("magick") and not media_base
    supplement = optional("supplement")
    docs, jobs = {}, []

    available = {path.parent.name for path in (ROOT / "data" / "exhibits").glob("*/exhibit.json")}
    linked = {key for person in PEOPLE.values() for key in person["documents"]}
    visible_links = {d for p in PEOPLE.values() for d in p["documents"]
                     if p.get("documentLevels", {}).get(d) not in HIDDEN}
    reviewed = optional("records", {d: {} for d in sorted(linked)})
    missing = linked - reviewed.keys()
    if missing:
        raise ValueError(f"Site records missing from the catalog: {', '.join(sorted(missing))}")
    pending = available - reviewed.keys()
    if pending:
        print(f"Leaving {len(pending)} uncataloged research exhibits outside the site.")
    for key, edits in reviewed.items():
        if not ID.fullmatch(key):
            raise ValueError(f"Invalid record ID: {key}")
        if key in linked and key not in visible_links:
            continue
        if key in supplement:
            folder, original = DATA / "sources", supplement[key]
        else:
            folder = ROOT / "data" / "exhibits" / key
            original = read(folder / "exhibit.json")
            if original.get("id") != key:
                raise ValueError(f"Exhibit ID does not match folder: {key}")
        entry = {"status": "", "type": "catalogue", "images": [], "transcription": {}} | original | edits
        if not entry.get("type"):
            entry["type"] = "catalogue"
        if "sources" not in entry:
            entry["sources"] = [{"label": urlsplit(u).netloc, "url": u} for u in entry.get("source_urls", [])]
        if entry.get("hidden") or entry["status"].lower() in HIDDEN:
            continue
        if privacy.names_living(entry, key, PEOPLE, LIVING):
            WITHHELD.add(key)
        if key in WITHHELD:
            continue
        media = []
        for n, filename in enumerate(edits.get("displayImages", entry["images"]), 1):
            if Path(filename).name != filename:
                raise ValueError(filename)
            source = folder / filename
            if not source.resolve().is_relative_to(ROOT) or source.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".pdf"}:
                raise ValueError(f"Unsupported media in {key}")
            pdf = source.suffix.lower() == ".pdf"
            full = directory / f"{key}-{n}.{'pdf' if pdf else 'jpg'}"
            thumb = directory / f"{key}-{n}-small.jpg"
            scan = directory / f"{key}-{n}-original{source.suffix.lower()}"
            if not source.is_file():
                raise FileNotFoundError(source)
            if media_base and not edits.get("omitPdfPages", {}).get(filename):
                relative = quote(source.relative_to(ROOT).as_posix())
                url = f"{media_base}/{relative}"
                media.append(dict(src=url, thumb="" if pdf else url, original="" if pdf else url, pdf=pdf))
                if label := edits.get("imageLabels", {}).get(filename):
                    media[-1]["label"] = label
                continue
            if not pdf and not resize:
                full = thumb = scan
            jobs.append((source, full, thumb, scan, edits.get("omitPdfPages", {}).get(filename, [])))
            media.append(dict(src=f"media/{full.name}", thumb="" if pdf else f"media/{thumb.name}",
                              original="" if pdf else f"media/{scan.name}", pdf=pdf))
            if label := edits.get("imageLabels", {}).get(filename):
                media[-1]["label"] = label
        for clip in entry.get("audio", []):
            filename = clip["file"]
            if Path(filename).name != filename:
                raise ValueError(filename)
            source = DATA / "audio" / filename
            if not source.resolve().is_relative_to(ROOT) or source.suffix.lower() not in {".mp3", ".m4a", ".ogg", ".wav"}:
                raise ValueError(f"Unsupported audio in {key}")
            shutil.copyfile(source, directory / filename)
            media.append(dict(src=f"media/{filename}", thumb="", audio=True, pdf=False, label=clip["title"]))
        sources = entry["sources"]
        for source in sources:
            if not source["label"].strip() or urlsplit(source["url"]).scheme not in {"https", "http"}:
                raise ValueError(f"Invalid citation link on {key}")
        docs[key] = dict(title=entry["title"], date=pretty_date(entry["record_date"]),
                         rawDate=entry["record_date"], level=entry["status"].lower(), status=UI.get(entry["status"].lower(), "") if entry["status"].lower() != "proven" else "",
                         type=UI["types"][entry["type"]], typeKey=entry["type"],
                         transcript=entry["transcription"], reading=entry.get("reading", ""),
                         citation=entry["citation"], sources=sources, media=media)
    with ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(convert, jobs))
    return docs


def page(out, name, title, content, docs):
    for number, line in enumerate(LINES, start=1):
        content = content.replace(f'data-line="{line}"', f'data-line="{line}" data-color="{number}"')
    he = UI["lang"] == "he"
    base = "../" if he else ""
    switch = f'<a class="lang" href="{base if he else "he/"}{name}">{"English" if he else "עברית"}</a>'
    memorial = f'<a href="remembrance.html">{t("remembrance")}</a>' if MEMORIAL else ""
    body = SHELL.substitute(content=content, title=escape(title), lang=UI["lang"], dir=UI["dir"],
                            payload=embed(docs), strings=embed(UI), base=base, switch=switch, memorial=memorial,
                            **{k: t(k) for k in ("families", "skip", "close", "documents", "remembrance")})
    (out / name).write_text(body, encoding="utf-8")


def load_residences(docs, stage):
    countries = UI["residenceCountries"]
    for key, entries in optional("residences").items():
        if key in LIVING:
            continue
        person = PEOPLE[key]
        reviewed = []
        for entry in entries:
            if entry.get("level") in HIDDEN:
                continue
            country = countries[entry["country"]]
            if "flag" in country:
                flag = country["flag"] + ".svg"
                source_flag = ROOT / "site" / "flags" / flag
                if source_flag.is_file() and source_flag.resolve().is_relative_to(ROOT):
                    (stage / "flags").mkdir(exist_ok=True)
                    shutil.copyfile(source_flag, stage / "flags" / flag)
                else:
                    country["abbreviation"] = entry["country"].upper().split("-")[0]
                    country.pop("flag")
            source = entry["source"]
            if "/" in source:
                if not (ROOT / source).is_file():
                    raise ValueError(f"Missing residence source for {key}: {source}")
            elif source not in docs or person.get("documentLevels", {}).get(source) in HIDDEN:
                continue
            reviewed.append(entry)
        person["residences"] = reviewed


def memorial_note(key, personal=False):
    entry = MEMORIAL[key]
    copy = entry.get(UI["lang"], entry["en"])
    source = entry["source"]
    if source.startswith("https://"):
        link = f'<a href="{escape(source)}" target="_blank" rel="noopener noreferrer">{escape(copy["source"])}</a>'
    else:
        link = f'<a href="{key}.html#doc-{source}">{escape(copy["source"])}</a>'
    heading = (f'<a class="roll-link" href="remembrance.html#{key}">{t("memorialLink")}</a>'
               if personal else "")
    if chart := entry.get("kinshipDocument"):
        link += f' · <a href="documents.html#doc-{chart}">{t("memorialTree")}</a>'
    if extra := entry.get("additionalSource"):
        link += f' · <a href="{key}.html#doc-{extra}">{escape(copy["more"])}</a>'
    return (f'<div class="memorial-note">{heading}<p>{escape(copy["fate"])}</p>'
            f'<p class="memorial-kinship">{escape(copy["kinship"])}</p>'
            f'<p>{escape(copy["context"])}</p><small>{link}</small></div>')


def memorial_rows(articles):
    remaining = set(articles)
    for key, article in articles.items():
        if key not in remaining:
            continue
        remaining.remove(key)
        spouse = next((other for other, level in FAMILY[key].get("spouse", {}).items()
                       if not level and other in remaining), None)
        if spouse is None:
            yield article
        else:
            remaining.remove(spouse)
            yield (f'<div class="memorial-couple" role="group" aria-label="{t("partners")}">'
                   f'{article}{articles[spouse]}</div>')


def remembrance(out, docs):
    sections = {}
    pictures = {}
    for key, entry in MEMORIAL.items():
        p = PEOPLE[key]
        source = entry["source"]
        local = [] if source.startswith("https://") else [source]
        if "additionalSource" in entry:
            local.append(entry["additionalSource"])
        if key not in VISIBLE or any(doc not in docs or doc not in p["documents"]
                                     or p.get("documentLevels", {}).get(doc) in HIDDEN for doc in local):
            raise ValueError(f"Missing memorial profile or source for {key}")
        if not entry.get(UI["lang"], entry["en"])["kinship"].strip() or (
                "kinshipDocument" in entry and entry["kinshipDocument"] not in docs):
            raise ValueError(f"Missing memorial relationship or family chart for {key}")
        p["memorial"] = entry.get(UI["lang"], entry["en"])["fate"]
        portrait = classic.portrait(key, docs, PORTRAITS, UI)
        if portrait:
            ident = PORTRAITS[key]["document"]
            pictures[ident] = docs[ident]
        group = p["line"]
        years = escape(p.get("years", p.get("dates", "")))
        row = (f'<article id="{key}"><div class="memorial-name">{portrait}<div>'
               f'<h2><a href="{key}.html">{escape(p["name"])}</a></h2>'
               f'<small dir="auto">{years}</small></div></div>{memorial_note(key)}</article>')
        sections.setdefault(group, {})[key] = row
    choices = "".join(f'<a href="#{group}" aria-controls="{group}">{escape(LINES[group]["name"])}</a>'
                      for group in sections)
    body = ['<div class="remembrance"><header><span class="candle" aria-hidden="true"></span>',
            f'<h1>{t("memorialTitle")}</h1><nav aria-label="{t("remembrance")}">{choices}</nav></header>']
    for group, articles in sections.items():
        heading = t("family", name=LINES[group]["name"])
        rows = "".join(memorial_rows(articles))
        body.append(f'<section id="{group}" aria-label="{heading}" hidden>{rows}</section>')
    page(out, "remembrance.html", UI["remembrance"], "".join(body) + "</div>", pictures)


def home(out):
    controls, charts = [], []
    for line in ("", *LINES):
        slug = line or "all"
        label = LINES[line]["name"] if line else UI["allLines"]
        href = f"index.html?line={line}" if line else "index.html"
        controls.append(f'<a href="{href}" data-filter="{slug}" data-line="{line}">{escape(label)}</a>')
    # Limit the number of precomputed charts for large collections.
    for size in range(len(LINES) if len(LINES) <= 6 else 2):
        for selected in combinations(LINES, size):
            chart = pedigree(ROOTS, selected, PEOPLE, FAMILY, VISIBLE, UI)
            slug = ",".join(selected) or "all"
            hidden = " hidden" if selected else ""
            charts.append(f'<section class="tree-sheet" data-chart="{slug}"{hidden}>'
                          f'{chart}</section>')
    directory = []
    for line, branch in LINES.items():
        names = sorted((i for i in VISIBLE if PEOPLE[i]["line"] == line), key=lambda i: PEOPLE[i]["name"])
        links = "".join(f'<li><a data-names="{escape(search_names(i))}" href="{i}.html"><bdi>{escape(PEOPLE[i]["name"])}{candle(PEOPLE[i])}</bdi></a></li>' for i in names)
        directory.append(f'<div data-line="{line}"><h3>{escape(branch["name"])}</h3><ul>{links}</ul></div>')
    jumps = "".join(f'<button>{escape(PEOPLE[k]["name"])}</button>' for k in ROOTS)
    content = (f'<div class="tree-home" id="root"><div class="tree-toolbar"><nav class="line-filters" aria-label="{t("lineFilter")}">'
               + "".join(controls) + f"""</nav>
                <div class="people-search" role="search"><input id="find-person" type="search" dir="auto"
                placeholder="{t("find")}" aria-label="{t("find")}" aria-controls="matches" autocomplete="off">
                <div id="matches" hidden></div></div></div>
                <div class="tree-jumps"><span>{t("jump")}</span>{jumps}</div>""" + f'<div class="tree-scroll" tabindex="0" role="region" aria-label="{t("families")}">'
               + "".join(charts) + '</div>' + f'<details class="tree-directory"><summary>{t("directory")}</summary><div>'
               + "".join(directory) + '</div></details></div>')
    page(out, "index.html", UI["families"], content, {})


def doc_card(key, doc, page_number=0):
    if page_number and doc["media"] and doc["media"][0].get("parts"):
        page_number += 1
    if not (0 <= page_number < len(doc["media"])):
        page_number = 0
    preview = (doc["media"][page_number]["thumb"] if doc["media"] else "") or next((p["thumb"] for p in doc["media"] if p["thumb"]), "")
    if not page_number and doc["media"] and doc["media"][0].get("parts"):
        # A single line of type disappears at card size. Keep the document visible.
        if len(doc["media"][0]["parts"]) == 1 and len(doc["media"]) == 2:
            preview = doc["media"][1]["thumb"]
    art = image(preview) if preview else f'<span>{t("record")}</span>'
    return record_button(key, f'<span class="doc-art">{art}<b aria-hidden="true">↗</b></span>'
                         f'<span class="doc-date">{escape(doc["date"])}</span>'
                         f'<strong>{escape(doc["title"])}</strong>', "doc-card", f'data-page="{page_number}"')


def timeline(docs, heading="timeline"):
    if not docs:
        return ""
    groups = {}
    for key, doc in docs.items():
        year = re.search(r"\b\d{4}\b", doc["rawDate"])
        decade = year[0][:3] + "0s" if year else UI["undated"]
        if year and UI["lang"] == "he":
            decade = year[0][:3] + "0–" + year[0][:3] + "9"
        badge = f'<em class="state">{escape(doc["status"])}</em>' if doc["status"] else ""
        row = (f'<span class="row-date">{year[0] if year else "·"}</span>'
               f'<span>{escape(doc["title"])} {badge}</span>'
               f'<small>{escape(doc["type"])}</small>')
        groups.setdefault(decade, []).append(record_button(key, row, "record-row"))
    sections = ''.join(f'<section class="decade"><h3>{escape(decade)}</h3><div>{"".join(rows)}</div></section>'
                       for decade, rows in groups.items())
    return f'<section class="doc-list"><h2 class="small-head">{t(heading)} · {len(docs)}</h2>{sections}</section>'


def date_order(pair):
    key, doc = pair
    return (doc["rawDate"] or "9999", key)


def person(out, key, p, all_docs, related):
    line = LINES[p["line"]]
    docs = {}
    for ident in p["documents"]:
        level = p.get("documentLevels", {}).get(ident)
        if ident not in all_docs or level in HIDDEN:
            continue
        doc = all_docs[ident]
        docs[ident] = doc | {"status": UI.get(level, "") if level else doc["status"]}
    docs = dict(sorted(docs.items(), key=date_order))
    arrow = "→" if UI["lang"] == "he" else "←"
    crumb = f'<a class="back" href="index.html?line={p["line"]}">{arrow} {t("family", name=line["name"])}</a>'
    name_note = profile_name_note(p, UI)
    sub = f'<p class="maiden" dir="auto">{escape(name_note)}</p>' if name_note else ""
    variants = []
    for alias in p.get("aliases", []):
        name = f'<bdi>{escape(alias["name"])}</bdi>'
        if alias.get("level"):
            name += f' <small class="state">{t(alias["level"])}</small>'
        variants.append(name)
    aliases = (f'<p class="aliases"><span>{t("aliases")}</span> {", ".join(variants)}</p>'
               if variants else "")
    dates = escape(p.get("dates", ""))
    dates = f'<p class="dates" dir="auto">{dates}</p>' if dates else ""
    if p.get("private"):
        dates = f'<p class="dates">{t("private")}</p>'
    hebrew = PROFILES.get(key, {}).get("hebrew", "")
    hebrew = f'<p><bdi dir="rtl">{escape(hebrew)}</bdi></p>' if hebrew else ""
    events = PLACES["journeys"].get(key, [])
    # Map stops and flags may cite a record listed on a relative's page. It opens here without joining this list.
    cited = {e.get("document") for e in events} | {r["source"] for r in p.get("residences", [])}
    relatives = dict(sorted(related.items(), key=date_order))
    viewer = docs | relatives | {i: all_docs[i] for i in cited if i in all_docs and i not in docs
                     and p.get("documentLevels", {}).get(i) not in HIDDEN}
    portrait = classic.portrait(key, viewer, PORTRAITS, UI)
    memorial = ""
    if key in MEMORIAL:
        memorial = (f'<aside class="personal-memorial" aria-label="{t("remembrance")}">'
                    f'<span class="candle" aria-hidden="true"></span>{memorial_note(key, True)}</aside>')
    header = (f'<header class="person-head">{crumb}<div class="identity">{portrait}<div>'
              f'<h1><bdi>{escape(p["name"])}</bdi></h1>{hebrew}{sub}{dates}{aliases}</div></div>{memorial}'
              f'{flag_guide(UI, p.get("residences", []), viewer)}</header>')
    featured = [i for i in dict.fromkeys([i["document"] for i in PROFILES.get(key, {}).get("illustrations", [])]
                                         + (p["featured"] if isinstance(p.get("featured"), list) else [])) if i in docs]
    illustrations = {i["document"]: i.get("page", 1) - 1 for i in PROFILES.get(key, {}).get("illustrations", [])}
    selected = [k for k in CONFIG.get("highlights", {}).get(key, []) if k in docs]
    featured = selected or featured
    for ident, number in CONFIG.get("featuredPages", {}).get(key, {}).items():
        illustrations[ident] = number - 1
    if not featured:
        featured = [i for i in docs if any(m["thumb"] for m in docs[i]["media"])][:4]
    featured.sort(key=lambda i: docs[i]['type'] != UI['types']['photo'])
    cards = "".join(doc_card(i, docs[i], illustrations.get(i, 0)) for i in featured if i in docs)
    gallery = f'<div class="cards museum-cards">{cards}</div>' if cards else ""
    kin = local_tree(key, PEOPLE, FAMILY, VISIBLE, UI)
    events = [e for e in events if "document" not in e or e["document"] in viewer]
    places = places_panel(events, PLACES["locations"], UI)
    context = kin + places
    page(out, f"{key}.html", p["name"], header + gallery
         + timeline(docs, "personal" if relatives else "timeline") + timeline(relatives, "related") + context, viewer)


def link_records(docs):
    related = {key: {} for key in VISIBLE}
    for key in sorted(VISIBLE):
        p = PEOPLE[key]
        for ident in p["documents"]:
            if ident in docs and p.get("documentLevels", {}).get(ident) not in HIDDEN:
                docs[ident].setdefault("profiles", {})[key] = p["name"]
    for ident, record in docs.items():
        # A family link can explain a relative's record without making it an event in this person's life.
        profiles = record.setdefault("profiles", {})
        for key in re.findall(r"\{([^{}]+)\}", record.get("connection", "")):
            if key not in VISIBLE or PEOPLE[key].get("documentLevels", {}).get(ident) in HIDDEN:
                raise ValueError(f"Invalid family link on {ident}: {key}")
            if key not in profiles:
                profiles[key] = PEOPLE[key]["name"]
                related[key][ident] = record
    return related


def archive(out, docs):
    ordered = dict(sorted(docs.items(), key=date_order))
    sides = CONFIG.get("groups", {k: [k] for k in LINES})
    sides = {k: set(values) for k, values in sides.items()}
    choices = [f'<button data-family="" aria-pressed="true">{t("allLines")}</button>']
    for side in sides:
        if side not in LINES:
            raise ValueError(f"Unknown line {side}")
        choices.append(f'<button data-family="{side}" aria-pressed="false">{escape(LINES[side]["name"])}</button>')
    title = (f'<header class="person-head catalogue-head"><h1>{t("documents")}</h1>'
             f'<div class="catalogue-families" role="group" aria-label="{t("lineFilter")}">'
             + "".join(choices) + '</div></header>')
    for ident, record in ordered.items():
        lines = {PEOPLE[key]["line"] for key in record["profiles"]}
        record["families"] = [side for side, branches in sides.items() if branches & lines]
        record["names"] = [search_names(key)
                           for key in record["profiles"]]
        record['photo'] = (record['type'] == UI['types']['photo'] or ident in CONFIG.get("yearbooks", [])) and any(m['thumb'] for m in record['media'])
    page(out, "documents.html", UI["documents"], title + (classic.filters(ordered, UI) + timeline(ordered) if ordered else t("empty")), ordered)


def vocabulary(name):
    path = DATA / "he" / f"{name}.txt"
    if not path.exists():
        return {}
    return dict(re.split(" (?=[א-ת])", line, 1) for line in path.read_text(encoding="utf-8").splitlines() if line)


def localize(docs):
    UI.update(read(HERE / "he.json"))
    names, places = vocabulary("names"), vocabulary("places")
    labels = CONFIG.get("labels", {})
    dates = CONFIG.get("years", {})

    def translate(value):
        return names.get(value, " ".join(names.get(word, word) for word in value.split()))

    for line in LINES.values():
        line["name"] = translate(line["name"])
    for key, person_data in PEOPLE.items():
        original = person_data["name"]
        for field in ("name", "maiden", "treeName"):
            if person_data.get(field):
                person_data[field] = translate(person_data[field])
        if original != person_data["name"]:
            PROFILES.setdefault(key, {})["hebrew"] = original
        for field in ("years", "dates"):
            if field in person_data:
                value = person_data[field]
                person_data[field] = dates.get(value, value)
        for edge in person_data.get("family", []):
            if "date" in edge:
                edge["date"] = labels.get(edge["date"], edge["date"])
        for item in person_data.get("residences", []) + PLACES["journeys"].get(key, []):
            item["place"] = places.get(item["place"], item["place"])
            for field in ("year", "period"):
                if field in item:
                    item[field] = labels.get(item[field], item[field])
    PLACES["locations"] = {places.get(k, k): v for k, v in PLACES["locations"].items()}
    for country in UI["residenceCountries"].values():
        if "flag" in country:
            country["base"] = "../"
        for field in ("name", "shortName"):
            if field in country:
                country[field] = places.get(country[field], country[field])
    translated = {}
    for path in sorted((DATA / "he").glob("*.json")):
        entries = read(path)
        if translated.keys() & entries.keys():
            raise ValueError(f"Duplicate translation in {path.name}")
        translated.update(entries)
    for key, doc in docs.items():
        entry = translated.get(key, {})
        for field in ("title", "caption", "source", "connection", "seeAlsoLabel"):
            if entry.get(field):
                doc[field] = entry[field]
        doc["type"] = UI["types"][doc["typeKey"]]
        doc["date"] = labels.get(doc["rawDate"], pretty_date(doc["rawDate"]))
        if doc["status"]:
            doc["status"] = UI[doc["level"]]
        doc.pop("profiles", None)
        doc.pop("translation", None)
        if value := entry.get("translation"):
            doc["translation"] = {"pages" if isinstance(value, list) else "excerpts": value}
        for source in doc["sources"]:
            source["label"] = CONFIG.get("sources", {}).get(source["label"], source["label"])
        for view in doc["media"]:
            for item in [view, *view.get("parts", [])]:
                for field in ("src", "thumb", "original"):
                    if item.get(field):
                        item[field] = "../" + item[field]
                if "label" in item:
                    item["label"] = labels.get(item["label"], item["label"])


def render(folder, docs):
    related = link_records(docs)
    if MEMORIAL:
        remembrance(folder, docs)
    home(folder)
    archive(folder, docs)
    for key in sorted(VISIBLE):
        person(folder, key, PEOPLE[key], docs, related[key])


def build(stage, media_base=None):
    if media_base and optional("excerpts"):
        raise ValueError("Image excerpts require a self-contained build")
    docs = load_records(stage, media_base)
    protect_living()
    if notice := CONFIG.get("notice"):
        if notice in docs:
            docs[notice].update(type=UI["types"]["notice"], typeKey="notice")
    for ident, caption in optional("sample-captions").items():
        if ident in docs:
            docs[ident]["caption"] = caption
    apply_editorial(stage, docs)
    apply_translations(docs)
    load_residences(docs, stage)
    for asset in ("style.css", "viewer.js", "catalogue.js", "switch.js"):
        shutil.copyfile(HERE / asset, stage / asset)
    for fonts in ("fonts", "hebrew-fonts"):
        shutil.copytree(HERE / fonts, stage / fonts)
    VISIBLE.update(key for key, p in PEOPLE.items()
                   if not p.get("pageWithDocumentsOnly") or any(i in docs for i in p["documents"]
                      if p.get("documentLevels", {}).get(i) not in HIDDEN))
    render(stage, docs)
    localize(docs)
    (stage / "he").mkdir()
    render(stage / "he", docs)
    (stage / ".family-site").write_text("Generated family archive\n")
    print(f"Built {len(VISIBLE)} profiles and {len(docs)} records.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Private project directory")
    parser.add_argument("--output", type=Path, help="Dedicated output directory")
    parser.add_argument("--project-media", action="store_true",
                        help="Link to scans inside the project instead of copying them")
    parser.add_argument("--include-living", action="store_true",
                        help="Show the details and records of people who may be living")
    args = parser.parse_args()
    setup(args.project, args.include_living)
    target = (args.output or ROOT / "build" / "family-site").absolute()
    if target.is_symlink() or ROOT.is_relative_to(target.resolve()):
        parser.error("Choose a separate output directory")
    if target.exists() and not (target / ".family-site").is_file():
        parser.error("Only a previous family site build can be replaced")
    media_base = None
    if args.project_media:
        if not target.resolve().is_relative_to(ROOT):
            parser.error("Linked media requires output inside the project")
        media_base = Path(os.path.relpath(ROOT, target)).as_posix()
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage, old = Path(tmp) / "site", Path(tmp) / "old"
        stage.mkdir()
        build(stage, media_base)
        if target.exists():
            target.rename(old)
        try:
            stage.rename(target)
        except OSError:
            if old.exists():
                old.rename(target)
            raise
    print(target / "index.html")


if __name__ == "__main__":
    main()
