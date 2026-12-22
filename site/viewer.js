"use strict";

const ui = JSON.parse(document.querySelector("#strings").textContent);
const isRTL = ui.dir === "rtl";
const records = JSON.parse(document.querySelector("#records").textContent);
const dialog = document.querySelector("#viewer");
const stage = dialog.querySelector(".stage");
const tools = dialog.querySelector(".tools");
const panel = dialog.querySelector(".details-panel");
const modeButton = document.querySelector("#theme");
let active, page = 0, enlarged = false;

function format(template, vars) {
  return template.replace(/\{(\w+)\}/g, (_, key) => vars[key]);
}

// Isolate each Hebrew or Yiddish phrase from surrounding prose, including its
// internal punctuation. Keep punctuation that ends an English sentence outside.
const hebrewRuns = /[\u0590-\u05ff\ufb1d-\ufb4f]+(?:[ ,‘’'"״׳־\-–]*[\u0590-\u05ff\ufb1d-\ufb4f]+)*/gu;

function setContent(element, value) {
  element.dir = "auto";
  if (isRTL) {
    element.textContent = value;
    return;
  }
  element.replaceChildren();
  let end = 0;
  for (const match of value.matchAll(hebrewRuns)) {
    const start = match.index;
    const run = document.createElement("bdi");
    run.dir = "rtl";
    run.textContent = match[0];
    element.append(value.slice(end, start));
    end = start + match[0].length;
    // A quoted inscription and the following translation read on separate lines.
    if (!value.slice(0, start).trim() && /^[.!?](?:\s|$)/u.test(value.slice(end))) {
      run.className = "inscription";
      run.append(value[end++]);
    }
    element.append(run);
  }
  element.append(value.slice(end));
}

function node(tag, value = "", className = "") {
  const element = document.createElement(tag);
  setContent(element, value);
  if (className) element.className = className;
  return element;
}

function applyTheme(mode) {
  document.documentElement.dataset.theme = mode;
  const next = mode === "dark" ? ui.themeLight : ui.themeDark;
  modeButton.children[0].textContent = mode === "dark" ? "☼" : "☾";
  modeButton.children[1].textContent = next;
  modeButton.setAttribute("aria-label", format(ui.themeAction, {mode: next}));
  // Local files can have separate storage origins, even in the same folder.
  for (const link of document.querySelectorAll('a[href*=".html"]')) {
    const url = new URL(link.href);
    if (url.protocol !== location.protocol || url.host !== location.host) continue;
    url.searchParams.set("theme", mode);
    link.href = url.href;
  }
}
applyTheme(document.documentElement.dataset.theme || "dark");
modeButton.addEventListener("click", () => {
  const mode = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  try { localStorage.setItem("classic-archive-theme", mode); } catch {}
  applyTheme(mode);
  const url = new URL(location.href);
  url.searchParams.set("theme", mode);
  try { history.replaceState(null, "", url); } catch {}
});

function recordFields(value) {
  if (Array.isArray(value)) {
    const list = node("ul");
    for (const item of value) {
      const li = node("li");
      li.append(recordFields(item));
      list.append(li);
    }
    return list;
  }
  if (value && typeof value === "object") {
    const list = node("dl");
    for (const [field, entry] of Object.entries(value)) {
      if (entry === "" || entry === null) continue;
      const label = field.replaceAll("_", " ");
      list.append(node("dt", label), node("dd"));
      list.lastChild.append(recordFields(entry));
    }
    return list;
  }
  return node("span", String(value ?? ""));
}

function tool(label, text, action, disabled = false) {
  const button = node("button", text);
  button.type = "button";
  button.title = label;
  button.setAttribute("aria-label", label);
  button.disabled = disabled;
  button.onclick = action;
  return button;
}

function arrowTool(label, text, shortcut, action, disabled) {
  const button = tool(label, text, action, disabled);
  button.setAttribute("aria-keyshortcuts", shortcut);
  button.title += " (" + shortcut.replace("ArrowLeft", "←").replace("ArrowRight", "→") + ")";
  return button;
}

function toggleZoom() {
  enlarged = !enlarged;
  stage.classList.toggle("enlarged", enlarged);
  if (enlarged) dialog.dispatchEvent(new Event("exhibit-zoom"));
  const media = active.media[page];
  if (!media.parts) stage.querySelector("img").src = enlarged ? media.original : media.src;
  if (!enlarged) stage.scrollTo(0, 0);
  const btn = tools.querySelector(".zoom");
  const label = enlarged ? ui.fit : ui.zoom;
  btn.textContent = label;
  btn.setAttribute("aria-label", label);
  btn.title = label;
  btn.setAttribute("aria-pressed", String(enlarged));
}

function showReading(section, fields, pages, credit) {
  section.replaceChildren();
  if (credit) section.append(node("p", credit, "translation-credit"));
  section.append(recordFields(pages ? pages[page] : fields));
  if (pages && page + 1 < pages.length) {
    const label = format(ui.page, {n:page + 2, total:pages.length});
    const next = tool(label, label + (isRTL ? " ←" : " →"), () => {
      switchPage(page + 1);
      const summary = section.parentElement.querySelector("summary");
      summary.focus({preventScroll:true});
      summary.scrollIntoView({block:"start"});
    });
    next.className = "reading-next";
    section.append(next);
  }
}

function showTranslation(section) {
  const translation = active.translation;
  const credit = translation.excerpts ? ui.translatedExcerpts : ui.translatedFrom;
  showReading(section, translation.full || translation.excerpts, translation.pages, format(credit, translation));
}

function switchPage(index) {
  if (index < 0 || index >= active.media.length) return;
  const keepFocus = tools.contains(document.activeElement);
  const reading = [...panel.querySelectorAll("details[open] > .translation-text, details[open] > .transcript-page")]
    .find(el => el.getBoundingClientRect().bottom > panel.getBoundingClientRect().top);
  page = index;
  showMedia();
  if (active.translation?.pages) showTranslation(panel.querySelector(".translation-text"));
  if (active.transcript?.byPage) showReading(panel.querySelector(".transcript-page"), null, active.transcript.byPage);
  if ((active.translation?.pages || active.transcript?.byPage) && reading &&
      reading.getBoundingClientRect().top < panel.getBoundingClientRect().top) {
    reading.parentElement.scrollIntoView({block:"start"});
  }
  const selected = tools.querySelector('[aria-current="page"]');
  selected?.scrollIntoView({block:"nearest", inline:"nearest"});
  if (keepFocus) selected?.focus({preventScroll:true});
  dialog.dispatchEvent(new CustomEvent("pagechange"));
}

function scan(src, label) {
  const img = new Image();
  img.alt = label ? active.title + " · " + label : active.title;
  img.onerror = () => {
    const retry = tool(ui.retry, ui.retry, () => { img.src = src; retry.replaceWith(img); });
    img.replaceWith(retry);
  };
  img.src = src;
  img.onclick = toggleZoom;
  return img;
}

function pagePicker() {
  const picker = node("div", "", "pages");
  if (active.media.length > 6 || (active.attachments.length && active.media.length > 3)) {
    picker.classList.add("many");
  }
  picker.setAttribute("role", "group");
  picker.setAttribute("aria-label", ui.pages);
  active.media.forEach((item, index) => {
    const count = format(ui.page, {n:index + 1, total:active.media.length});
    const number = active.media[0].parts ? index : index + 1;
    const label = item.label || (item.pdf ? "PDF" : String(number));
    const button = tool(item.label || item.pdf ? label + " · " + count : count, "", () => switchPage(index));
    if (item.thumb) {
      const thumb = new Image();
      thumb.alt = "";
      thumb.src = item.thumb;
      button.append(thumb);
    }
    button.append(node("span", label));
    if (index === page) button.setAttribute("aria-current", "page");
    if (Math.abs(index - page) === 1) {
      const key = (index < page) !== isRTL ? "ArrowLeft" : "ArrowRight";
      button.setAttribute("aria-keyshortcuts", "Shift+" + key);
      button.title += key === "ArrowLeft" ? " (Shift+←)" : " (Shift+→)";
    }
    picker.append(button);
  });
  tools.append(picker);
}

function pdfLink(item, className) {
  const link = node("a", (item.label || ui.pdf) + " ↗", className);
  link.href = item.src;
  link.target = "_blank";
  link.rel = "noopener";
  return link;
}

function showMedia() {
  stage.replaceChildren();
  tools.replaceChildren();
  stage.classList.remove("enlarged");
  stage.scrollTo(0, 0);
  enlarged = false;
  const media = active.media[page];
  if (!media) {
    const extract = node("div", "", "paper-extract");
    extract.append(node("span", ui.noImage), node("h3", active.title));
    stage.append(extract);
    return;
  }
  if (media.audio) {
    const player = document.createElement("audio");
    player.controls = true;
    player.preload = "metadata";
    player.src = media.src;
    player.setAttribute("aria-label", media.label);
    stage.append(node("p", media.label), player);
  } else if (media.pdf) {
    stage.append(pdfLink(media, "pdf-link"));
  } else if (media.parts) {
    const excerpts = node("div", "", "excerpts");
    for (const part of media.parts) {
      const figure = node("figure");
      if (part.label) figure.append(node("figcaption", part.label));
      figure.append(scan(part.src, part.label));
      excerpts.append(figure);
    }
    stage.append(excerpts);
  } else {
    stage.append(scan(media.src, media.label));
  }
  if (active.media.length > 1) pagePicker();
  for (const pdf of active.attachments) tools.append(pdfLink(pdf, "pdf-shortcut"));
  if (!media.pdf && !media.audio) {
    const zoom = tool(ui.zoom, ui.zoom, toggleZoom);
    zoom.className = "zoom";
    tools.append(zoom);
  }
}

function familyContext(record) {
  const profiles = record.profiles || {};
  const current = location.pathname.split("/").pop().replace(/\.html$/, "");
  const line = node("p", "", "record-family");
  function profile(key) {
    const link = node("a", profiles[key]);
    link.href = key + ".html?theme=" + document.documentElement.dataset.theme;
    if (key === current) link.setAttribute("aria-current", "page");
    return link;
  }
  const keys = Object.keys(profiles);
  if (keys.includes(current)) keys.unshift(...keys.splice(keys.indexOf(current), 1));
  let remaining;
  if (record.connection) {
    const parts = record.connection.split(/\{([^{}]+)\}/);
    parts.forEach((part, i) => line.append(i % 2 ? profile(part) : part));
    remaining = keys.filter(key => !parts.includes(key));
  } else {
    if (!keys.length) return null;
    line.append(node("span", ui.linkedProfiles), " ");
    keys.slice(0, 3).forEach((key, i) => line.append(i ? ", " : "", profile(key)));
    remaining = keys.slice(3);
  }
  if (remaining.length) {
    const more = node("button", format(ui.moreProfiles, {n:remaining.length}));
    more.type = "button";
    more.onclick = () => {
      more.remove();
      const links = remaining.map(profile);
      if (record.connection) line.append(node("br"), node("span", ui.linkedProfiles), " ");
      links.forEach((link, i) => line.append(i || !record.connection ? ", " : "", link));
      links[0].focus();
    };
    line.append(more);
  }
  return line;
}

function openRecord(key, initialPage = 0) {
  if (!Object.hasOwn(records, key)) return;
  const record = records[key];
  const views = record.media.filter(item => !item.pdf);
  active = {
    ...record,
    media: views.length ? views : record.media,
    attachments: views.length ? record.media.filter(item => item.pdf) : []
  };
  page = Number.isInteger(initialPage) && initialPage >= 0 && initialPage < active.media.length ? initialPage : 0;
  setContent(dialog.querySelector("h2"), active.title);
  const body = panel.querySelector(".record-body");
  const date = node("p", active.date + " · " + active.type, "record-meta");
  body.replaceChildren(date);
  if (active.status) date.append(" · ", node("span", active.status, "state"));
  const family = familyContext(active);
  if (family) body.append(family);
  if (active.caption) body.append(node("p", active.caption, "museum-caption"));
  if (active.seeAlso) {
    const link = node("a", active.seeAlsoLabel, "see-also");
    const here = Object.hasOwn(records, active.seeAlso);
    link.href = (here ? "" : "documents.html") + "#doc-" + active.seeAlso;
    if (here) link.dataset.doc = active.seeAlso;
    body.append(link);
  }
  if (active.reading) body.append(node("p", active.reading));
  if (active.translation) {
    const translation = node("details");
    const section = node("div", "", "translation-text");
    section.lang = ui.lang;
    showTranslation(section);
    translation.append(node("summary", ui.translation), section);
    body.append(translation);
  }
  if (Object.keys(active.transcript || {}).length) {
    const transcript = node("details");
    transcript.open = !active.media.length;
    transcript.append(node("summary", ui.transcript));
    if (active.transcript.byPage) {
      const section = node("div", "", "transcript-page");
      showReading(section, null, active.transcript.byPage);
      transcript.append(section);
    } else {
      transcript.append(recordFields(active.transcript));
    }
    body.append(transcript);
  }
  const sources = node("details");
  sources.append(node("summary", ui.citation));
  if (active.source) sources.append(node("p", active.source));
  sources.append(node("p", active.citation, "citation"));
  for (const source of active.sources) {
    const link = node("a", source.label);
    link.href = source.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    sources.append(link);
  }
  body.append(sources);
  showMedia();
  const group = document.querySelector(`.record-row[data-doc="${key}"]`)?.closest(".doc-list");
  const listed = window.filteredRecords ?? [...(group || document).querySelectorAll(".record-row")].map(el => el.dataset.doc);
  const keys = listed.length ? (listed.includes(key) ? listed : [key]) : Object.keys(records);
  const position = keys.indexOf(key);
  const paging = dialog.querySelector(".record-nav");
  paging.replaceChildren(arrowTool(ui.previousRecord, (isRTL ? "→ " : "← ") + ui.previous, isRTL ? "ArrowRight" : "ArrowLeft", () => openRecord(keys[position-1]), position === 0),
    node("span", format(ui.documentPosition, {n:position+1, total:keys.length})),
    arrowTool(ui.nextRecord, ui.following + (isRTL ? " ←" : " →"), isRTL ? "ArrowLeft" : "ArrowRight", () => openRecord(keys[position+1]), position === keys.length-1));
  paging.hidden = keys.length < 2;
  if (!dialog.open) dialog.showModal();
  if (page) tools.querySelector('[aria-current="page"]')?.scrollIntoView({block:"nearest", inline:"nearest"});
  dialog.dispatchEvent(new CustomEvent("exhibit", {detail:key}));
  document.body.classList.add("dialog-open");
  panel.scrollTop = 0;
  dialog.querySelector(".dialog-grid").scrollTop = 0;
}

document.addEventListener("click", event => {
  const trigger = event.target.closest("[data-doc]");
  if (trigger) {
    event.preventDefault();
    openRecord(trigger.dataset.doc, Number(trigger.dataset.page || 0));
  }
});
dialog.querySelector("#dismiss").onclick = () => dialog.close();
dialog.addEventListener("close", () => {
  if (dialog.open) return;
  document.body.classList.remove("dialog-open");
  stage.replaceChildren();
});
dialog.addEventListener("click", event => {
  if (event.target === dialog) dialog.close();
});
document.addEventListener("keydown", event => {
  if (!dialog.open || enlarged || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
  if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
  if (document.activeElement?.closest("audio, input, textarea, select, [contenteditable]")) return;
  const shortcut = (event.shiftKey ? "Shift+" : "") + event.key;
  const button = dialog.querySelector(`button[aria-keyshortcuts="${shortcut}"]`);
  if (!button || button.disabled) return;
  event.preventDefault();
  button.click();
});

if (document.querySelector("#context") && location.hash.startsWith("#doc-")) openRecord(location.hash.slice(5));

const charts = document.querySelectorAll("[data-chart]");
if (charts.length) {
  const links = [...document.querySelectorAll(".line-filters a[data-filter]")];
  const lines = links.map(link => link.dataset.line).filter(Boolean);
  const requested = new URLSearchParams(location.search).get("line")?.split(",") || [];
  const selected = lines.filter(line => requested.includes(line));
  if (selected.length === lines.length) selected.length = 0;
  if (selected.length && ![...charts].some(c => c.dataset.chart === selected.join(","))) {
    selected.splice(1);
  }
  const key = selected.join(",") || "all";
  for (const chart of charts) chart.hidden = chart.dataset.chart !== key;
  for (const link of links) {
    const line = link.dataset.line;
    if (selected.includes(line) || link.dataset.filter === key) {
      link.setAttribute("aria-current", selected.length > 1 ? "true" : "page");
    }
    if (!line) continue;
    if (lines.length > 6) continue;
    link.title = ui.toggleLine;
    link.addEventListener("click", event => {
      if (!(event.metaKey || event.ctrlKey) || event.button !== 0) return;
      event.preventDefault();
      const next = selected.includes(line) ? selected.filter(item => item !== line)
        : lines.filter(item => item === line || selected.includes(item));
      const url = new URL(link.href);
      if (next.length && next.length < lines.length) url.searchParams.set("line", next.join(","));
      else url.searchParams.delete("line");
      location.assign(url.href.replaceAll("%2C", ","));
    });
  }
  const chart = document.querySelector(".tree-sheet:not([hidden])");
  const viewport = chart.closest(".tree-scroll");
  const width = parseFloat(chart.querySelector(".pedigree").style.width);
  const fitTree = () => {
    chart.style.zoom = Math.max(0.84, Math.min(1, viewport.clientWidth / width));
  };
  fitTree();
  new ResizeObserver(fitTree).observe(viewport);
  const subjects = chart.querySelectorAll(".tree-card.subject");
  document.querySelectorAll(".tree-jumps button").forEach((button, i) => {
    button.onclick = () => {
      viewport.scrollLeft = 0;
      viewport.scrollTop += subjects[i].getBoundingClientRect().top - viewport.getBoundingClientRect().top - viewport.clientHeight / 3;
    };
  });
  viewport.scrollLeft = 0;
  const parents = chart.querySelectorAll("[data-generation='1'] .tree-card");
  const first = selected.length && parents.length ? parents[0] : subjects[0];
  const top = first.getBoundingClientRect().top;
  if (selected.length === 2 && parents.length >= 2) {
    const center = (top + parents[1].getBoundingClientRect().bottom) / 2;
    const header = chart.querySelector(".generation-row").getBoundingClientRect().height;
    viewport.scrollTop += center - viewport.getBoundingClientRect().top - (viewport.clientHeight + header) / 2;
  } else {
    viewport.scrollTop += top - viewport.getBoundingClientRect().top - viewport.clientHeight / 4;
  }
}
