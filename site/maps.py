"""Render dated places against bundled public-domain Natural Earth outlines."""
import json
import math
from html import escape
from pathlib import Path

RINGS = json.loads(Path(__file__).with_name("outlines.json").read_text())["rings"]
WIDTH, HEIGHT = 460, 242


def clip(points, axis, bound, sign):
    if not points:
        return []
    out = []
    a = points[-1]
    for b in points:
        before = sign * (a[axis] - bound) >= 0
        after = sign * (b[axis] - bound) >= 0
        if before != after:
            f = (bound - a[axis]) / (b[axis] - a[axis])
            out.append([a[i] + f * (b[i] - a[i]) for i in (0, 1)])
        if after:
            out.append(b)
        a = b
    return out


def map_svg(events, locations, ui):
    located = [e for e in events if "lat" in locations[e["place"]]]
    if not located:
        return ""
    def coords(event):
        p = locations[event["place"]]
        return p["lon"], p["lat"]
    longs, lats = zip(*(coords(e) for e in located))
    lon = (min(longs) + max(longs)) / 2
    lat = (min(lats) + max(lats)) / 2
    ratio = math.cos(math.radians(lat))
    scale = min((WIDTH - 96) / max(11, (max(longs) - min(longs)) * ratio),
                (HEIGHT - 85) / max(8, max(lats) - min(lats)))
    def xy(x, y):
        return WIDTH / 2 + (x - lon) * scale * ratio, HEIGHT / 2 - (y - lat) * scale
    world = []
    bounds = [(0, lon - WIDTH / (2 * scale * ratio), 1), (0, lon + WIDTH / (2 * scale * ratio), -1),
              (1, lat - HEIGHT / (2 * scale), 1), (1, lat + HEIGHT / (2 * scale), -1)]
    for ring in RINGS:
        polygon = ring
        for axis, bound, sign in bounds:
            polygon = clip(polygon, axis, bound, sign)
        if len(polygon) >= 3:
            world.append("M" + "L".join("%.1f,%.1f" % xy(*point) for point in polygon) + "Z")
    svg = [f'<svg class="route-map" viewBox="0 0 {WIDTH} {HEIGHT}" aria-label="{escape(ui["map"])}">',
           '<defs><marker id="direction" viewBox="0 0 8 8" refX="4" refY="4" markerWidth="4" markerHeight="4" orient="auto"><path class="arrow" d="M1 0L8 4L1 8Z"/></marker></defs>',
           f'<path class="countries" d="{"".join(world)}"/>']
    # Unlocated events interrupt a route. A line must have two documented endpoints.
    last = None
    for event in events:
        if "lat" not in locations[event["place"]]:
            last = None
            continue
        x,y = xy(*coords(event))
        if last:
            a,b = last
            bend = min(34, math.hypot(x-a,y-b)*.19)
            style = "arc uncertain" if event.get("level") or previous.get("level") else "arc"
            cx,cy = (a+x)/2, (b+y)/2-bend
            midx,midy = (a+2*cx+x)/4, (b+2*cy+y)/4
            svg.append(f'<path class="{style}" marker-mid="url(#direction)" d="M{a:.1f},{b:.1f}'
                       f' Q{(a+cx)/2:.1f},{(b+cy)/2:.1f} {midx:.1f},{midy:.1f}'
                       f' Q{(x+cx)/2:.1f},{(y+cy)/2:.1f} {x:.1f},{y:.1f}"/>')
        last, previous = (x,y), event

    stops = {}
    for e in located:
        stops.setdefault(e["place"], []).append(e)
    occupied = []
    for visits in stops.values():
        x, y = xy(*coords(visits[0]))
        occupied.append((x-5, y-5, x+5, y+5))
    labels = []
    for name, visits in stops.items():
        event = visits[0]
        x, y = xy(*coords(event))
        years = ", ".join(dict.fromkeys(e["year"] for e in visits))
        label = f"{name} · {years}"
        width = min(WIDTH-4, max(46, len(label)*6.55 + 9))
        # Prefer nearby labels. Dense endpoints share the map, so try further rows.
        candidates = []
        for dy in (-12, 19, -31, 38, -50, 57, -69, 76, -88, 95):
            for start in (x+7, x-width-7, x-width/2):
                left = max(3, min(WIDTH-width-3, start))
                top = max(3, min(HEIGHT-18, y+dy-11))
                box = (left,top,left+width,top+15)
                overlap = sum(max(0,min(box[2],r)-max(left,l))*max(0,min(box[3],b)-max(top,t))
                              for l,t,r,b in occupied)
                distance = math.hypot(max(left-x, x-left-width, 0), y-top-7)
                candidates.append((overlap*100 + distance + abs(left-start)*.1, box))
        _, (left,top,right,bottom) = min(candidates)
        occupied.append((left-2,top-2,right+2,bottom+2))
        anchor = escape(event.get("document",""))
        title = escape(label)
        tag = f'<a href="#doc-{anchor}" data-doc="{anchor}" aria-label="{title}">' if anchor else '<g>'
        svg.append(f'<path class="leader" d="M{x:.1f},{y:.1f}L{max(left,min(right,x)):.1f},{top+7:.1f}"/>')
        labels.extend([tag, f'<title>{title}</title>',
                    f'<circle class="stop" cx="{x:.1f}" cy="{y:.1f}" r="3.7"/>',
                    f'<rect class="map-label" x="{left:.1f}" y="{top:.1f}" width="{width:.1f}" height="15" rx="3"/>',
                    f'<text x="{left+3:.1f}" y="{top+11.7:.1f}">{escape(label)}</text>',
                    '</a>' if anchor else '</g>'])
    return "".join(svg + labels) + "</svg>"


def places_panel(events, locations, ui):
    if not events:
        return ""
    rows = []
    for event in events:
        label = f'{escape(event["place"])} <span>· {escape(event["year"])}</span>'
        detail = f'<small>{escape(ui[event["level"]])}</small>' if event.get("level") else ""
        if "document" in event:
            key = escape(event["document"])
            place = f'<a href="#doc-{key}" data-doc="{key}">{label}</a>'
        else:
            place = label
        rows.append(f'<li>{place}{detail}</li>')
    chart = map_svg(events, locations, ui) if len(events)>1 else ""
    itinerary = f'<ol class="stops">{"".join(rows)}</ol>'
    if chart:
        itinerary = f'<details class="itinerary"><summary>{escape(ui["itinerary"])}</summary>{itinerary}</details>'
    return f'<section class="places-panel"><h2 class="small-head">{escape(ui["places"])}</h2>{chart}{itinerary}</section>'
