/* Page logic for /tools/llms-txt/. All user text is put on the page with textContent
   or form values, never with innerHTML. Nothing is uploaded. */
(function () {
  "use strict";
  var C = window.LlmsTxtCore;
  if (!C) return;
  var $ = function (id) { return document.getElementById(id); };

  var SAMPLE_CLEAN = [
    "# Acme Docs",
    "",
    "> Acme Docs is the developer documentation for the Acme API: guides, API reference, and examples.",
    "",
    "Base URL: https://docs.acme.example/",
    "",
    "Acme is a REST API. Every request needs an API key in the Authorization header.",
    "",
    "## Getting started",
    "",
    "- [Quickstart](quickstart.md): Install the SDK and make your first API call",
    "- [Authentication](auth.md): Create an API key and sign requests",
    "",
    "## API reference",
    "",
    "- [Users](api/users.md): Create, read, update and delete users",
    "- [Webhooks](api/webhooks.md): Event types and signature checks",
    "",
    ""
  ].join("\n");

  var SAMPLE_MESSY = [
    "Welcome to Acme",
    "#Acme Docs",
    "",
    "Some intro text.   ",
    "",
    "> Short summary of Acme.",
    "",
    "##Guides",
    "* [Quickstart] (https://docs.acme.example/quickstart.md) Install the SDK",
    "- https://docs.acme.example/auth.md",
    "+ [Quickstart again](https://docs.acme.example/quickstart.md)",
    "- [Pricing](http://acme.example/pricing)",
    "- [Broken](https://docs.acme.example/broken.md: missing bracket",
    "",
    "## Optional",
    "- [Changelog](https://docs.acme.example/changelog.md)",
    "",
    "## API",
    "- [Users](https://docs.acme.example/api/users.md): User endpoints",
    ""
  ].join("\n");

  var SAMPLE_SITEMAP = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    "  <url><loc>https://acme.example/</loc></url>",
    "  <url><loc>https://acme.example/about/</loc></url>",
    "  <url><loc>https://acme.example/docs/</loc></url>",
    "  <url><loc>https://acme.example/docs/quickstart/</loc></url>",
    "  <url><loc>https://acme.example/docs/auth/</loc></url>",
    "  <url><loc>https://acme.example/guides/deploy-to-production/</loc></url>",
    "  <url><loc>https://acme.example/api/</loc></url>",
    "  <url><loc>https://acme.example/api/webhooks/</loc></url>",
    "  <url><loc>https://acme.example/blog/why-we-built-acme/</loc></url>",
    "  <url><loc>https://acme.example/logo.png</loc></url>",
    "</urlset>"
  ].join("\n");

  function fmt(n) { return Number(n || 0).toLocaleString("en-US"); }

  function setStatus(el, msg) { if (el) el.textContent = msg; }

  function copyText(text, btn, statusEl) {
    function done(ok) {
      setStatus(statusEl, ok ? "Copied to your clipboard." : "Could not copy. Select the text and copy it by hand.");
      if (btn && ok) { var s = btn.querySelector("span") || btn; var old = s.textContent; s.textContent = "Copied"; setTimeout(function () { s.textContent = old; }, 1500); }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(fallbackCopy(text)); });
    } else done(fallbackCopy(text));
  }
  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.left = "-9999px";
    document.body.appendChild(ta); ta.select();
    var ok = false; try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    document.body.removeChild(ta); return ok;
  }
  function download(text, name) {
    var blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = name;
    document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }
  function readFile(input, cb) {
    var f = input.files && input.files[0];
    if (!f) return;
    if (f.size > 5 * 1024 * 1024) { cb(null, "That file is over 5 MB. Paste the text instead."); return; }
    var r = new FileReader();
    r.onload = function () { cb(String(r.result || ""), null, f.name); };
    r.onerror = function () { cb(null, "Could not read that file."); };
    r.readAsText(f);
  }

  /* ---------- tabs ---------- */
  var tabs = Array.prototype.slice.call(document.querySelectorAll("[role=tab]"));
  function selectTab(tab, focus) {
    tabs.forEach(function (t) {
      var on = t === tab;
      t.setAttribute("aria-selected", on ? "true" : "false");
      t.tabIndex = on ? 0 : -1;
      var p = $(t.getAttribute("aria-controls"));
      if (p) p.hidden = !on;
    });
    if (focus) tab.focus();
    try { history.replaceState(null, "", tab.id === "tab-generate" ? "#generate" : "#validate"); } catch (e) {}
  }
  tabs.forEach(function (t, i) {
    t.addEventListener("click", function () { selectTab(t); });
    t.addEventListener("keydown", function (ev) {
      if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") { ev.preventDefault(); selectTab(tabs[(i + (ev.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length], true); }
    });
  });
  if (location.hash === "#generate" && $("tab-generate")) selectTab($("tab-generate"));

  /* ---------- validate ---------- */
  var vIn = $("v-input"), vStatus = $("v-status"), vResults = $("v-results");
  var lastReport = "";

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  var LEVEL_LABEL = { error: "Error", warn: "Warning", info: "Tip", pass: "Pass" };

  function renderResults(res) {
    while (vResults.firstChild) vResults.removeChild(vResults.firstChild);
    vResults.hidden = false;
    var head = el("div", "lt-score");
    var num = el("div", "lt-score-num lt-s-" + (res.score >= 90 ? "good" : res.score >= 70 ? "ok" : res.score >= 40 ? "mid" : "bad"));
    num.appendChild(el("span", "lt-score-big", String(res.score)));
    num.appendChild(el("span", "lt-score-of", "/100"));
    head.appendChild(num);
    var meta = el("div", "lt-score-meta");
    meta.appendChild(el("p", "lt-grade", res.grade));
    meta.appendChild(el("p", "lt-counts", res.errors + " error" + (res.errors === 1 ? "" : "s") + ", " + res.warnings + " warning" + (res.warnings === 1 ? "" : "s") + ", " + res.infos + " tip" + (res.infos === 1 ? "" : "s")));
    var st = res.stats;
    meta.appendChild(el("p", "lt-stats", "About " + fmt(st.tokens) + " tokens (rough estimate) · " + fmt(st.bytes) + " bytes · " + fmt(st.words) + " words · " + fmt(st.links) + " links · " + st.h2 + " sections"));
    head.appendChild(meta);
    vResults.appendChild(head);

    var list = el("ul", "lt-checks");
    res.issues.forEach(function (is) {
      var li = el("li", "lt-check lt-" + is.level);
      li.appendChild(el("span", "lt-badge", LEVEL_LABEL[is.level] || is.level));
      li.appendChild(el("span", "lt-line", is.line ? "Line " + is.line : "File"));
      li.appendChild(el("span", "lt-msg", is.message));
      list.appendChild(li);
    });
    res.passes.forEach(function (p) {
      var li = el("li", "lt-check lt-pass");
      li.appendChild(el("span", "lt-badge", "Pass"));
      li.appendChild(el("span", "lt-line", ""));
      li.appendChild(el("span", "lt-msg", p));
      list.appendChild(li);
    });
    vResults.appendChild(list);

    if (res.stats.sections.length) {
      var det = el("details", "lt-sections");
      det.appendChild(el("summary", "", "Sections found (" + res.stats.sections.length + ")"));
      var ul = el("ul");
      res.stats.sections.forEach(function (s) { ul.appendChild(el("li", "", (s.title || "(no name)") + " · line " + s.line + " · " + s.links + " link" + (s.links === 1 ? "" : "s"))); });
      det.appendChild(ul);
      vResults.appendChild(det);
    }

    var rep = ["llms.txt check: score " + res.score + "/100 (" + res.grade + ")", res.errors + " errors, " + res.warnings + " warnings, " + res.infos + " tips", "About " + st.tokens + " tokens"];
    res.issues.forEach(function (is) { rep.push((LEVEL_LABEL[is.level] || is.level) + (is.line ? " line " + is.line : "") + ": " + is.message); });
    res.passes.forEach(function (p) { rep.push("Pass: " + p); });
    lastReport = rep.join("\n") + "\n";
  }

  function runValidate() {
    var res = C.validate(vIn.value);
    renderResults(res);
    setStatus(vStatus, "Checked. Score " + res.score + " out of 100.");
    return res;
  }

  if (vIn) {
    $("v-run").addEventListener("click", runValidate);
    vIn.addEventListener("keydown", function (ev) { if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") { ev.preventDefault(); runValidate(); } });
    $("v-sample").addEventListener("click", function () { vIn.value = SAMPLE_CLEAN; runValidate(); });
    $("v-messy").addEventListener("click", function () { vIn.value = SAMPLE_MESSY; runValidate(); });
    $("v-clear").addEventListener("click", function () { vIn.value = ""; vResults.hidden = true; setStatus(vStatus, "Cleared."); vIn.focus(); });
    $("v-file").addEventListener("change", function () {
      readFile(this, function (text, err, name) {
        if (err) { setStatus(vStatus, err); return; }
        vIn.value = text; runValidate(); setStatus(vStatus, "Loaded " + name + ". Score " + C.validate(text).score + " out of 100.");
      });
      this.value = "";
    });
    $("v-fix").addEventListener("click", function () {
      if (!vIn.value.trim()) { setStatus(vStatus, "Paste an llms.txt file first."); return; }
      var before = C.validate(vIn.value).score;
      var fx = C.autoFix(vIn.value);
      if (!fx.changes.length) { runValidate(); setStatus(vStatus, "Nothing to auto-fix. Any remaining issues need a human choice."); return; }
      vIn.value = fx.text;
      var res = runValidate();
      var box = el("div", "lt-fixed");
      box.appendChild(el("p", "", "Auto-fix made " + fx.changes.length + " kind" + (fx.changes.length === 1 ? "" : "s") + " of change. Score went from " + before + " to " + res.score + "."));
      var ul = el("ul");
      fx.changes.forEach(function (c) { ul.appendChild(el("li", "", c)); });
      box.appendChild(ul);
      vResults.insertBefore(box, vResults.firstChild);
      setStatus(vStatus, "Auto-fix done. Score " + res.score + " out of 100. Check the text before you publish it.");
    });
    $("v-copy").addEventListener("click", function () { copyText(vIn.value, this, vStatus); });
    $("v-download").addEventListener("click", function () { download(vIn.value, "llms.txt"); });
    $("v-report").addEventListener("click", function () { if (!lastReport) runValidate(); copyText(lastReport, this, vStatus); });
    // Show a result right away using the clean example.
    vIn.value = SAMPLE_CLEAN;
    runValidate();
  }

  /* ---------- generate ---------- */
  var gSrc = $("g-source"), gOut = $("g-output"), gStatus = $("g-status");
  function runGenerate() {
    var src = gSrc.value;
    var entries = [], warn = [], note = "";
    var trimmed = src.trim();
    if (!trimmed) { gOut.value = ""; setStatus(gStatus, "Paste a sitemap.xml or a list of URLs first."); $("g-meta").textContent = ""; return; }
    if (/<\s*(\w+:)?(urlset|sitemapindex|loc)\b/i.test(trimmed)) {
      var sm = C.parseSitemap(trimmed);
      entries = sm.urls.map(function (u) { return { url: u }; });
      if (sm.isIndex) note = "This is a sitemap index, so the links are other sitemaps. Paste those sitemaps' contents to list pages. ";
      if (!entries.length) { setStatus(gStatus, "No <loc> URLs found in that sitemap."); return; }
    } else {
      var p = C.parseUrlList(src);
      entries = p.entries; warn = p.warnings;
      if (!entries.length) { setStatus(gStatus, "No URLs found. Put one URL on each line."); return; }
    }
    var g = C.generate({
      name: $("g-name").value,
      summary: $("g-summary").value,
      details: $("g-details").value,
      baseUrl: $("g-relative").checked ? (originOf(entries[0].url) || "") : "",
      entries: entries,
      group: $("g-group").checked,
      skipAssets: $("g-skip").checked,
      maxPerSection: $("g-max").value
    });
    gOut.value = g.text;
    var v = C.validate(g.text);
    $("g-meta").textContent = g.count + " page" + (g.count === 1 ? "" : "s") + " in " + (g.sections.length + (/^## Optional$/m.test(g.text) ? 1 : 0)) + " sections · about " + fmt(g.tokens.tokens) + " tokens · " + fmt(g.tokens.chars) + " characters" + (g.skipped ? " · skipped " + g.skipped + " image or file link" + (g.skipped === 1 ? "" : "s") : "") + " · check score " + v.score + "/100";
    $("g-copy").disabled = false; $("g-download").disabled = false; $("g-check").disabled = false;
    setStatus(gStatus, note + "Done." + (warn.length ? " " + warn.slice(0, 3).join(" ") : ""));
  }
  function originOf(u) { try { var p = new URL(u); return /^https?:$/.test(p.protocol) ? p.origin + "/" : ""; } catch (e) { return ""; } }

  if (gSrc) {
    $("g-run").addEventListener("click", runGenerate);
    ["g-name", "g-summary", "g-details", "g-relative", "g-group", "g-skip", "g-max", "g-source"].forEach(function (id) {
      var n = $(id);
      n.addEventListener(n.tagName === "TEXTAREA" || n.tagName === "INPUT" && n.type !== "checkbox" ? "input" : "change", function () { if (gSrc.value.trim()) runGenerate(); });
    });
    $("g-sample").addEventListener("click", function () {
      gSrc.value = SAMPLE_SITEMAP;
      if (!$("g-name").value) $("g-name").value = "Acme";
      if (!$("g-summary").value) $("g-summary").value = "Acme is a REST API for managing users, with guides and webhook examples.";
      runGenerate();
    });
    $("g-file").addEventListener("change", function () {
      readFile(this, function (text, err, name) { if (err) { setStatus(gStatus, err); return; } gSrc.value = text; runGenerate(); });
      this.value = "";
    });
    $("g-clear").addEventListener("click", function () { gSrc.value = ""; gOut.value = ""; $("g-meta").textContent = ""; setStatus(gStatus, "Cleared."); });
    $("g-copy").addEventListener("click", function () { copyText(gOut.value, this, gStatus); });
    $("g-download").addEventListener("click", function () { download(gOut.value, "llms.txt"); });
    $("g-check").addEventListener("click", function () {
      vIn.value = gOut.value; runValidate();
      selectTab($("tab-validate"));
      $("v-results").scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }
})();
