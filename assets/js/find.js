/* Find a tool: instant search and filters over every product. Plain JS. */
(function () {
  "use strict";
  var list = document.getElementById("find-list");
  if (!list) return;
  var items = Array.prototype.slice.call(list.querySelectorAll("[data-find]"));
  var q = document.getElementById("find-q"), price = document.getElementById("find-price");
  var cat = document.getElementById("find-cat"), where = document.getElementById("find-where");
  var tryBox = document.getElementById("find-try"), count = document.getElementById("find-count");
  var empty = document.getElementById("find-empty"), form = document.querySelector("[data-find-form]");
  var SYN = { spreadsheet: "sheet", excel: "excel", cv: "resume", workflow: "n8n", scrape: "apify", rag: "chunk", pdfs: "pdf", links: "link", invoices: "invoice", budgets: "budget" };
  items.forEach(function (el, i) {
    el._i = i;
    el._name = el.getAttribute("data-name");
    el._what = el.getAttribute("data-what");
    el._hay = el.getAttribute("data-search");
    el._words = el._hay.split(/[^\p{L}\p{N}]+/u).filter(function (w) { return w.length > 2; });
  });
  function close(a, b) { // edit distance <= 1
    if (Math.abs(a.length - b.length) > 1) return false;
    var i = 0, j = 0, d = 0;
    while (i < a.length && j < b.length) {
      if (a[i] === b[j]) { i++; j++; continue; }
      if (++d > 1) return false;
      if (a.length > b.length) i++; else if (b.length > a.length) j++; else { i++; j++; }
    }
    return d + (a.length - i) + (b.length - j) <= 1;
  }
  function score(el, toks) {
    var s = 0;
    for (var k = 0; k < toks.length; k++) {
      var t = toks[k];
      if (el._name.indexOf(t) !== -1) s += (el._name.indexOf(t) === 0 || el._name.indexOf(" " + t) !== -1) ? 9 : 6;
      else if (el._what.indexOf(t) !== -1) s += 3;
      else if (el._hay.indexOf(t) !== -1) s += 1;
      else if (t.length >= 3 && el._words.some(function (w) { return close(t, w.slice(0, t.length + 1)) || close(t, w); })) s += 0.5;
      else return -1;
    }
    return s;
  }
  function apply(push) {
    var raw = (q.value || "").toLowerCase().trim();
    var toks = raw.split(/\s+/).filter(Boolean).map(function (t) { return SYN[t] || t; });
    var shown = [];
    items.forEach(function (el) {
      var ok = true;
      if (price.value === "free" && el.getAttribute("data-free") !== "1") ok = false;
      if (price.value === "paid" && el.getAttribute("data-paid") !== "1") ok = false;
      if (cat.value && el.getAttribute("data-cat") !== cat.value) ok = false;
      if (where.value && (" " + el.getAttribute("data-places") + " ").indexOf(" " + where.value + " ") === -1) ok = false;
      if (tryBox.checked && el.getAttribute("data-try") !== "1") ok = false;
      var sc = ok ? (toks.length ? score(el, toks) : 0) : -1;
      el._score = sc;
      el.hidden = sc < 0;
      if (sc >= 0) shown.push(el);
    });
    shown.sort(function (a, b) { return (b._score - a._score) || (a._i - b._i); });
    var frag = document.createDocumentFragment();
    shown.forEach(function (el) { frag.appendChild(el); });
    items.forEach(function (el) { if (el.hidden) frag.appendChild(el); });
    list.appendChild(frag);
    var filtered = toks.length || price.value || cat.value || where.value || tryBox.checked;
    count.textContent = filtered ? shown.length + " of " + items.length + " items" : items.length + " items";
    empty.hidden = shown.length !== 0;
    if (push !== false && window.history && history.replaceState) {
      var p = new URLSearchParams();
      if (raw) p.set("q", raw);
      if (price.value) p.set("price", price.value);
      if (cat.value) p.set("cat", cat.value);
      if (where.value) p.set("where", where.value);
      if (tryBox.checked) p.set("try", "1");
      var qs = p.toString();
      history.replaceState(null, "", location.pathname + (qs ? "?" + qs : ""));
    }
  }
  var params = new URLSearchParams(location.search);
  q.value = params.get("q") || "";
  price.value = params.get("price") || "";
  cat.value = params.get("cat") || "";
  where.value = params.get("where") || "";
  tryBox.checked = params.get("try") === "1";
  [q].forEach(function (el) { el.addEventListener("input", apply); });
  [price, cat, where, tryBox].forEach(function (el) { el.addEventListener("change", apply); });
  form.addEventListener("submit", function (ev) { ev.preventDefault(); apply(); var first = list.querySelector("[data-find]:not([hidden]) a"); if (first && ev.submitter === undefined) first.focus(); });
  apply(false);
  if (!q.value && window.matchMedia("(min-width: 760px)").matches) q.focus({ preventScroll: true });
})();
