"use strict";

function fold(text) {
  return text.toLowerCase().normalize("NFKD").replace(/\p{M}/gu, "")
    .replaceAll("ß", "ss").replaceAll("ł", "l").replace(/['’׳"]/g, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
}

function findPeople(input) {
  const box = document.querySelector("#matches");
  const people = [...document.querySelectorAll("[data-names]")].map(link => [link, fold(link.dataset.names)]);
  function show() {
    const query = fold(input.value);
    box.hidden = !query;
    if (!query) return;
    const terms = query.split(" ");
    const matches = people.filter(([, text]) => terms.every(t => text.includes(t)));
    box.replaceChildren(...matches.map(([link]) => link.cloneNode(true)));
    if (!matches.length) box.textContent = (ui.noNames || "No matching names");
  }
  input.addEventListener("input", show);
  input.addEventListener("focus", show);
  input.addEventListener("keydown", event => {
    if (box.hidden) return;
    if (event.key === "Enter") box.querySelector("a")?.click();
    if (event.key === "ArrowDown") {
      event.preventDefault();
      box.querySelector("a")?.focus();
    }
  });
  input.parentElement.addEventListener("keydown", event => {
    if (event.key === "Escape") {
      input.focus();
      box.hidden = true;
    }
  });
  input.parentElement.addEventListener("focusout", event => {
    if (!input.parentElement.contains(event.relatedTarget)) box.hidden = true;
  });
}

function filterDocuments(input) {
  const type = document.querySelector("#type");
  const decade = document.querySelector("#decade");
  const photos = document.querySelector("#photos");
  const families = [...document.querySelectorAll(".catalogue-families button")];
  const requested = new URLSearchParams(location.search).get("family");
  let family = families.find(button => button.dataset.family === requested)?.dataset.family || "";
  const heading = document.querySelector(".doc-list h2");
  heading.setAttribute("aria-live", "polite");
  const groups = [...document.querySelectorAll(".decade")];
  const rows = groups.flatMap(group => {
    const period = group.querySelector("h3").textContent;
    decade.add(new Option(period, period));
    return [...group.querySelectorAll(".record-row")].map(row => {
      const doc = records[row.dataset.doc];
      const text = fold([doc.date, doc.title, doc.catalogueTitle, doc.names?.join(" "), doc.caption, doc.reading,
        doc.connection, doc.citation, JSON.stringify(doc.transcript), JSON.stringify(doc.translation || {})].join(" "));
      if (doc.photo) {
        const thumb = new Image();
        thumb.alt = "";
        thumb.loading = "lazy";
        thumb.src = doc.media.find(m => m.thumb).thumb;
        row.prepend(thumb);
      }
      return {row, doc, period, text};
    });
  });
  function update() {
    for (const button of families) button.setAttribute("aria-pressed", String(button.dataset.family === family));
    const terms = fold(input.value).split(" ");
    const gallery = photos.getAttribute("aria-pressed") === "true";
    const keys = [];
    document.querySelector(".doc-list").classList.toggle("gallery", gallery);
    for (const {row, doc, period, text} of rows) {
      row.hidden = (family && !doc.families.includes(family)) ||
        (gallery && !doc.photo) || (type.value && type.value !== doc.type) ||
        (decade.value && period !== decade.value) || !terms.every(term => text.includes(term));
      if (!row.hidden) keys.push(row.dataset.doc);
    }
    for (const group of groups) group.hidden = !group.querySelector(".record-row:not([hidden])");
    window.filteredRecords = keys;
    heading.textContent = !keys.length ? (ui.noMatches || "No matches. Try another search or reset the filters.") :
      keys.length === rows.length ? ui.timeline + " · " + rows.length :
      (gallery ? (ui.photos || "Photographs") : (ui.documents || "Documents")) + " · " + keys.length + " " + (ui.of || "of") + " " + rows.length;
  }
  function chooseFamily(value) {
    family = value;
    update();
    const url = new URL(location.href);
    if (family) url.searchParams.set("family", family);
    else url.searchParams.delete("family");
    history.replaceState(history.state, "", url);
    if (typeof updateLanguageLinks === "function") updateLanguageLinks();
  }
  for (const button of families) button.onclick = () => chooseFamily(button.dataset.family);
  input.oninput = update;
  decade.onchange = update;
  type.onchange = () => {
    const gallery = type.value === ui.types.photo;
    photos.setAttribute("aria-pressed", String(gallery));
    if (gallery) type.value = "";
    update();
  };
  photos.onclick = () => {
    type.value = "";
    photos.setAttribute("aria-pressed", String(photos.getAttribute("aria-pressed") !== "true"));
    update();
  };
  document.querySelector("#reset").onclick = () => {
    input.value = type.value = decade.value = "";
    photos.setAttribute("aria-pressed", "false");
    chooseFamily("");
    input.focus();
  };
  window.addEventListener("pageshow", update);
  update();
}

const personSearch = document.querySelector("#find-person");
if (personSearch) findPeople(personSearch);
const documentSearch = document.querySelector("#query");
if (documentSearch) filterDocuments(documentSearch);

const memorial = document.querySelector(".remembrance");
if (memorial) {
  function showFamily() {
    const target = document.getElementById(location.hash.slice(1));
    const section = target?.closest(".remembrance section") || memorial.querySelector("section");
    for (const list of memorial.querySelectorAll("section")) list.hidden = list !== section;
    for (const link of memorial.querySelectorAll("nav a")) {
      if (link.hash === "#" + section?.id) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    }
    if (target?.matches(".remembrance article")) target.scrollIntoView();
  }
  window.addEventListener("hashchange", showFamily);
  showFamily();
}

let currentKey;
function saveLink() {
  // A new detail view must not change the page numbers in shared links.
  const number = active.media[0]?.parts ? page : page + 1;
  const hash = "#doc-" + currentKey + (page ? "/" + number : "");
  if (hash === location.hash) return;
  const replace = location.hash.startsWith("#doc-");
  history[replace ? "replaceState" : "pushState"](replace ? history.state : {exhibit:true}, "", hash);
}
const mergedRecords = new Map(Object.entries(ui.mergedRecords || {}));
// Bookmarks can still point to the profile that used to display the exhibit.
const movedRecords = new Map(Object.entries(ui.movedRecords || {}));
function followLink() {
  const [, id, pageNumber] = location.hash.match(/^#doc-([a-z0-9-]+)(?:\/(\d+))?$/) || [];
  const redirect = mergedRecords.get(pageNumber ? id + "/" + pageNumber : id) ?? mergedRecords.get(id);
  const [key, number] = redirect ? redirect.split("/") : [id, pageNumber];
  if (Object.hasOwn(records, key)) {
    const offset = records[key].media[0]?.parts ? 0 : 1;
    openRecord(key, number ? Number(number) - offset : 0);
  }
  else if (movedRecords.has(key)) {
    const target = new URL(movedRecords.get(key) + ".html", location.href);
    if (target.pathname !== location.pathname) {
      target.search = location.search;
      target.hash = location.hash;
      location.replace(target.href);
    }
  }
  else if (dialog.open) dialog.close();
}
dialog.addEventListener("exhibit", event => {
  currentKey = event.detail;
  saveLink();
});
dialog.addEventListener("pagechange", saveLink);
dialog.addEventListener("close", () => {
  if (dialog.open || !location.hash.startsWith("#doc-")) return;
  if (history.state?.exhibit) history.back();
  else history.replaceState(null, "", location.href.split("#")[0]);
});
window.addEventListener("hashchange", followLink);
followLink();
