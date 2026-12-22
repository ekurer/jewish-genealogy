"""Build catalogue controls and profile details from optional project settings."""
from html import escape


def search_names(key, person, profile, terms_by_word):
    terms = [key.replace('-', ' '), person['name'], person.get('treeName', ''),
             person.get('maiden', ''), profile.get('hebrew', '')]
    terms.extend(a['name'] for a in person.get('aliases', []))
    terms.extend(terms_by_word[w] for w in key.split('-') if w in terms_by_word)
    return ' '.join(terms)


def portrait(key, docs, portraits, ui):
    item = portraits.get(key)
    if not item or item['document'] not in docs:
        return ''
    ident, index = item['document'], item['page'] - 1
    if docs[ident]['media'][0].get('parts'):
        index += 1
    media = docs[ident]['media'][index]
    x, y, w, h = item['crop']
    if not (0 <= x < x+w <= 1.001 and 0 <= y < y+h <= 1.001 and media['thumb']):
        raise ValueError(f'Invalid portrait for {key}')
    style = f'width:{100/w:.3f}%;height:{100/h:.3f}%;left:{-100*x/w:.3f}%;top:{-100*y/h:.3f}%'
    return (f'<button class="portrait" data-doc="{ident}" data-page="{index}" aria-label="{escape(ui["viewPhoto"])}">'
            f'<img alt="" src="{escape(media["src"])}" style="{style}"></button>')


def filters(docs, ui):
    options = "".join(f"<option>{escape(value)}</option>" for value in sorted({d["type"] for d in docs.values()}))
    return f"""<div class="catalogue-tools" role="search">
      <input id="query" type="search" dir="auto" aria-label="{ui['search']}" placeholder="{ui['search']}">
      <span class="catalogue-select"><select id="type" aria-label="{ui['allTypes']}"><option value="">{ui['allTypes']}</option>{options}</select></span>
      <span class="catalogue-select"><select id="decade" aria-label="{ui['allDecades']}"><option value="">{ui['allDecades']}</option></select></span>
      <button id="photos" aria-pressed="false">{ui['photos']}</button><button id="reset">{ui['reset']}</button>
    </div>"""
