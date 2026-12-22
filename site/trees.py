"""Render family relationships from the reviewed people catalogue."""
from html import escape
import re


PARENTS = ("father", "mother")
CONFIDENCE = ("", "probable", "possible")


def relationships(people, sibling_order=None):
    graph = {key: {} for key in people}

    def add(key, role, other, level):
        edges = graph[key].setdefault(role, {})
        if other not in edges or CONFIDENCE.index(level) < CONFIDENCE.index(edges[other]):
            edges[other] = level

    for key, person in people.items():
        for edge in person.get("family", []):
            role, other = edge["role"], edge["person"]
            level = edge.get("level", "")
            if level == "proven":
                level = ""
            if level in ("unresolved", "disproven"):
                continue
            if other not in people or other == key or level not in CONFIDENCE:
                raise ValueError(f"Invalid family link: {key} {edge}")
            if edge.get("showMatchLabel") is False:
                level = ""
            add(key, role, other, level)
            if role in PARENTS:
                add(other, "child", key, level)
            elif role in ("spouse", "sibling"):
                add(other, role, key, level)

    for key, relations in graph.items():
        for role in PARENTS:
            for parent, level in relations.get(role, {}).items():
                for sibling, sibling_level in graph[parent].get("child", {}).items():
                    if sibling != key:
                        add(key, "sibling", sibling, max(level, sibling_level, key=CONFIDENCE.index))

    # Sort before localising the dates. A documented sequence can fill gaps in birth years.
    def birth_year(person):
        p = people[person]
        date = p.get("years", p.get("dates", ""))
        match = re.match(r"^(?:(?:b\. |Born |probably |c\. )+)?(\d{4})", date)
        return int(match[1]) if match else 9999

    for relations in graph.values():
        for role in ("sibling", "child"):
            members = relations.get(role, {})
            if len(members) < 2:
                continue
            sequence = next((order for order in (sibling_order or {}).values()
                             if members.keys() <= set(order)), None)
            ordered = sorted(members, key=sequence.index if sequence else birth_year)
            relations[role] = {person: members[person] for person in ordered}
    return graph


def profile_name_note(person, ui):
    maiden = person.get("maiden")
    if person.get("nameLevel"):
        return ui["surnameConfidence"].format(level=ui[person["nameLevel"]]) + " · " + person.get("treeName", person["name"])
    if not maiden:
        return ""
    if person["name"].endswith(" " + maiden) and person.get("treeName"):
        return ui["marriedName"].format(name=person["treeName"])
    note = ui["birthName"].format(name=maiden)
    if person.get("maidenLevel"):
        note += " · " + ui["surnameConfidence"].format(level=ui[person["maidenLevel"]])
    return note


def candle(person):
    if not person.get("memorial"):
        return ""
    text = escape(person["memorial"])
    return f'<span class="candle" role="img" aria-label="{text}" title="{text}"></span>'


def card(key, people, visible, ui, level="", current=False, local=False):
    p = people[key]
    years = "" if p.get("treeNameOnly") else p.get("years", p.get("dates", ""))
    name = p.get("treeName", p["name"])
    if p.get("maiden"):
        name += " (" + ui["birthName"].format(name=p["maiden"]) + ")"
    parts = [f'<bdi>{escape(name)}{candle(p)}</bdi>']
    if p.get("nameLevel") or p.get("maidenLevel"):
        parts.append(f'<small class="kin-status">{escape(ui["surnameConfidence"].format(level=ui[p.get("nameLevel") or p["maidenLevel"]]))}</small>')
    if years:
        tooltip = p.get("memorial") or p.get("dates", years)
        parts.append(f'<small dir="auto" title="{escape(tooltip)}">{escape(years)}</small>')
    if level:
        parts.append(f'<small class="kin-status">{escape(ui[level])}</small>')
    attrs = f'class="tree-card{" subject" if current else ""}" data-person="{key}"'
    if p.get("memorial"):
        attrs += f' title="{escape(p["memorial"])}"'
    if key in visible:
        return f'<a {attrs} href="{key}.html">{"".join(parts)}</a>'
    if local:
        return f'<a {attrs} href="index.html#root">{"".join(parts)}</a>'
    return f'<span {attrs}>{"".join(parts)}</span>'


def pedigree(roots, branches, people, graph, visible, ui):
    """Lay out ancestors from left to right: the root couple first, each generation one column further."""
    nodes, edges = [], []
    rows = 0
    generations = ui["generations"]
    step_x, step_y, top = 246, 74, 10

    def place(key, depth, ancestors, level="", line=""):
        nonlocal rows
        if key in ancestors:
            raise ValueError(f"Cycle in pedigree at {key}")
        if depth == 1:
            line = people[key]["line"]
            if branches and line not in branches:
                return None
        first_row = rows
        parents = []
        if depth + 1 < len(generations):
            for role in PARENTS:
                for parent, confidence in graph[key].get(role, {}).items():
                    if confidence != "possible":
                        node = place(parent, depth + 1, ancestors | {key}, confidence, line)
                        if node is not None:
                            parents.append(node)
        if parents:
            y = (parents[0]["y"] + parents[-1]["y"]) / 2
            # Keep both selected branches in view where their rows meet.
            if depth == 1 and len(branches) == 2:
                if line == branches[0]:
                    y = max(y, top + (rows - 2) * step_y)
                else:
                    y = min(y, top + (first_row + 2) * step_y)
        else:
            y = top + (rows + 0.5) * step_y
            rows += 1
        node = dict(key=key, depth=depth, x=(depth + 0.5) * step_x, y=y, level=level, line=line)
        nodes.append(node)
        edges.extend((node, parent) for parent in parents)
        return node

    base = [place(key, 0, set()) for key in roots]
    depth = max(n["depth"] for n in nodes) + 1
    width, height = depth * step_x, 2 * top + rows * step_y
    paths = [f'<path class="couple" d="M{base[0]["x"]},{base[0]["y"]} V{base[-1]["y"]}"/>'] if len(base) > 1 else []
    for child, parent in edges:
        x, y, px, py = child["x"], child["y"], parent["x"], parent["y"]
        paths.append(f'<path data-line="{parent["line"]}" class="{"uncertain" if parent["level"] else ""}" '
                     f'd="M{x},{y} H{(x + px) / 2} V{py} H{px}"/>')
    boxes = "".join(f'<div class="pedigree-node" data-line="{n["line"]}" data-generation="{n["depth"]}" '
                    f'style="left:{n["x"]}px;top:{n["y"]}px">'
                    f'{card(n["key"], people, visible, ui, n["level"], current=n["depth"] == 0)}</div>'
                    for n in nodes)
    labels = "".join(f'<small style="width:{step_x}px">{escape(label)}</small>' for label in generations[:depth])
    return (f'<div class="generation-row" style="width:{width}px">{labels}</div>'
            f'<div class="pedigree sideways" style="width:{width}px;height:{height}px">'
            f'<svg aria-hidden="true" viewBox="0 0 {width} {height}">' + "".join(paths) + '</svg>'
            + boxes + '</div>')


def local_tree(key, people, graph, visible, ui):
    relations = graph[key]
    if not any(relations.values()):
        return ""

    def members(roles):
        return [(person, level) for role in roles
                for person, level in relations.get(role, {}).items()]

    def render(person, level):
        return card(person, people, visible, ui, level, local=True)

    def group(title, css, nodes, note=""):
        if not nodes:
            return ""
        return (f'<div class="kin-group {css}"><h3>{escape(title)}{note}</h3>'
                f'<div class="kin-nodes">{"".join(nodes)}</div></div>')

    parents = members(PARENTS)
    children = members(("child",))
    partners = members(("spouse",))
    short = people[key]["name"].split()[0]
    parent_row = group(ui["parents"], "parents", [render(*pair) for pair in parents])
    middle = [card(key, people, visible, ui, current=True)]
    marriage = ""
    if len(partners) == 1:
        partner, level = partners[0]
        middle.append(render(partner, level))
        date = next((e.get("date") for e in people[key].get("family", [])
                     if e["role"] == "spouse" and e["person"] == partner), None)
        if date:
            marriage = f'<small class="kin-marriage">{escape(ui["marriage"])} · {escape(date)}</small>'
    # Only join the line to the couple when both parents are recorded for every child.
    shared = len(partners) == 1 and all(
        child in graph[partners[0][0]].get("child", {}) for child, _ in children)
    focus = group(ui["couple"] if len(middle) == 2 else ui["profile"], "kin-focus", middle, marriage)
    child_row = group(ui["children"], "children", [
        f'<div class="kin-child">{render(*pair)}</div>' for pair in children])
    siblings = group(ui["siblingsOf"].format(name=short), "siblings",
                     [render(*pair) for pair in members(("sibling",))])
    others = "".join(group(ui[role], "other-kin", [render(*pair) for pair in members((role,))])
                     for role in relations if role not in (*PARENTS, "spouse", "sibling", "child"))
    if len(partners) > 1:
        others = group(ui["partners"], "other-kin", [render(*pair) for pair in partners]) + others
    layout = "kin-layout"
    if len(middle) == 2:
        layout += " paired" if shared else " separate"
    return (f'<section class="local-tree" data-line="{people[key]["line"]}">'
            f'<h2 class="small-head">{escape(ui["relatives"])}</h2><div class="{layout}">'
            f'{parent_row}{focus}{child_row}</div>{others}{siblings}</section>')
