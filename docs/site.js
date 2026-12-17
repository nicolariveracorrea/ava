(() => {
  "use strict";

  const $ = (selector) => document.querySelector(selector);
  const POPULAR = ["eng", "spa", "rus", "bel", "ukr", "fra", "deu", "por", "ara", "zho", "jpn", "hin"];
  let catalog = [];
  let byId = new Map();
  let activeChip = "";

  function fold(value) {
    return String(value || "")
      .normalize("NFKD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLocaleLowerCase()
      .trim();
  }

  function label(item) {
    if (item.id === "eng") return "English · Inglés";
    if (item.id === "spa") return "Español · Spanish";
    if (item.id === "rus") return "Русский · Ruso · Russian";
    if (item.id === "bel") return "Беларуская · Bielorruso · Belarusian";
    if (item.id === "ukr") return "Українська · Ucraniano · Ukrainian";
    if (item.native && item.native !== item.name) return `${item.native} · ${item.name}`;
    return item.name;
  }

  function itemHtml(item) {
    const names = [];
    if (item.native && item.native !== item.name) names.push(item.name);
    if (item.es && item.es !== item.name && item.es !== item.native) names.push(item.es);
    if (!names.length && item.bcp47) names.push(item.bcp47);
    const sub = names.join(" · ");
    const safe = (text) => String(text).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
    return `<div class="lang-item"><strong>${safe(label(item))}</strong>${sub ? `<span>${safe(sub)}</span>` : ""}<small>${safe((item.code || item.id).toUpperCase())}${item.popular ? " · POPULAR" : ""}</small></div>`;
  }

  function render(items, total) {
    const box = $("#lang-results");
    const more = $("#lang-more");
    if (!box) return;
    if (!items.length) {
      box.innerHTML = `<p class="lang-more">No encontré ese idioma. Prueba con su nombre en inglés, su nombre nativo o su código ISO (ej. bel, ru, be).</p>`;
      if (more) more.textContent = "";
      return;
    }
    const shown = items.slice(0, 40);
    box.innerHTML = shown.map(itemHtml).join("");
    if (more) {
      more.textContent = total > shown.length
        ? `Mostrando ${shown.length} de ${total.toLocaleString("es-ES")} coincidencias. Afina la búsqueda para ver más.`
        : `${total.toLocaleString("es-ES")} coincidencia${total === 1 ? "" : "s"}.`;
    }
  }

  function doSearch() {
    const input = $("#lang-search");
    const query = fold(input ? input.value : "");
    if (!catalog.length) return;
    if (!query) {
      const items = POPULAR.map((id) => byId.get(id)).filter(Boolean);
      render(items, items.length);
      return;
    }
    const terms = query.split(/\s+/).filter(Boolean);
    const matches = catalog.filter((item) => {
      const haystack = fold(`${item.name} ${item.native} ${item.es} ${item.code} ${item.id}`);
      return terms.every((term) => haystack.includes(term));
    });
    render(matches, matches.length);
  }

  function renderChips() {
    const box = $("#lang-chips");
    if (!box) return;
    box.innerHTML = "";
    for (const id of POPULAR) {
      const item = byId.get(id);
      if (!item) continue;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "chip";
      button.textContent = item.native || item.name;
      button.title = item.name;
      button.addEventListener("click", () => {
        activeChip = activeChip === id ? "" : id;
        const input = $("#lang-search");
        if (input) input.value = activeChip ? (item.native || item.name) : "";
        document.querySelectorAll(".chip").forEach((chip) => chip.classList.toggle("active", activeChip && chip === button));
        doSearch();
      });
      if (activeChip === id) button.classList.add("active");
      box.appendChild(button);
    }
  }

  async function init() {
    const count = $("#catalog-count");
    try {
      const response = await fetch("languages.json");
      catalog = await response.json();
      byId = new Map(catalog.map((item) => [item.id, item]));
      if (count) count.textContent = catalog.length.toLocaleString("es-ES");
      const input = $("#lang-search");
      if (input) {
        let timer = null;
        input.addEventListener("input", () => {
          activeChip = "";
          document.querySelectorAll(".chip").forEach((chip) => chip.classList.remove("active"));
          clearTimeout(timer);
          timer = setTimeout(doSearch, 80);
        });
      }
      renderChips();
      const items = POPULAR.map((id) => byId.get(id)).filter(Boolean);
      render(items, items.length);
    } catch (error) {
      if (count) count.textContent = "7.923";
      const box = $("#lang-results");
      if (box) box.innerHTML = `<p class="lang-more">El buscador necesita servirse por HTTP (GitHub Pages). Abre la página publicada para probarlo.</p>`;
    }
  }

  function initPwa() {
    if ("serviceWorker" in navigator) {
      window.addEventListener("load", () => {
        navigator.serviceWorker.register("sw.js").catch(() => {});
      });
    }
    const button = $("#install-app");
    if (!button) return;
    let deferredPrompt = null;
    window.addEventListener("beforeinstallprompt", (event) => {
      event.preventDefault();
      deferredPrompt = event;
      button.hidden = false;
    });
    button.addEventListener("click", async () => {
      if (!deferredPrompt) {
        button.hidden = true;
        return;
      }
      deferredPrompt.prompt();
      try {
        await deferredPrompt.userChoice;
      } catch (error) {
        /* noop */
      }
      deferredPrompt = null;
      button.hidden = true;
    });
    window.addEventListener("appinstalled", () => {
      deferredPrompt = null;
      button.hidden = true;
    });
  }

  function ready() {
    init();
    initPwa();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", ready);
  else ready();
})();
