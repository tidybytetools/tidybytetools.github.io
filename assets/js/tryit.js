/* Tidy Byte Tools: try-it demos. Plain JS, no dependencies. Nothing you type is uploaded. */
(function () {
  "use strict";

  /* ---------- Fix broken characters (port of fix_chars.py) ---------- */
  var CP1252 = {};
  (function () {
    var dec = new TextDecoder("windows-1252");
    for (var b = 0x80; b < 0xa0; b++) CP1252[dec.decode(new Uint8Array([b]))] = b;
  })();
  var RUN = /[^\x00-\x7f]+/g;
  var SIGNS = /[\u00c2\u00c3\u00c5\u00e2\u00c4\u00c6\u00cb\u00ce\u00cf\u00d0\u00d1\u00f0][\u0080-\u00bf\u0152\u0153\u0160\u0161\u0178\u017d\u017e\u0192\u02c6\u02dc\u2013\u2014\u2018\u2019\u201a\u201c\u201d\u201e\u2020\u2021\u2022\u2026\u2030\u2039\u203a\u20ac\u2122]/;
  var UTF8 = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });

  function asBytes(s) {
    var out = [];
    for (var ch of s) {
      var o = ch.codePointAt(0);
      if (Object.prototype.hasOwnProperty.call(CP1252, ch)) out.push(CP1252[ch]);
      else if (o < 256) out.push(o);
      else return null;
    }
    return new Uint8Array(out);
  }
  function fixRun(s) {
    for (var i = 0; i < 3; i++) {
      if (!SIGNS.test(s)) break;
      var b = asBytes(s);
      if (!b) break;
      var t;
      try { t = UTF8.decode(b); } catch (e) { break; }
      if (t === s) break;
      s = t;
    }
    return s;
  }
  function fixText(text) {
    var changes = [];
    var lines = text.split("\n").map(function (line, n) {
      var nw = line.replace(RUN, function (m) { return fixRun(m); });
      if (nw !== line) changes.push(n + 1);
      return nw;
    });
    return { fixed: lines.join("\n"), changes: changes };
  }

  /* Read a file the way fix_chars.py does: BOM, UTF-16, UTF-8, else Windows-1252. */
  function decodeAny(buf) {
    var u = new Uint8Array(buf);
    if (u[0] === 0xef && u[1] === 0xbb && u[2] === 0xbf) return new TextDecoder("utf-8").decode(u.subarray(3));
    if (u[0] === 0xff && u[1] === 0xfe) return new TextDecoder("utf-16le").decode(u.subarray(2));
    if (u[0] === 0xfe && u[1] === 0xff) return new TextDecoder("utf-16be").decode(u.subarray(2));
    try { return UTF8.decode(u); } catch (e) { return new TextDecoder("windows-1252").decode(u); }
  }

  /* ---------- Find link problems (no network) ---------- */
  function slug(t) {
    return t.trim().toLowerCase().replace(/<[^>]+>/g, "").replace(/[^\p{L}\p{N}\s_-]/gu, "").replace(/\s/g, "-");
  }
  function lineOf(text, idx) { return text.slice(0, idx).split("\n").length; }

  function linkScan(text) {
    var anchors = {}, links = [], defs = {}, masked = text;
    function mask(start, len) { masked = masked.slice(0, start) + " ".repeat(len) + masked.slice(start + len); }
    var inFence = false, lines = text.split("\n"), counts = {};
    lines.forEach(function (ln, i) {
      if (/^\s*(```|~~~)/.test(ln)) { inFence = !inFence; return; }
      if (inFence) return;
      var m = /^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$/.exec(ln);
      var title = m ? m[1] : null;
      if (!title && i > 0 && /^\s*(=+|-+)\s*$/.test(ln) && lines[i - 1].trim() && !/^\s*[-*+]\s/.test(lines[i - 1])) title = lines[i - 1].trim();
      if (title) {
        var s = slug(title);
        if (counts[s] !== undefined) { counts[s] += 1; anchors[s + "-" + counts[s]] = true; } else { counts[s] = 0; anchors[s] = true; }
      }
    });
    text.replace(/\b(?:id|name)\s*=\s*["']([^"']+)["']/gi, function (_, id) { anchors[id] = true; return _; });
    var m, re;
    re = /^\s{0,3}\[([^\]]+)\]:\s*(\S+)/gm;
    while ((m = re.exec(text))) { defs[m[1].toLowerCase()] = true; links.push({ line: lineOf(text, m.index), url: m[2], kind: "ref" }); mask(m.index, m[0].length); }
    re = /!?\[([^\]]*)\]\(\s*(<[^>]*>|[^)\s]*)(?:\s+["'(][^)]*["')])?\s*\)/g;
    while ((m = re.exec(text))) { links.push({ line: lineOf(text, m.index), url: m[2].replace(/^<|>$/g, ""), kind: m[0][0] === "!" ? "image" : "md" }); mask(m.index, m[0].length); }
    re = /\[([^\]]+)\]\[([^\]]*)\]/g;
    while ((m = re.exec(text))) {
      var id = (m[2] || m[1]).toLowerCase();
      if (!defs[id]) links.push({ line: lineOf(text, m.index), url: "[" + (m[2] || m[1]) + "]", kind: "refuse", missing: true });
      mask(m.index, m[0].length);
    }
    re = /<((?:https?|ftp):\/\/[^>\s]+)>/g;
    while ((m = re.exec(text))) { links.push({ line: lineOf(text, m.index), url: m[1], kind: "auto" }); mask(m.index, m[0].length); }
    re = /\b(href|src)\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))/gi;
    while ((m = re.exec(text))) { links.push({ line: lineOf(text, m.index), url: m[3] !== undefined ? m[3] : (m[4] !== undefined ? m[4] : m[5]), kind: "html" }); mask(m.index, m[0].length); }
    re = /(^|[\s(])((?:https?|ftp):\/\/[^\s<>()"'\]]+)/g;
    while ((m = re.exec(masked))) links.push({ line: lineOf(masked, m.index), url: m[2].replace(/[.,;:!?]+$/, ""), kind: "bare" });
    links.sort(function (a, b) { return a.line - b.line; });

    var seen = {}, rows = [], ok = 0, warn = 0, bad = 0, info = 0, web = [];
    links.forEach(function (l) {
      var u = (l.url || "").trim(), level = "ok", why = "";
      if (l.missing) { level = "FAIL"; why = "reference link with no matching [id]: line"; }
      else if (!u) { level = "FAIL"; why = "empty link"; }
      else if (u[0] === "#") {
        var a = decodeURIComponent(u.slice(1));
        if (!anchors[a] && !anchors[a.toLowerCase()]) { level = "FAIL"; why = "no heading or id called " + u + " on this page"; }
      } else if (/^(htps?|htt|hptts?|http|https):?\/\/?/i.test(u) && !/^https?:\/\/[^/]/i.test(u)) { level = "FAIL"; why = "looks like a typo at the start of the address"; }
      else if (/^[a-z][a-z0-9+.-]*:/i.test(u)) {
        var scheme = u.split(":")[0].toLowerCase();
        if (scheme === "http" || scheme === "https") {
          var parsed = null;
          try { parsed = new URL(u); } catch (e) { parsed = null; }
          if (!parsed || /\s/.test(u) || !parsed.hostname || parsed.hostname.indexOf(".") === -1 && parsed.hostname !== "localhost") { level = "FAIL"; why = "not a valid web address"; }
          else {
            if (/^(localhost|127\.|0\.0\.0\.0|\[::1\])/.test(parsed.hostname)) { level = "WARN"; why = "points at your own computer"; }
            else if (scheme === "http") { level = "WARN"; why = "uses http, not https"; }
            var key = u.replace(/\/$/, "");
            if (seen[key]) { if (level === "ok") { level = "note"; why = "same link as line " + seen[key]; } }
            else { seen[key] = l.line; web.push(u); }
          }
        } else if (scheme === "mailto" || scheme === "tel") { level = "note"; why = "email or phone link, not checked"; }
        else if (scheme === "javascript") { level = "WARN"; why = "javascript: link"; }
        else if (/^(htps|htp|hhttps?|htttps?)$/.test(scheme)) { level = "FAIL"; why = "looks like a typo at the start of the address"; }
        else { level = "note"; why = scheme + ": link, not checked"; }
      } else { level = "note"; why = "points to a file on the same site, not checked here"; }
      if (level === "ok") ok++; else if (level === "WARN") warn++; else if (level === "FAIL") bad++; else info++;
      rows.push(padL(l.line, 4) + "  " + padR(level, 4) + "  " + (u || "(empty)") + (why ? "   <- " + why : ""));
    });
    var out = [];
    out.push("LINE  WHAT  LINK");
    out = out.concat(rows.length ? rows : ["(no links found)"]);
    out.push("");
    out.push(links.length + " links found: " + ok + " look fine, " + warn + " warnings, " + bad + " problems, " + info + " notes.");
    out.push("Not checked here: whether each page loads (404s, redirects). Run link-check-lite for that.");
    if (web.length) { out.push(""); out.push("# links.txt for link-check-lite (" + web.length + " web links):"); out = out.concat(web); }
    return { text: out.join("\n"), problems: bad, warnings: warn };
  }
  function padL(s, n) { s = String(s); while (s.length < n) s = " " + s; return s; }
  function padR(s, n) { s = String(s); while (s.length < n) s += " "; return s; }

  /* ---------- Pyodide worker (one per page, made on first use) ---------- */
  var worker = null, jobs = {}, nextId = 1;
  function getWorker(url) {
    if (worker) return worker;
    worker = new Worker(url);
    worker.onmessage = function (ev) {
      var d = ev.data, j = jobs[d.id];
      if (!j) return;
      if (d.type === "status") j.status(d.text);
      else { delete jobs[d.id]; if (d.type === "done") j.resolve(d); else j.reject(new Error(d.text)); }
    };
    worker.onerror = function (ev) {
      Object.keys(jobs).forEach(function (k) { jobs[k].reject(new Error(ev.message || "The Python runner stopped.")); delete jobs[k]; });
      worker = null;
    };
    return worker;
  }
  function runPy(cfg, argv, input, onStatus) {
    return new Promise(function (resolve, reject) {
      var id = nextId++;
      jobs[id] = { resolve: resolve, reject: reject, status: onStatus };
      getWorker(cfg.worker).postMessage({ id: id, module: cfg.module, files: cfg.files, argv: argv, inputName: cfg.inputName, input: input });
    });
  }

  /* ---------- Demo UI ---------- */
  function copyText(text, btn) {
    function done() { var s = btn.querySelector("span"); if (s) { var old = s.textContent; s.textContent = "Copied"; setTimeout(function () { s.textContent = old; }, 1400); } }
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(done, function () {});
    else { var ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta); ta.select(); try { document.execCommand("copy"); done(); } catch (e) {} ta.remove(); }
  }

  function initDemo(root) {
    var cfg = JSON.parse(root.querySelector("[data-config]").textContent);
    var input = root.querySelector("[data-input]");
    var sample = root.querySelector("[data-sample]").value;
    var runBtn = root.querySelector("[data-run]");
    var status = root.querySelector("[data-status]");
    var output = root.querySelector("[data-output]");
    var copyOut = root.querySelector('[data-copy="out"]');
    var dl = root.querySelector("[data-download]");
    var fileIn = root.querySelector("[data-file]");
    var bytes = null, lastOut = "", busy = false;

    function setStatus(t, kind) { status.textContent = t; status.className = "tryit-status" + (kind ? " is-" + kind : ""); }
    function show(text) {
      lastOut = text;
      output.textContent = text.length > 200000 ? text.slice(0, 200000) + "\n... (cut off here to keep the page fast)" : text;
      copyOut.disabled = dl.disabled = !text;
    }
    function argv() {
      var a = (cfg.argv || []).slice();
      root.querySelectorAll("[data-opt]").forEach(function (el) {
        var kind = el.getAttribute("data-opt"), flag = el.getAttribute("data-flag");
        if (kind === "check" && el.checked) a.push(flag);
        if (kind === "select" || kind === "number") a.push(flag, String(el.value));
        if (kind === "multi") {
          var v = Array.prototype.filter.call(el.querySelectorAll("input"), function (c) { return c.checked; }).map(function (c) { return c.value; });
          if (!v.length) throw new Error("Pick at least one.");
          a.push(flag, v.join(","));
        }
      });
      return a;
    }
    async function go() {
      if (busy) return;
      var text = input.value;
      if (!text.trim() && !bytes) { setStatus("Paste something first, or press “Use the example”.", "warn"); return; }
      busy = true; runBtn.disabled = true; runBtn.setAttribute("aria-busy", "true");
      var t0 = performance.now();
      try {
        if (cfg.engine === "js") {
          if (cfg.id === "char-fix") {
            var lines = text.split("\n"), cut = cfg.maxLines && lines.length > cfg.maxLines;
            var r = fixText(cut ? lines.slice(0, cfg.maxLines).join("\n") : text);
            show(r.fixed);
            setStatus((r.changes.length ? "Fixed " + r.changes.length + " line" + (r.changes.length === 1 ? "" : "s") + (r.changes.length ? " (line " + r.changes.slice(0, 8).join(", ") + (r.changes.length > 8 ? ", ..." : "") + ")" : "") : "Nothing to fix. The letters look right.") + (cut ? " Showing the first " + cfg.maxLines + " lines." : ""), r.changes.length ? "ok" : "");
          } else {
            var s = linkScan(text);
            show(s.text);
            setStatus(s.problems ? s.problems + " problem" + (s.problems === 1 ? "" : "s") + " found." : "No problems found in the text.", s.problems ? "warn" : "ok");
          }
        } else {
          var a = argv();
          var res = await runPy(cfg, a, bytes || text, function (t) { setStatus(t); });
          var outText = res.stdout + (res.stderr ? (res.stdout ? "\n" : "") + res.stderr : "");
          show(outText || "(no output)");
          var secs = (res.ms / 1000).toFixed(res.ms < 1000 ? 2 : 1);
          if (res.code === 0) setStatus("Done in " + secs + " s.", "ok");
          else setStatus("Finished in " + secs + " s with exit code " + res.code + ": the tool found problems or could not read the input.", "warn");
        }
      } catch (err) {
        setStatus("Something went wrong: " + err.message + (cfg.engine === "py" ? " Check your connection and try again." : ""), "error");
      } finally {
        busy = false; runBtn.disabled = false; runBtn.removeAttribute("aria-busy");
      }
    }
    runBtn.addEventListener("click", go);
    input.addEventListener("keydown", function (ev) { if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") { ev.preventDefault(); go(); } });
    input.addEventListener("input", function () { bytes = null; });
    root.querySelector("[data-reset]").addEventListener("click", function () { bytes = null; input.value = sample; input.focus(); });
    root.querySelector("[data-clear]").addEventListener("click", function () { bytes = null; input.value = ""; show(""); setStatus("Cleared."); input.focus(); });
    copyOut.addEventListener("click", function () { copyText(lastOut, copyOut); });
    dl.addEventListener("click", function () {
      var a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([lastOut], { type: "text/plain;charset=utf-8" }));
      a.download = cfg.outName; document.body.appendChild(a); a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
    });
    var cli = root.querySelector('[data-copy="cli"]');
    if (cli) cli.addEventListener("click", function () { copyText(root.querySelector(".tryit-cli code").textContent, cli); });
    if (fileIn) fileIn.addEventListener("change", function () {
      var f = fileIn.files && fileIn.files[0];
      if (!f) return;
      if (f.size > 5 * 1024 * 1024) { setStatus("That file is over 5 MB. Use the tool on your computer for big files.", "warn"); return; }
      f.arrayBuffer().then(function (buf) {
        if (cfg.binaryOk) {
          bytes = new Uint8Array(buf);
          var txt = null;
          try { txt = UTF8.decode(bytes); } catch (e) { txt = null; }
          input.value = txt !== null && txt.length < 200000 ? txt : "";
          if (txt === null || txt.length >= 200000) input.placeholder = f.name + " (" + f.size + " bytes) is loaded. Press Run.";
          if (txt !== null && txt.length < 200000) bytes = null;
        } else {
          input.value = decodeAny(buf);
        }
        setStatus("Opened " + f.name + " in this tab. Press Run.");
      });
      fileIn.value = "";
    });
    // Warm up Python when someone starts using the demo, so the first run is quicker.
    if (cfg.engine === "py") {
      var warmed = false;
      root.addEventListener("focusin", function () { if (!warmed) { warmed = true; try { getWorker(cfg.worker).postMessage({ warm: true }); } catch (e) {} } });
    }
    if (location.hash === "#try") setTimeout(function () { input.focus({ preventScroll: true }); }, 50);
  }

  document.querySelectorAll("[data-tryit]").forEach(initDemo);

  /* ---------- Home hero: instant fixer ---------- */
  var hero = document.querySelector("[data-hero-demo]");
  if (hero) {
    var hin = hero.querySelector("[data-hero-in]"), hout = hero.querySelector("[data-hero-out]");
    var upd = function () { hout.textContent = fixText(hin.value).fixed || " "; };
    hin.addEventListener("input", upd);
    upd();
  }

  window.TidyByte = { fixText: fixText, linkScan: linkScan };
})();
