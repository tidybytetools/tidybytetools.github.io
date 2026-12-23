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
      var w = getWorker(cfg.worker);
      var timer = setTimeout(function () {
        try { w.terminate(); } catch (e) {}
        worker = null;
        delete jobs[id];
        reject(new Error("It took longer than 2 minutes, so it was stopped. Try a smaller file."));
      }, 120000);
      jobs[id] = { resolve: function (v) { clearTimeout(timer); resolve(v); }, reject: function (v) { clearTimeout(timer); reject(v); }, status: onStatus };
      w.postMessage({ id: id, module: cfg.module, files: cfg.files, packages: cfg.packages || [], argv: argv, inputName: cfg.inputName, input: input });
    });
  }


  /* ---------- Email check (port of email-check-lite; MX lookups use public DNS over HTTPS) ---------- */
  var E_ROLE = ["admin","billing","contact","enquiries","hello","help","hr","info","jobs","marketing","noreply","no-reply","office","orders","postmaster","press","sales","support","team","webmaster"];
  var E_DISPOSABLE = ["mailinator.com","guerrillamail.com","10minutemail.com","tempmail.com","temp-mail.org","yopmail.com","trashmail.com","sharklasers.com","getnada.com","dispostable.com","throwawaymail.com","maildrop.cc","fakeinbox.com","mintemail.com","mohmal.com","emailondeck.com","burnermail.io","spamgourmet.com","mailnesia.com","tempail.com"];
  var E_COMMON = ["gmail.com","yahoo.com","outlook.com","hotmail.com","icloud.com","aol.com","live.com","protonmail.com","proton.me","gmx.com","mail.com","zoho.com","yandex.com","msn.com","comcast.net","att.net","verizon.net","me.com","googlemail.com","yahoo.co.uk","hotmail.co.uk"];
  var E_LOCAL = /^[A-Za-z0-9!#$%&'*+\/=?^_`{|}~-]+(\.[A-Za-z0-9!#$%&'*+\/=?^_`{|}~-]+)*$/;
  var E_LABEL = /^(?!-)[A-Za-z0-9-]{1,63}(?<!-)$/;

  function emailShape(raw) {
    var e = String(raw || "").trim().replace(/^<|>$/g, "").trim();
    if (e.toLowerCase().indexOf("mailto:") === 0) e = e.slice(7);
    if (!e) return { why: "empty" };
    var at = e.split("@").length - 1;
    if (e.length > 254 || at !== 1) return { why: at !== 1 ? "needs exactly one @" : "too long" };
    var i = e.lastIndexOf("@"), local = e.slice(0, i), domain = e.slice(i + 1).toLowerCase().replace(/\.$/, "");
    try { domain = new URL("http://" + domain).hostname; } catch (err) { return { why: "the part after @ is not a valid domain" }; }
    if (!local || local.length > 64 || !E_LOCAL.test(local)) return { why: "the part before @ has spaces, two dots in a row, or odd characters" };
    var labels = domain.split(".");
    if (labels.length < 2 || !labels.every(function (l) { return E_LABEL.test(l); }) || /^\d+$/.test(labels[labels.length - 1]) || labels[labels.length - 1].length < 2) return { why: "the part after @ is not a valid domain" };
    return { email: local + "@" + domain, domain: domain, local: local };
  }

  /* Same score as Python's difflib.SequenceMatcher.ratio() for short strings. */
  function matchSize(a, b, alo, ahi, blo, bhi) {
    var bi = alo, bj = blo, bs = 0;
    for (var i = alo; i < ahi; i++) for (var j = blo; j < bhi; j++) {
      var k = 0;
      while (i + k < ahi && j + k < bhi && a[i + k] === b[j + k]) k++;
      if (k > bs) { bs = k; bi = i; bj = j; }
    }
    if (!bs) return 0;
    return bs + (bi > alo && bj > blo ? matchSize(a, b, alo, bi, blo, bj) : 0) + (bi + bs < ahi && bj + bs < bhi ? matchSize(a, b, bi + bs, ahi, bj + bs, bhi) : 0);
  }
  function ratio(a, b) { return a.length + b.length ? 2 * matchSize(a, b, 0, a.length, 0, b.length) / (a.length + b.length) : 1; }
  function emailSuggest(domain) {
    if (E_COMMON.indexOf(domain) >= 0) return null;
    var best = null, bs = 0;
    E_COMMON.forEach(function (c) {
      var r = ratio(c, domain);
      if (r >= 0.84 && (r > bs || (r === bs && c > best))) { best = c; bs = r; }
    });
    return best;
  }

  var DOH = ["https://cloudflare-dns.com/dns-query", "https://dns.google/resolve"];
  var dnsCache = {};
  async function doh(name, type) {
    var last = null;
    for (var b = 0; b < DOH.length; b++) {
      try {
        var res = await fetch(DOH[b] + "?name=" + encodeURIComponent(name) + "&type=" + type, { headers: { accept: "application/dns-json" }, credentials: "omit", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(6000) });
        if (!res.ok) throw new Error("HTTP " + res.status);
        var j = await res.json();
        var want = { MX: 15, A: 1, AAAA: 28 }[type];
        return { status: j.Status, data: (j.Answer || []).filter(function (x) { return x.type === want; }).map(function (x) { return x.data; }) };
      } catch (err) { last = err; }
    }
    throw new Error("DNS over HTTPS failed: " + (last && last.message || last));
  }
  async function mxLookup(domain) {
    if (dnsCache[domain]) return dnsCache[domain];
    var out;
    try {
      var r = await doh(domain, "MX");
      if (r.status === 3) out = ["nxdomain", []];
      else {
        var hosts = r.data.slice().sort(function (x, y) { return (parseInt(x, 10) || 99) - (parseInt(y, 10) || 99); }).map(function (a) { return a.split(" ").pop().replace(/\.$/, ""); }).filter(Boolean);
        if (hosts.length) out = ["mx", hosts.slice(0, 5)];
        else if (r.data.length) out = ["nullmx", []];
        else {
          out = ["none", []];
          for (var t of ["A", "AAAA"]) { if ((await doh(domain, t)).data.length) { out = ["a", []]; break; } }
        }
      }
    } catch (err) { out = ["error", String(err.message || err).slice(0, 120)]; }
    dnsCache[domain] = out;
    return out;
  }
  async function emailCheck(raw, useDns) {
    var rec = { input: raw, email: null, status: "invalid", reason: null, mx: [], disposable: false, role: false, did_you_mean: null };
    var s = emailShape(raw);
    if (s.why) { rec.reason = s.why; return rec; }
    rec.email = s.email; rec.disposable = E_DISPOSABLE.indexOf(s.domain) >= 0;
    rec.role = E_ROLE.indexOf(s.local.toLowerCase().split("+")[0]) >= 0;
    var sg = emailSuggest(s.domain);
    if (sg) rec.did_you_mean = s.local + "@" + sg;
    if (!useDns) { rec.status = rec.disposable ? "risky" : "unknown"; rec.reason = rec.disposable ? "throwaway inbox" : "shape is fine; DNS check turned off"; return rec; }
    var m = await mxLookup(s.domain), kind = m[0];
    if (kind === "mx") rec.mx = m[1];
    if (kind === "nxdomain") rec.reason = "the domain does not exist";
    else if (kind === "nullmx") rec.reason = "the domain says it takes no email";
    else if (kind === "none") rec.reason = "the domain has no mail server";
    else if (kind === "error") { rec.status = "unknown"; rec.reason = m[1]; }
    else if (rec.disposable) { rec.status = "risky"; rec.reason = "throwaway inbox"; }
    else if (rec.did_you_mean) { rec.status = "risky"; rec.reason = "the domain looks like a typo"; }
    else if (kind === "a") { rec.status = "risky"; rec.reason = "no MX record, only a website address"; }
    else if (rec.role) { rec.status = "risky"; rec.reason = "shared inbox, not a person"; }
    else { rec.status = "valid"; rec.reason = "shape is fine and the domain takes email"; }
    return rec;
  }
  async function emailRun(text, show, setStatus, maxLines) {
    var items = text.split(/\r?\n/).map(function (x) { return x.trim(); }).filter(Boolean);
    var cut = items.length > maxLines;
    items = items.slice(0, maxLines);
    var lines = [], counts = { valid: 0, risky: 0, invalid: 0, unknown: 0 };
    for (var i = 0; i < items.length; i++) {
      setStatus("Checking " + (i + 1) + " of " + items.length + "...");
      var r = await emailCheck(items[i], true);
      counts[r.status]++;
      lines.push(r.status.toUpperCase().padEnd(8) + " " + (r.email || r.input) + "  " + r.reason + (r.did_you_mean ? "  (did you mean " + r.did_you_mean + "?)" : ""));
    }
    show(lines.join("\n"));
    setStatus(counts.valid + " valid, " + counts.risky + " risky, " + counts.invalid + " invalid, " + counts.unknown + " unknown." + (cut ? " Only the first " + maxLines + " were checked." : ""), counts.invalid || counts.risky ? "warn" : "ok");
    return cut;
  }


  /* ---------- Limit handoff: only shown when a free in-browser limit is actually hit ---------- */
  var ACTOR_BASE = "https://apify.com/tidybytetools/";
  var HANDOFF = {
    "char-fix": { slug: "csv-encoding-fixer-splitter", note: "Need bigger files, bulk cleanup, or API automation?" },
    "to-markdown": { slug: "doc-to-markdown", note: "Need big files, Word or scanned PDFs, batch runs, or API automation?" },
    "json-repair": { slug: "json-repair", note: "Need bigger files, batch runs, or API automation?" },
    "pdf-tables": { slug: "pdf-table-pull", note: "Need big files, more than 3 pages, scanned PDFs, Excel output, or API automation?" },
    "base64": { slug: "base64-encode-decode", note: "Need bigger files, batch runs, or API automation?" },
    "json-shaper": { slug: "", note: "Need bigger files, batch runs, or API automation?" },
    "hash": { slug: "hash-checksum", note: "Need bigger files, batch runs, or API automation?" },
    "email-check": { slug: "email-verifier", note: "Need to check more than 20 emails at once, bulk lists, or API automation?" },
    "n8n-lint": { slug: "", note: "Need bigger files or batch checks?" },
    "link-scan": { slug: "broken-link-checker", note: "Need bigger files, live link checks across a whole site, or scheduled runs?" },
    "md-chunk": { slug: "markdown-rag-chunker", note: "Need bigger files, batch runs, or API automation?" }
  };
  function pdfPageCount(u8) {
    // Best effort: largest /Count in the page tree, else count of /Type /Page objects. 0 = unknown.
    try {
      var s = new TextDecoder("latin1").decode(u8), m, best = 0;
      var re = /\/Type\s*\/Pages\b[^>]*?\/Count\s+(\d+)|\/Count\s+(\d+)[^>]*?\/Type\s*\/Pages\b/g;
      while ((m = re.exec(s))) best = Math.max(best, parseInt(m[1] || m[2], 10) || 0);
      if (best) return best;
      return (s.match(/\/Type\s*\/Page(?![s\w])/g) || []).length;
    } catch (e) { return 0; }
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
    var bytes = null, lastOut = "", busy = false, curName = cfg.inputName, runTimes = [];
    var isPdf = function (u) { return u && u.length > 4 && u[0] === 0x25 && u[1] === 0x50 && u[2] === 0x44 && u[3] === 0x46; };

    function setStatus(t, kind) { status.textContent = t; status.className = "tryit-status" + (kind ? " is-" + kind : ""); }
    var handoff = null;
    function hideHandoff() { if (handoff) handoff.hidden = true; }
    function showHandoff(reason) {
      var h = HANDOFF[cfg.id] || { slug: "", note: "Need bigger files, batch runs, or API automation?" };
      if (!handoff) {
        handoff = document.createElement("div");
        handoff.className = "tryit-handoff";
        handoff.setAttribute("role", "note");
        handoff.style.cssText = "margin:10px 0 0;padding:12px 14px;border:1px solid var(--line);border-left:4px solid var(--mint-deep);border-radius:10px;background:var(--card);font-size:15px;line-height:1.5;";
        status.parentNode.insertBefore(handoff, status.nextSibling);
      }
      handoff.textContent = "";
      var why = document.createElement("p");
      why.style.cssText = "margin:0 0 4px;font-weight:600;";
      why.textContent = reason;
      var p = document.createElement("p");
      p.style.cssText = "margin:0;";
      p.appendChild(document.createTextNode(h.note + " Run it on Apify pay-per-use, with no monthly subscription: "));
      var a = document.createElement("a");
      var camp = (location.pathname.split("/").filter(Boolean).pop() || "tools");
      a.href = ACTOR_BASE + h.slug + "?utm_source=tidybytetools-site&utm_medium=website&utm_campaign=limit-handoff-" + camp;
      a.target = "_blank"; a.rel = "noopener";
      a.textContent = h.slug ? "apify.com/tidybytetools/" + h.slug : "See our Apify tools";
      p.appendChild(a);
      handoff.appendChild(why); handoff.appendChild(p);
      handoff.hidden = false;
    }
    function show(text) {
      lastOut = text;
      output.textContent = text.length > 200000 ? text.slice(0, 200000) + "\n... (cut off here to keep the page fast)" : text;
      copyOut.disabled = dl.disabled = !text;
    }
    function argv() {
      var a = (cfg.argv || []).map(function (x) { return x === "{input}" ? curName : x; });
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
      if (cfg.binaryOnly && !bytes) { setStatus("Open a PDF first, or press “Use the example”.", "warn"); return; }
      if (!cfg.binaryOnly && !text.trim() && !bytes) { setStatus("Paste something first, or press “Use the example”.", "warn"); return; }
      if (cfg.rate) {
        var nowMs = Date.now();
        runTimes = runTimes.filter(function (t) { return nowMs - t < cfg.rate[1] * 1000; });
        if (runTimes.length >= cfg.rate[0]) { setStatus("That is a lot of runs in a short time. Wait a minute and try again.", "warn"); return; }
        runTimes.push(nowMs);
      }
      hideHandoff();
      busy = true; runBtn.disabled = true; runBtn.setAttribute("aria-busy", "true");
      var t0 = performance.now();
      try {
        if (cfg.engine === "js") {
          if (cfg.id === "char-fix") {
            var lines = text.split("\n"), cut = cfg.maxLines && lines.length > cfg.maxLines;
            var r = fixText(cut ? lines.slice(0, cfg.maxLines).join("\n") : text);
            show(r.fixed);
            if (cut) showHandoff("Only the first " + cfg.maxLines + " lines were processed here.");
            setStatus((r.changes.length ? "Fixed " + r.changes.length + " line" + (r.changes.length === 1 ? "" : "s") + (r.changes.length ? " (line " + r.changes.slice(0, 8).join(", ") + (r.changes.length > 8 ? ", ..." : "") + ")" : "") : "Nothing to fix. The letters look right.") + (cut ? " Showing the first " + cfg.maxLines + " lines." : ""), r.changes.length ? "ok" : "");
          } else if (cfg.id === "email-check") {
            var emailCut = await emailRun(text, show, setStatus, cfg.maxLines || 20);
            if (emailCut) showHandoff("Only the first " + (cfg.maxLines || 20) + " email addresses were checked here.");
          } else {
            var s = linkScan(text);
            show(s.text);
            setStatus(s.problems ? s.problems + " problem" + (s.problems === 1 ? "" : "s") + " found." : "No problems found in the text.", s.problems ? "warn" : "ok");
          }
        } else {
          var a = argv();
          var res = await runPy(Object.assign({}, cfg, { inputName: curName }), a, bytes || text, function (t) { setStatus(t); });
          var outText = res.stdout + (res.stderr ? (res.stdout ? "\n" : "") + res.stderr : "");
          show(outText || "(no output)");
          var why = [];
          if (cfg.id === "pdf-tables" && bytes) {
            var pc = pdfPageCount(bytes);
            if (pc > 3) why.push("This PDF has " + pc + " pages, and the free preview reads only the first 3.");
            if (/Scanned pages skipped/.test(outText)) why.push("Some pages are scans with no text layer, so they were skipped here.");
            if (/more rows \(the command line tool saves every row\)/.test(outText)) why.push("Some tables have more than 12 rows, so only the first 12 rows of each are shown.");
          }
          if (lastOut.length > 200000) why.push("The output was cut off here to keep the page fast.");
          if (why.length) showHandoff(why.join(" "));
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
    input.addEventListener("input", function () { bytes = null; curName = cfg.inputName; });
    root.querySelector("[data-reset]").addEventListener("click", function () {
      hideHandoff();
      bytes = null; curName = cfg.inputName; input.value = sample;
      if (cfg.sampleFile) {
        setStatus("Loading the example PDF...");
        fetch(cfg.sampleFile).then(function (r) { return r.arrayBuffer(); }).then(function (buf) {
          bytes = new Uint8Array(buf); curName = "input.pdf";
          input.placeholder = "sample-table.pdf (example) is loaded. Press Run."; setStatus("Example loaded. Press Run.");
        }).catch(function () { setStatus("Could not load the example.", "error"); });
        return;
      }
      input.focus();
    });
    root.querySelector("[data-clear]").addEventListener("click", function () { hideHandoff(); bytes = null; curName = cfg.inputName; input.value = ""; show(""); setStatus("Cleared."); input.focus(); });
    copyOut.addEventListener("click", function () { copyText(lastOut, copyOut); });
    dl.addEventListener("click", function () {
      var a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([lastOut], { type: "text/plain;charset=utf-8" }));
      a.download = cfg.outName; document.body.appendChild(a); a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
    });
    var urlIn = root.querySelector("[data-url]"), fetchBtn = root.querySelector("[data-fetch]");
    if (urlIn && fetchBtn) fetchBtn.addEventListener("click", async function () {
      var u;
      try { u = new URL(urlIn.value.trim()); } catch (e) { setStatus("Type a full link that starts with https://", "warn"); return; }
      if (u.protocol !== "https:") { setStatus("Only https:// links work here.", "warn"); return; }
      var nowMs = Date.now();
      runTimes = runTimes.filter(function (t) { return nowMs - t < 60000; });
      if (runTimes.length >= 8) { setStatus("That is a lot of tries in a short time. Wait a minute and try again.", "warn"); return; }
      runTimes.push(nowMs);
      fetchBtn.disabled = true; setStatus("Asking the site for the page...");
      try {
        var res = await fetch(u.href, { mode: "cors", credentials: "omit", referrerPolicy: "no-referrer", redirect: "follow", signal: AbortSignal.timeout(10000) });
        if (!res.ok) throw new Error("The site answered " + res.status + ".");
        var ct = res.headers.get("content-type") || "";
        if (!/html|text/i.test(ct)) throw new Error("That link is not a web page (" + (ct || "unknown type") + ").");
        var body = await res.text();
        if (body.length > 3 * 1024 * 1024) { showHandoff("That page is bigger than 3 MB, over the limit for this free browser tool."); throw new Error("That page is bigger than 3 MB."); }
        bytes = null; curName = cfg.inputName; input.value = body;
        setStatus("Got the page (" + body.length + " characters). Press Run.", "ok");
      } catch (err) {
        var msg = err && err.name === "TypeError" ? "That site does not let a browser read it. This is normal. Open the page, choose View page source, copy it, and paste it above." : String(err.message || err);
        setStatus(msg, "warn");
      } finally { fetchBtn.disabled = false; }
    });
    var cli = root.querySelector('[data-copy="cli"]');
    if (cli) cli.addEventListener("click", function () { copyText(root.querySelector(".tryit-cli code").textContent, cli); });
    if (fileIn) fileIn.addEventListener("change", function () {
      var f = fileIn.files && fileIn.files[0];
      if (!f) return;
      var maxMB = cfg.maxMB || 5;
      if (f.size > maxMB * 1024 * 1024) { setStatus("That file is over " + maxMB + " MB. Use the tool on your computer for big files.", "warn"); showHandoff("That file is " + (f.size / 1024 / 1024).toFixed(1) + " MB, over the " + maxMB + " MB limit for this free browser tool."); return; }
      f.arrayBuffer().then(function (buf) {
        if (cfg.binaryOnly || (cfg.pdfInput && /\.pdf$/i.test(f.name))) {
          bytes = new Uint8Array(buf);
          if (!isPdf(bytes)) { bytes = null; setStatus("That does not look like a PDF file.", "warn"); return; }
          curName = "input.pdf"; input.value = "";
          input.placeholder = f.name + " (" + f.size + " bytes) is loaded. Press Run.";
        } else if (cfg.binaryOk) {
          curName = cfg.inputName;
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

  window.TidyByte = { fixText: fixText, linkScan: linkScan, emailShape: emailShape, emailSuggest: emailSuggest, emailCheck: emailCheck };
})();
