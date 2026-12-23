/* Filter and search tool cards. No dependencies. */
(function () {
  var search = document.getElementById("tool-search");
  var chips = document.querySelectorAll("[data-filter]");
  var cards = document.querySelectorAll("[data-tool-card]");
  var empty = document.getElementById("filter-empty");
  if (!cards.length) return;

  var activeCat = "all";
  var query = "";

  function norm(s) {
    return (s || "").toLowerCase().replace(/\s+/g, " ").trim();
  }

  function apply() {
    var shown = 0;
    cards.forEach(function (card) {
      var cat = card.getAttribute("data-category") || "";
      var hay = card.getAttribute("data-search") || "";
      var catOk = activeCat === "all" || cat === activeCat;
      var qOk = !query || hay.indexOf(query) !== -1;
      var on = catOk && qOk;
      card.hidden = !on;
      if (on) shown += 1;
    });
    if (empty) empty.hidden = shown !== 0;
  }

  if (search) {
    search.addEventListener("input", function () {
      query = norm(search.value);
      apply();
    });
  }

  chips.forEach(function (chip) {
    chip.addEventListener("click", function (ev) {
      ev.preventDefault();
      activeCat = chip.getAttribute("data-filter") || "all";
      chips.forEach(function (c) {
        var on = c === chip;
        c.classList.toggle("is-active", on);
        if (c.tagName === "BUTTON") c.setAttribute("aria-pressed", on ? "true" : "false");
      });
      apply();
    });
  });
})();

/* Press / to search. Shows a public deal only between its real start and end dates. */
(function () {
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "/" || ev.ctrlKey || ev.metaKey || ev.altKey) return;
    var t = ev.target, tag = t && t.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (t && t.isContentEditable)) return;
    var box = document.getElementById("find-q") || document.getElementById("tool-search");
    ev.preventDefault();
    if (box) { box.focus(); return; }
    var link = document.querySelector("[data-find-link]");
    if (link) location.href = link.href;
  });
  /* Consumer money-template promos (e.g. NEWYEAR27) never show on developer pages. */
  if (/^\/(?:(?:de|es|fr|ja|pt|zh)\/)?(?:tools|guides|agents|mcp|api)(?:\/|$)/.test(location.pathname)) return;
  var strip = document.querySelector("[data-deals]");
  if (!strip) return;
  var deals = [];
  try { deals = JSON.parse(strip.querySelector("[data-deals-json]").textContent); } catch (e) { return; }
  var now = Date.now();
  for (var i = 0; i < deals.length; i++) {
    var d = deals[i];
    if (now >= Date.parse(d.start) && now <= Date.parse(d.end)) {
      var p = strip.querySelector("[data-deal-text]");
      p.textContent = d.text + " ";
      (d.links || []).forEach(function (l, j) {
        var a = document.createElement("a");
        a.href = l[1]; a.textContent = l[0];
        if (j) p.appendChild(document.createTextNode(" · "));
        p.appendChild(a);
      });
      strip.hidden = false;
      break;
    }
  }
})();
