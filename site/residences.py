"""Format the reviewed residence history in its recorded order."""
from html import escape
from itertools import groupby


def artwork(country):
    if "flag" in country:
        return f'<img src="{country.get("base", "")}flags/{escape(country["flag"])}.svg" alt="">'
    return f'<span aria-hidden="true">{escape(country["abbreviation"])}</span>'


def residence_key(entry):
    return entry["country"], entry["place"], entry.get("basis"), entry.get("level")


def period_link(entry, docs, label):
    period = escape(entry["period"])
    source = entry["source"]
    if source not in docs:
        return period
    title = escape(docs[source]["title"])
    return (f'<a href="#doc-{source}" data-doc="{source}" title="{title}" '
            f'aria-label="{period} · {escape(label)} · {title}">{period}</a>')


def flag_guide(ui, entries, docs):
    if not entries:
        return ""
    items = []
    # Only consecutive observations share a line. Each date keeps its own evidence.
    for (code, place, basis, level), group in groupby(entries, residence_key):
        country = ui["residenceCountries"][code]
        name = country.get("shortName", country["name"])
        label = name if place in (name, country["name"]) else f"{place}, {name}"
        dates = ", ".join(period_link(entry, docs, label) for entry in group)
        notes = [ui[key] for key in (basis, level) if key]
        note = f'<small> · {escape(" · ".join(notes))}</small>' if notes else ""
        items.append(f'<li><span class="country-flag" title="{escape(country["name"])}">'
                     f'{artwork(country)}</span><strong>{dates}</strong>'
                     f'<span class="residence-place"><bdi>{escape(label)}</bdi>{note}</span></li>')
    return (f'<details class="flag-guide" open><summary>{escape(ui["residenceGuide"])}</summary>'
            f'<ul role="list">{"".join(items)}</ul></details>')
