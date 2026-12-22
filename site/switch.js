"use strict";

function updateLanguageLinks() {
  for (const a of document.querySelectorAll("a.lang")) {
    const target = new URL(a.href);
    target.search = location.search;
    target.searchParams.set("theme", document.documentElement.dataset.theme);
    target.hash = location.hash;
    a.href = target.href;
  }
}
updateLanguageLinks();
for (const event of ["pagechange", "exhibit", "close"]) {
  document.querySelector("#viewer").addEventListener(event, updateLanguageLinks);
}
window.addEventListener("hashchange", updateLanguageLinks);
document.querySelector("#theme").addEventListener("click", updateLanguageLinks);
