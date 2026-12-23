/* llms.txt validator and generator core. Pure functions: no DOM, no network.
   Follows the llms.txt proposal v2.1 (llmstxt.org, November 2026):
   optional BOM, one H1 title (the only required part), optional blockquote summary,
   optional "Base URL:" line, free Markdown details (H3+ allowed), then H2 sections
   whose file lists are "- [name](url): optional notes". Relative links are allowed. */
(function (root) {
  "use strict";

  var LARGE_BYTES = 50 * 1024;
  var LARGE_TOKENS = 8000;
  var BT = String.fromCharCode(96);
  var FENCE_RX = new RegExp("^\\s{0,3}(" + BT + "{3,}|~{3,})");
  var CODE_RX = new RegExp(BT + "[^" + BT + "]*" + BT, "g");

  function byteLength(s) {
    if (typeof TextEncoder !== "undefined") return new TextEncoder().encode(s).length;
    return unescape(encodeURIComponent(s)).length;
  }

  function estimateTokens(text) {
    var s = String(text || "");
    var chars = s.length;
    var words = (s.match(/\S+/g) || []).length;
    var links = (s.match(/\]\((?:[^()\s]|\([^()]*\))*\)/g) || []).length;
    var byChars = Math.ceil(chars / 4);
    var blended = Math.round(byChars * 0.6 + words * 1.3 * 0.4 + links);
    return { tokens: s.trim() ? Math.max(1, blended) : 0, chars: chars, words: words, links: links, byChars: byChars };
  }

  var LINK_RX = /\[((?:\\.|[^\]\\])*)\]\(\s*<?([^()\s]*(?:\([^()]*\)[^()\s]*)*)>?(?:\s+"[^"]*"|\s+'[^']*')?\s*\)/g;

  function classifyUrl(url, baseUrl) {
    var u = String(url || "").trim();
    if (!u) return { kind: "empty" };
    if (/^https:\/\//i.test(u)) return checkAbs(u, "https");
    if (/^http:\/\//i.test(u)) return checkAbs(u, "http");
    if (/^[a-z][a-z0-9+.-]*:/i.test(u)) return { kind: "scheme", scheme: u.split(":")[0].toLowerCase() };
    if (/^\/\//.test(u)) return { kind: "protocol-relative" };
    if (/[\s<>]/.test(u)) return { kind: "bad" };
    var resolved = null;
    if (baseUrl) { try { resolved = new URL(u, baseUrl).href; } catch (e) { resolved = null; } }
    return { kind: "relative", resolved: resolved };
  }

  function checkAbs(u, kind) {
    try {
      var p = new URL(u);
      var h = p.hostname;
      if (!h || (h.indexOf(".") < 0 && h !== "localhost" && h.indexOf("[") !== 0)) return { kind: "bad" };
      return { kind: kind, resolved: p.href };
    } catch (e) { return { kind: "bad" }; }
  }

  function maskCode(line) {
    return line.replace(CODE_RX, function (m) { return " ".repeat(m.length); });
  }

  function unclosedIssues(line) {
    var out = [];
    var s = maskCode(line);
    var ticks = line.split(BT).length - 1;
    if (ticks % 2 === 1 && !FENCE_RX.test(line)) out.push("backtick");
    var open = 0;
    for (var i = 0; i < s.length; i++) {
      var c = s[i];
      if (c === "\\") { i++; continue; }
      if (c === "[") open++;
      else if (c === "]") open = Math.max(0, open - 1);
    }
    if (open > 0) out.push("bracket");
    var m, rx = /\]\(/g;
    while ((m = rx.exec(s))) {
      var depth = 1, closed = false;
      for (var j = m.index + 2; j < s.length; j++) {
        if (s[j] === "(") depth++;
        else if (s[j] === ")") { depth--; if (depth === 0) { closed = true; break; } }
      }
      if (!closed) { out.push("paren"); break; }
    }
    return out;
  }

  function validate(input) {
    var raw = String(input == null ? "" : input);
    var issues = [];
    function add(level, line, rule, msg, fix) {
      issues.push({ level: level, line: line || 0, rule: rule, message: msg, fixable: !!fix });
    }
    var text = raw;
    var hadBom = false;
    if (text.charCodeAt(0) === 0xfeff) { hadBom = true; text = text.slice(1); }
    var crlf = /\r/.test(text);
    var lines = text.replace(/\r\n?/g, "\n").split("\n");
    var bytes = byteLength(raw);
    var tok = estimateTokens(text);
    var stats = { lines: lines.length, bytes: bytes, tokens: tok.tokens, chars: tok.chars, words: tok.words,
      h1: 0, h2: 0, links: 0, sections: [], baseUrl: null, hasSummary: false, bom: hadBom };

    if (!text.trim()) {
      add("error", 1, "empty", "The file is empty. An llms.txt file needs at least one line: an H1 title like \"# My Project\".");
      return finish(issues, stats, 0, []);
    }
    if (hadBom) add("info", 1, "bom", "The file starts with a byte-order mark (BOM). The spec allows it, but some tools show it as a stray character.", true);
    if (crlf) add("info", 0, "crlf", "The file uses Windows line endings (CRLF). Most tools accept them; plain LF is the usual choice.", true);

    var inFence = false, fenceChar = "", fenceStart = 0, firstContent = -1;
    var h1Lines = [];
    var info = [];
    for (var i = 0; i < lines.length; i++) {
      var ln = lines[i];
      var fm = FENCE_RX.exec(ln);
      if (fm) {
        if (!inFence) { inFence = true; fenceChar = fm[1][0]; fenceStart = i + 1; info.push("code"); continue; }
        if (fm[1][0] === fenceChar) { inFence = false; info.push("code"); continue; }
      }
      if (inFence) { info.push("code"); continue; }
      var t = ln.trim();
      if (!t) { info.push("blank"); continue; }
      if (firstContent < 0) firstContent = i;
      if (/^#(\s+\S.*)?$/.test(t)) { info.push("h1"); h1Lines.push(i); continue; }
      if (/^#[^#\s]/.test(t)) { info.push("h1bad"); h1Lines.push(i); continue; }
      if (/^##(\s+.*)?$/.test(t)) { info.push("h2"); continue; }
      if (/^##[^#\s]/.test(t)) { info.push("h2bad"); continue; }
      if (/^#{3,}/.test(t)) { info.push("h3"); continue; }
      if (/^(=+|-{2,})\s*$/.test(t) && i > 0 && lines[i - 1].trim() && !/^\s*([-*+]|\d+[.)])\s/.test(lines[i - 1]) && !/^\s*#/.test(lines[i - 1])) { info.push("setext"); continue; }
      if (/^>/.test(t)) { info.push("quote"); continue; }
      if (/^\s*([-*+]|\d+[.)])\s+/.test(ln)) { info.push("item"); continue; }
      if (/^<\/?(!doctype|html|head|body)\b/i.test(t)) { info.push("html"); continue; }
      if (/^<?https?:\/\/\S+>?$/.test(t)) { info.push("bareurl"); continue; }
      info.push("text");
    }
    if (inFence) add("error", fenceStart, "fence", "A code block opened here with " + fenceChar + fenceChar + fenceChar + " is never closed.", true);

    stats.h1 = h1Lines.length;
    if (h1Lines.length === 0) {
      add("error", 1, "h1-missing", "No H1 title found. The spec requires an H1 with the project or site name, like \"# My Project\". It is the only required part.", true);
    } else {
      var h1 = h1Lines[0];
      if (h1 !== firstContent) add("error", h1 + 1, "h1-position", "The H1 title should be the first thing in the file. There is content above it on line " + (firstContent + 1) + ".", true);
      if (info[h1] === "h1bad") add("warn", h1 + 1, "h1-space", "Put a space after the # in the title: \"# " + lines[h1].trim().replace(/^#+/, "") + "\".", true);
      if (/^#\s*$/.test(lines[h1].trim())) add("error", h1 + 1, "h1-empty", "The H1 title is empty. Add the project or site name after \"# \".");
      for (var k = 1; k < h1Lines.length; k++) {
        add("error", h1Lines[k] + 1, "h1-multiple", "Extra H1 heading. An llms.txt file has exactly one H1 (the title). Use ## for sections.", true);
      }
    }
    var h1Idx = h1Lines.length ? h1Lines[0] : -1;

    var firstSection = -1;
    for (var s0 = 0; s0 < lines.length; s0++) if (info[s0] === "h2" || info[s0] === "h2bad") { firstSection = s0; break; }
    var topEnd = firstSection < 0 ? lines.length : firstSection;

    var summaryIdx = -1;
    for (var q = 0; q < lines.length; q++) if (info[q] === "quote") { summaryIdx = q; break; }
    if (summaryIdx >= 0) {
      var between = true;
      for (var b = h1Idx + 1; b < summaryIdx; b++) if (info[b] !== "blank") between = false;
      if (h1Idx >= 0 && summaryIdx > h1Idx && between && summaryIdx < topEnd) {
        stats.hasSummary = true;
        var qt = lines[summaryIdx].replace(/^\s*>\s?/, "").trim();
        var nextQ = lines[summaryIdx + 1] && /^\s*>\s*\S/.test(lines[summaryIdx + 1]);
        if (!qt && !nextQ) add("warn", summaryIdx + 1, "summary-empty", "The summary blockquote is empty. Write one or two sentences about the project.");
        else if (qt.length > 300) add("info", summaryIdx + 1, "summary-long", "The summary is long (" + qt.length + " characters). Keep it to a short paragraph with the key facts.");
      } else {
        add("warn", summaryIdx + 1, "summary-position", "A blockquote is here, but the summary should be a \"> short summary\" line right after the H1 title.");
      }
    } else {
      add("info", Math.max(0, h1Idx) + 1, "summary-missing", "No summary blockquote. It is optional, but a \"> short summary\" right after the title helps agents understand the rest of the file.");
    }

    for (var bu = 0; bu < lines.length; bu++) {
      var bm = /^\s*Base URL:\s*(\S+)\s*$/i.exec(lines[bu]);
      if (!bm || info[bu] === "code") continue;
      if (bu >= topEnd) { add("warn", bu + 1, "base-position", "The \"Base URL:\" line must be in the top section, before the first ## heading."); continue; }
      if (stats.baseUrl) { add("warn", bu + 1, "base-duplicate", "More than one \"Base URL:\" line. Keep only one."); continue; }
      var bv = bm[1];
      if (!/^https?:\/\/[^\s]+$/i.test(bv)) { add("error", bu + 1, "base-invalid", "The Base URL \"" + bv + "\" is not a full http(s) URL."); continue; }
      if (!/\/$/.test(bv)) add("warn", bu + 1, "base-slash", "Add a trailing slash to the Base URL. Parsers add one anyway, but writing it avoids surprises with the last path part.", true);
      if (/^http:/i.test(bv)) add("warn", bu + 1, "base-http", "The Base URL uses http://. Use https:// if your site supports it.");
      stats.baseUrl = /\/$/.test(bv) ? bv : bv + "/";
    }

    for (var h = 0; h < lines.length; h++) {
      if (info[h] === "h2bad") add("warn", h + 1, "h2-space", "Put a space after ## in the section heading.", true);
      if (info[h] === "setext") add("warn", h + 1, "setext", "This looks like an underlined (Setext) heading. Use # or ## headings so parsers can find sections.", true);
      if (/[ \t]+$/.test(lines[h]) && lines[h].trim()) add("info", h + 1, "trailing-space", "Trailing spaces at the end of the line.", true);
      if (info[h] === "html" && h === firstContent) add("error", h + 1, "html", "This looks like an HTML page, not an llms.txt Markdown file. Save the Markdown itself as /llms.txt.");
      if (/\t/.test(lines[h]) && /^\t+[-*+]/.test(lines[h])) add("info", h + 1, "tab", "This list item is indented with a tab. Spaces are safer.");
    }

    var sections = [], cur = null;
    for (var x = 0; x < lines.length; x++) {
      if (info[x] === "h2" || info[x] === "h2bad") {
        cur = { title: lines[x].trim().replace(/^##\s*/, "").trim(), line: x + 1, links: [], items: 0, start: x };
        sections.push(cur);
        if (!cur.title) add("warn", x + 1, "h2-empty", "This section heading has no name.");
      }
      if (info[x] !== "code" && info[x] !== "blank" && info[x] !== "setext") {
        var unc = unclosedIssues(lines[x]);
        for (var ui = 0; ui < unc.length; ui++) {
          var what = unc[ui] === "backtick" ? "A backtick code span is not closed." : unc[ui] === "bracket" ? "A [ opening bracket is never closed." : "A link's ( opening parenthesis is never closed.";
          add("error", x + 1, "unclosed", what);
        }
        if (/\]\s+\(/.test(maskCode(lines[x])) && /\[[^\]]*\]\s+\(/.test(maskCode(lines[x]))) add("warn", x + 1, "link-space", "There is a space between ] and ( in a link, so Markdown will not read it as a link.", true);
      }
    }
    stats.h2 = sections.length;

    var secOf = [], cs = null;
    for (var y = 0; y < lines.length; y++) {
      if (info[y] === "h2" || info[y] === "h2bad") cs = sections[sections.map(function (s) { return s.start; }).indexOf(y)];
      secOf[y] = cs;
    }

    var seen = {}, totalLinks = 0;
    function scanLinks(idx, section) {
      var ln = lines[idx];
      var isItem = info[idx] === "item" && !/^\s/.test(ln);
      var nested = info[idx] === "item" && /^\s/.test(ln);
      var body = (isItem || nested) ? ln.replace(/^\s*([-*+]|\d+[.)])\s+/, "") : ln;
      if (isItem && section && /^\s*[*+]\s/.test(ln)) add("info", idx + 1, "bullet", "Use \"-\" for list bullets in file lists; it is the form the spec examples use.", true);
      if (isItem && section && /^\s*\d+[.)]\s/.test(ln)) add("info", idx + 1, "bullet", "Numbered lists work, but the spec examples use \"-\" bullets for file lists.", true);
      var masked = maskCode(body);
      LINK_RX.lastIndex = 0;
      var m, lineLinks = [];
      while ((m = LINK_RX.exec(masked))) lineLinks.push({ text: body.slice(m.index + 1, m.index + 1 + m[1].length), url: m[2], index: m.index, end: LINK_RX.lastIndex });
      if (isItem && section) {
        section.items++;
        if (!lineLinks.length) {
          if (!/\]\s+\(/.test(body)) {
            if (/^<?https?:\/\/\S+>?$/.test(body.trim())) add("warn", idx + 1, "bare-link", "This list item is a bare URL. Write it as a Markdown link: - [Page name](" + body.trim().replace(/[<>]/g, "") + "): short description.", true);
            else if (!/unclosed/.test("") && !unclosedIssues(body).length) add("info", idx + 1, "item-nolink", "This list item has no Markdown link. File list items look like - [Title](https://example.com/page.md): short description.");
          }
        } else {
          var first = lineLinks[0];
          if (body.slice(0, first.index).trim() !== "") add("warn", idx + 1, "item-format", "Start the list item with the link: - [Title](url): description.");
          if (!first.text.trim()) add("warn", idx + 1, "link-notext", "The link has no title text. Give it a clear name in the [ ] brackets.");
          var rest = body.slice(first.end).trim();
          if (!rest) add("info", idx + 1, "no-description", "No description after this link. A short note after \": \" helps agents pick the right page.");
          else if (!/^[:\-\u2013\u2014]/.test(rest)) add("info", idx + 1, "desc-colon", "Put a colon between the link and its description: - [Title](url): description.", true);
        }
      } else if (section && info[idx] === "bareurl") {
        add("warn", idx + 1, "bare-link", "Bare URL in a section. Write it as a list item: - [Page name](" + ln.trim().replace(/[<>]/g, "") + ").");
      }
      if (!section && info[idx] === "item" && !lineLinks.length && /^\s*[-*+]\s+\S/.test(ln)) {
        // plain bullet in the details area: fine
      }
      for (var li = 0; li < lineLinks.length; li++) {
        var Lk = lineLinks[li];
        totalLinks++;
        if (section) section.links.push(Lk.url);
        var cls = classifyUrl(Lk.url, stats.baseUrl);
        if (cls.kind === "empty") add("error", idx + 1, "url-empty", "The link \"" + Lk.text + "\" has an empty URL.");
        else if (cls.kind === "bad") add("error", idx + 1, "url-bad", "The URL \"" + Lk.url + "\" is not a valid URL.");
        else if (cls.kind === "scheme") {
          if (cls.scheme === "javascript" || cls.scheme === "data" || cls.scheme === "vbscript") add("error", idx + 1, "url-scheme", "The link uses the " + cls.scheme + ": scheme, which agents will not follow and which can be unsafe.");
          else if (cls.scheme !== "mailto") add("warn", idx + 1, "url-scheme", "The link uses the " + cls.scheme + ": scheme. Use an https:// URL.");
        } else if (cls.kind === "protocol-relative") add("warn", idx + 1, "url-protocol-relative", "The URL \"" + Lk.url + "\" starts with //. Write the full https:// URL.", true);
        else if (cls.kind === "http") add("warn", idx + 1, "url-http", "The link \"" + Lk.url + "\" uses http://. Use https:// so agents get the secure page.");
        else if (cls.kind === "relative") {
          if (stats.baseUrl && cls.resolved) add("pass-note", idx + 1, "url-relative-base", "Relative link \"" + Lk.url + "\" resolves to " + cls.resolved + " using the Base URL.");
          else add("info", idx + 1, "url-relative", "Relative link \"" + Lk.url + "\". Since v2.1 this is allowed: it resolves against the address the file was fetched from. It breaks when the file is pasted into a prompt or read from a mirror, so add a \"Base URL: https://yoursite.com/\" line or use full URLs.");
        }
        if (cls.kind !== "empty") {
          var key = (cls.resolved || Lk.url).replace(/\/$/, "").toLowerCase();
          if (seen[key]) add("warn", idx + 1, "duplicate", "Duplicate link: \"" + Lk.url + "\" was already listed on line " + seen[key] + ".", true);
          else seen[key] = idx + 1;
        }
      }
    }

    for (var z = 0; z < lines.length; z++) {
      if (info[z] === "code" || info[z] === "blank" || info[z] === "setext") continue;
      if (/^ {4,}\S/.test(lines[z]) && info[z] !== "item") continue;
      if (/^h[12]/.test(info[z])) continue;
      if (!secOf[z] && info[z] !== "text" && info[z] !== "item" && info[z] !== "quote" && info[z] !== "h3" && info[z] !== "bareurl") continue;
      scanLinks(z, secOf[z]);
    }
    stats.links = totalLinks;

    sections.forEach(function (s) {
      stats.sections.push({ title: s.title, line: s.line, links: s.links.length });
      if (s.links.length === 0) add("info", s.line, "section-empty", "The section \"" + s.title + "\" has no links. Add a file list, or remove the heading.");
      if (/^optional$/i.test(s.title)) {
        add("info", s.line, "optional-legacy", "An \"Optional\" section is still allowed. Since llms.txt v2 it no longer tells tools what to skip; it is just a convention for secondary links. A descriptive heading works too.");
        if (s !== sections[sections.length - 1]) add("info", s.line, "optional-position", "The \"Optional\" section is usually placed last, so the main links come first.", true);
      }
    });
    if (sections.length === 0) add("info", 0, "no-sections", "No ## sections. That is allowed (only the H1 is required), but links grouped under ## headings are what make llms.txt useful.");
    if (totalLinks === 0) add("warn", 0, "no-links", "No Markdown links found. Agents read llms.txt to find links to follow.");
    if (bytes > LARGE_BYTES) add("warn", 0, "size", "The file is " + Math.round(bytes / 1024) + " KB. llms.txt should be a short curated index; move long content behind the links.");
    if (tok.tokens > LARGE_TOKENS) add("warn", 0, "tokens", "About " + tok.tokens.toLocaleString("en-US") + " tokens. That uses a big part of many context windows; keep llms.txt short.");

    var hasBad = function (rules) { return issues.some(function (is) { return rules.indexOf(is.rule) >= 0; }); };
    var passes = [];
    if (h1Lines.length === 1 && !hasBad(["h1-position", "h1-empty"])) passes.push("Exactly one H1 title, at the top.");
    if (stats.hasSummary) passes.push("A summary blockquote follows the title.");
    if (stats.baseUrl) passes.push("Base URL line found: " + stats.baseUrl);
    if (sections.length) passes.push(sections.length + " ## section" + (sections.length > 1 ? "s" : "") + ".");
    if (totalLinks && !hasBad(["url-bad", "url-empty", "url-scheme"])) passes.push(totalLinks + " link" + (totalLinks > 1 ? "s" : "") + " found, all readable as URLs.");
    if (totalLinks && !hasBad(["duplicate"])) passes.push("No duplicate links.");
    if (!hasBad(["unclosed", "fence"])) passes.push("Brackets, parentheses and code fences are balanced.");
    if (bytes <= LARGE_BYTES) passes.push("File size is fine (" + bytes.toLocaleString("en-US") + " bytes).");
    return finish(issues, stats, null, passes);
  }

  function finish(issues, stats, forcedScore, passes) {
    var errs = 0, warns = 0, infos = 0;
    issues.forEach(function (is) {
      if (is.level === "error") errs++;
      else if (is.level === "warn") warns++;
      else if (is.level === "info") infos++;
    });
    var score;
    if (forcedScore === 0) score = 0;
    else {
      score = 100 - Math.min(60, errs * 20) - Math.min(30, warns * 5) - Math.min(10, infos);
      if (errs > 0) score = Math.min(score, 79);
      score = Math.max(0, Math.min(100, score));
    }
    var order = { error: 0, warn: 1, info: 2 };
    var checklist = issues.filter(function (is) { return is.level !== "pass-note"; })
      .sort(function (a, b) { return (a.line - b.line) || (order[a.level] - order[b.level]); });
    return {
      score: score,
      grade: score >= 90 ? "Ready" : score >= 70 ? "Good, small fixes help" : score >= 40 ? "Needs work" : "Not valid yet",
      errors: errs, warnings: warns, infos: infos,
      issues: checklist,
      notes: issues.filter(function (is) { return is.level === "pass-note"; }),
      passes: passes || [],
      stats: stats
    };
  }

  var ACRONYMS = { pdf: "PDF", json: "JSON", jsonl: "JSONL", csv: "CSV", xml: "XML", html: "HTML", api: "API", url: "URL", urls: "URLs",
    llm: "LLM", llms: "LLMs", ai: "AI", mcp: "MCP", sql: "SQL", n8n: "n8n", rss: "RSS", faq: "FAQ", faqs: "FAQ", ats: "ATS", seo: "SEO",
    rag: "RAG", ocr: "OCR", cli: "CLI", sdk: "SDK", utc: "UTC", pdfs: "PDFs", es: "ES", pt: "PT", de: "DE", fr: "FR", ja: "JA", zh: "ZH", id: "ID" };

  function titleFromUrl(u) {
    try {
      var p = new URL(u, "https://example.invalid/");
      var parts = p.pathname.split("/").filter(Boolean);
      if (!parts.length) return "Home";
      var last = parts[parts.length - 1];
      try { last = decodeURIComponent(last); } catch (e) {}
      last = last.replace(/\.(html?|md|php|aspx?)$/i, "");
      if (/^index$/i.test(last) && parts.length > 1) last = parts[parts.length - 2];
      var t = last.replace(/[-_+]+/g, " ").replace(/\s+/g, " ").trim();
      if (!t) return "Home";
      return t.split(" ").map(function (w) {
        var lw = w.toLowerCase();
        if (ACRONYMS[lw]) return ACRONYMS[lw];
        if (/^(pdf|json|csv|xml|html|api|url|llm|ai|mcp|sql|n8n|rss|faq|ats|seo|id)/.test(lw) && /\d/.test(lw)) return w.toUpperCase();
        if (/\d/.test(w) && /^[a-z]+\d/.test(lw)) return w.replace(/^[a-z]+/, function (a) { return ACRONYMS[a] || a; }).replace(/doc2md/i, "Doc2md");
        return w.charAt(0).toUpperCase() + w.slice(1);
      }).join(" ");
    } catch (e) { return "Page"; }
  }

  function autoFix(input) {
    var raw = String(input == null ? "" : input);
    var changes = [];
    if (raw.charCodeAt(0) === 0xfeff) { raw = raw.slice(1); changes.push("Removed the byte-order mark."); }
    if (/\r/.test(raw)) { raw = raw.replace(/\r\n?/g, "\n"); changes.push("Changed Windows line endings to LF."); }
    var lines = raw.split("\n");
    var out = [], inFence = false, fenceChar = "", h1Seen = false, ts = 0, bullets = 0, bare = 0, lsp = 0, desc = 0;
    for (var i = 0; i < lines.length; i++) {
      var ln = lines[i];
      var fm = FENCE_RX.exec(ln);
      if (inFence) { out.push(ln); if (fm && fm[1][0] === fenceChar) inFence = false; continue; }
      if (fm) { inFence = true; fenceChar = fm[1][0]; out.push(ln); continue; }
      var before = ln;
      ln = ln.replace(/[ \t]+$/, "");
      if (ln !== before) ts++;
      if (/^(=+|-{2,})\s*$/.test(ln.trim()) && out.length && out[out.length - 1].trim() && !/^\s*([-*+]|\d+[.)])\s/.test(out[out.length - 1]) && !/^\s*#/.test(out[out.length - 1])) {
        var prev = out.pop().trim();
        ln = (ln.trim()[0] === "=" ? "# " : "## ") + prev;
        changes.push("Turned an underlined heading into \"" + ln + "\".");
      }
      var hm = /^(#{1,6})([^#\s].*)$/.exec(ln);
      if (hm) { ln = hm[1] + " " + hm[2]; changes.push("Added a space after " + hm[1] + " in a heading."); }
      if (/^#\s+\S/.test(ln)) {
        if (!h1Seen) {
          h1Seen = true;
          if (out.some(function (l) { return l.trim(); })) {
            out = [ln, ""].concat(out);
            changes.push("Moved the H1 title to the top of the file.");
            continue;
          }
        } else { ln = "#" + ln; changes.push("Changed an extra H1 to an H2 section heading."); }
      }
      var bl = /^(\s*)[*+](\s+\S.*)$/.exec(ln);
      if (bl) { ln = bl[1] + "-" + bl[2]; bullets++; }
      else {
        var nl = /^(\s*)\d+[.)](\s+\[.*)$/.exec(ln);
        if (nl && /\]\(/.test(ln)) { ln = nl[1] + "-" + nl[2]; bullets++; }
      }
      var bu = /^(\s*)-\s+<?(https?:\/\/[^\s>]+)>?\s*$/.exec(ln);
      if (bu) { ln = bu[1] + "- [" + titleFromUrl(bu[2]) + "](" + bu[2] + ")"; bare++; }
      if (/\[[^\]]*\]\s+\(/.test(ln) && ln.indexOf(BT) < 0) { ln = ln.replace(/(\[[^\]]*\])\s+\(/g, "$1("); lsp++; }
      if (/\]\(\/\//.test(ln)) { ln = ln.replace(/\]\(\/\//g, "](https://"); changes.push("Changed a // link to https://."); }
      var dm = /^(\s*-\s+\[(?:\\.|[^\]])*\]\([^)]*\))\s+(?:[-\u2013\u2014]\s+)?(?!:)([^\s\[].*)$/.exec(ln);
      if (dm) { ln = dm[1] + ": " + dm[2]; desc++; }
      out.push(ln);
    }
    if (ts) changes.push("Removed trailing spaces on " + ts + " line" + (ts > 1 ? "s" : "") + ".");
    if (bullets) changes.push("Changed " + bullets + " bullet" + (bullets > 1 ? "s" : "") + " to \"-\".");
    if (bare) changes.push("Turned " + bare + " bare URL" + (bare > 1 ? "s" : "") + " into Markdown links.");
    if (lsp) changes.push("Removed the space between ] and ( in " + lsp + " link" + (lsp > 1 ? "s" : "") + ".");
    if (desc) changes.push("Added a colon before " + desc + " link description" + (desc > 1 ? "s" : "") + ".");
    if (inFence) { out.push(fenceChar + fenceChar + fenceChar); changes.push("Closed an open code block."); }

    if (!h1Seen) {
      var idx = out.findIndex(function (l) { return l.trim(); });
      var guess = "Project Name";
      if (idx >= 0) {
        var ft = out[idx].trim();
        if (!/^#/.test(ft) && !/^[-*>]/.test(ft) && ft.length < 60 && !/\]\(/.test(ft) && !/^https?:/.test(ft) && !/^</.test(ft)) { guess = ft; out.splice(idx, 1); }
      }
      out.unshift("# " + guess, "");
      changes.push("Added an H1 title at the top" + (guess === "Project Name" ? " (replace \"Project Name\" with your real name)." : "."));
    }

    // Move a summary blockquote that sits below intro text up to just after the H1.
    (function () {
      var arr = out;
      var hi = -1;
      for (var a = 0; a < arr.length; a++) { if (/^#\s+\S/.test(arr[a])) { hi = a; break; } }
      if (hi < 0) return;
      var qi = -1, sec = -1;
      for (var c = hi + 1; c < arr.length; c++) { if (/^##\s/.test(arr[c])) { sec = c; break; } }
      for (var d = hi + 1; d < arr.length && (sec < 0 || d < sec); d++) { if (/^>/.test(arr[d].trim())) { qi = d; break; } }
      if (qi < 0) return;
      var betweenText = false;
      for (var e2 = hi + 1; e2 < qi; e2++) if (arr[e2].trim()) betweenText = true;
      if (!betweenText) return;
      var qe = qi;
      while (qe + 1 < arr.length && /^>/.test(arr[qe + 1].trim())) qe++;
      var block = arr.slice(qi, qe + 1);
      arr.splice(qi, qe - qi + 1);
      arr.splice(hi + 1, 0, "", ...block);
      changes.push("Moved the summary blockquote up to just after the H1 title.");
    })();

    var seen = {}, dd = 0, res = [], inf = false;
    out.forEach(function (l) {
      if (FENCE_RX.test(l)) inf = !inf;
      var m = !inf && /^\s*-\s+\[(?:\\.|[^\]])*\]\(\s*<?([^()\s>]+)>?\s*\)/.exec(l);
      if (m) {
        var key = m[1].replace(/\/$/, "").toLowerCase();
        if (seen[key]) { dd++; return; }
        seen[key] = true;
      }
      res.push(l);
    });
    if (dd) changes.push("Removed " + dd + " duplicate link" + (dd > 1 ? "s" : "") + ".");

    var secs = [];
    inf = false;
    res.forEach(function (l, ix) {
      if (FENCE_RX.test(l)) inf = !inf;
      if (!inf && /^## /.test(l)) secs.push(ix);
    });
    var optList = secs.filter(function (ix) { return /^##\s+optional\s*$/i.test(res[ix]); });
    if (optList.length) {
      var optIx = optList[0];
      if (secs[secs.length - 1] !== optIx) {
        var next = secs[secs.indexOf(optIx) + 1];
        var block = res.slice(optIx, next);
        var remain = res.slice(0, optIx).concat(res.slice(next));
        while (remain.length && !remain[remain.length - 1].trim()) remain.pop();
        res = remain.concat([""], block);
        changes.push("Moved the \"Optional\" section to the end.");
      }
      res = res.map(function (l) { return /^##\s+optional\s*$/i.test(l) ? "## Optional" : l; });
    }

    res = res.map(function (l) {
      var m = /^(\s*Base URL:\s*)(https?:\/\/[^\/\s]+)\s*$/i.exec(l);
      if (m) { changes.push("Added a trailing slash to the Base URL."); return m[1] + m[2] + "/"; }
      return l;
    });

    var fin = [], blanks = 0;
    res.forEach(function (l) {
      if (!l.trim()) { blanks++; if (blanks > 1) return; } else blanks = 0;
      fin.push(l);
    });
    while (fin.length && !fin[0].trim()) fin.shift();
    while (fin.length && !fin[fin.length - 1].trim()) fin.pop();
    return { text: fin.length ? fin.join("\n") + "\n" : "", changes: changes };
  }

  function safeCp(n) { try { return n > 0 && n <= 0x10ffff ? String.fromCodePoint(n) : ""; } catch (e) { return ""; } }
  function decodeXml(s) {
    return String(s).replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, "$1")
      .replace(/&#x([0-9a-f]+);/gi, function (_, h) { return safeCp(parseInt(h, 16)); })
      .replace(/&#(\d+);/g, function (_, d) { return safeCp(parseInt(d, 10)); })
      .replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&").trim();
  }

  function parseSitemap(xml) {
    var s = String(xml || "");
    var isIndex = /<sitemapindex[\s>]/i.test(s);
    var urls = [], seen = {}, m;
    var rx = /<(?:\w+:)?loc(?:\s[^>]*)?>([\s\S]*?)<\/(?:\w+:)?loc\s*>/gi;
    while ((m = rx.exec(s))) {
      var u = decodeXml(m[1]);
      if (!u || seen[u]) continue;
      seen[u] = true;
      urls.push(u);
    }
    return { urls: urls, isIndex: isIndex };
  }

  function parseUrlList(text) {
    var out = [], warnings = [];
    String(text || "").replace(/\r\n?/g, "\n").split("\n").forEach(function (line, i) {
      var t = line.trim();
      if (!t) return;
      if (/^#/.test(t)) return;
      var md = /^(?:[-*+]\s+|\d+[.)]\s+)?\[([^\]]*)\]\(\s*<?([^()\s>]+)>?\s*\)\s*(?::\s*(.*))?$/.exec(t);
      if (md) { out.push({ url: md[2], title: md[1].trim(), description: (md[3] || "").trim() }); return; }
      t = t.replace(/^[-*+]\s+/, "");
      var parts = t.split("|").map(function (p) { return p.trim(); });
      var url = parts[0].split(/\s+/)[0];
      if (!url) return;
      var ok = /^(https?:\/\/|\/)/i.test(url) || /^[\w-]+(\.[\w-]+)+(\/|$)/.test(url);
      if (!ok) { warnings.push("Line " + (i + 1) + " does not look like a URL: " + t.slice(0, 60)); return; }
      if (!/^(https?:\/\/|\/)/i.test(url)) url = "https://" + url;
      out.push({ url: url, title: parts[1] || "", description: parts.slice(2).join(" | ").trim() });
    });
    return { entries: out, warnings: warnings };
  }

  var SKIP_EXT = /\.(png|jpe?g|gif|webp|svg|ico|css|js|mjs|map|xml|json|pdf|zip|gz|woff2?|ttf|mp4|webm|mp3)$/i;
  var SECTION_NAMES = {
    docs: "Docs", doc: "Docs", documentation: "Docs", guide: "Guides", guides: "Guides", tutorial: "Tutorials", tutorials: "Tutorials",
    blog: "Blog", news: "News", posts: "Blog", articles: "Articles", tools: "Tools", tool: "Tools", api: "API", reference: "Reference",
    products: "Products", product: "Products", shop: "Shop", store: "Store", help: "Help", support: "Support", faq: "FAQ",
    changelog: "Changelog", examples: "Examples", learn: "Learn"
  };
  function cap(s) { return s ? s.charAt(0).toUpperCase() + s.slice(1) : s; }

  function sectionFor(url) {
    var path;
    try { path = new URL(url, "https://example.invalid/").pathname; } catch (e) { return "Pages"; }
    var parts = path.split("/").filter(Boolean);
    if (parts.length <= 1) return "Main pages";
    var first = parts[0].toLowerCase();
    if (/^[a-z]{2}(-[a-z]{2})?$/.test(first) && !SECTION_NAMES[first]) {
      var second = parts[1].toLowerCase();
      if (parts.length === 2 && !SECTION_NAMES[second]) return "Pages (" + first + ")";
      return (SECTION_NAMES[second] || cap(second.replace(/[-_]+/g, " "))) + " (" + first + ")";
    }
    return SECTION_NAMES[first] || cap(first.replace(/[-_]+/g, " "));
  }

  function mdEscapeText(s) { return String(s).replace(/([\[\]])/g, "\\$1").replace(/\s+/g, " ").trim(); }
  function mdUrl(u) { return String(u).replace(/\(/g, "%28").replace(/\)/g, "%29").replace(/\s/g, "%20").replace(/</g, "%3C").replace(/>/g, "%3E"); }

  function generate(opts) {
    opts = opts || {};
    var entries = (opts.entries || (opts.urls || []).map(function (u) { return { url: u }; })).slice();
    var skipped = 0, seen = {}, clean = [];
    entries.forEach(function (en) {
      var u = String(en.url || "").trim();
      if (!u) return;
      if (opts.skipAssets !== false) {
        var path = u.replace(/^https?:\/\/[^\/]+/i, "").split(/[?#]/)[0];
        if (SKIP_EXT.test(path)) { skipped++; return; }
      }
      var key = u.replace(/\/$/, "");
      if (seen[key]) return;
      seen[key] = true;
      clean.push({ url: u, title: (en.title || "").trim(), description: (en.description || "").trim() });
    });
    var name = String(opts.name || "").replace(/\s+/g, " ").replace(/^#+\s*/, "").trim() || "Project Name";
    var L = ["# " + name];
    var summary = String(opts.summary || "").replace(/\s+/g, " ").trim();
    if (summary) L.push("", "> " + summary);
    var base = String(opts.baseUrl || "").trim();
    if (base && /^https?:\/\//i.test(base)) { if (!/\/$/.test(base)) base += "/"; L.push("", "Base URL: " + base); } else base = "";
    var details = String(opts.details || "").replace(/\r\n?/g, "\n").trim();
    if (details) L.push("", details);

    function item(en) {
      var link = en.url;
      if (base && link.indexOf(base) === 0 && link.length > base.length) link = link.slice(base.length);
      var title = en.title || titleFromUrl(en.url);
      return "- [" + mdEscapeText(title) + "](" + mdUrl(link) + ")" + (en.description ? ": " + en.description.replace(/\s+/g, " ") : "");
    }

    var groups = [], gmap = {};
    if (opts.group === false) groups.push({ name: "Pages", items: clean });
    else clean.forEach(function (en) {
      var g = sectionFor(en.url);
      if (!gmap[g]) { gmap[g] = { name: g, items: [] }; groups.push(gmap[g]); }
      gmap[g].items.push(en);
    });
    groups.forEach(function (g, i) { g.i = i; });
    groups.sort(function (a, b) {
      var am = a.name === "Main pages" ? 0 : 1, bm = b.name === "Main pages" ? 0 : 1;
      return (am - bm) || (b.items.length - a.items.length) || (a.i - b.i);
    });
    var max = parseInt(opts.maxPerSection, 10) || 0;
    var overflow = [];
    groups.forEach(function (g) {
      if (!g.items.length) return;
      var items = g.items;
      if (max > 0 && items.length > max) { overflow = overflow.concat(items.slice(max)); items = items.slice(0, max); }
      L.push("", "## " + g.name, "");
      items.forEach(function (en) { L.push(item(en)); });
    });
    if (overflow.length) {
      L.push("", "## Optional", "");
      overflow.forEach(function (en) { L.push(item(en)); });
    }
    var text = L.join("\n") + "\n";
    return { text: text, count: clean.length, skipped: skipped, sections: groups.filter(function (g) { return g.items.length; }).map(function (g) { return g.name; }), tokens: estimateTokens(text) };
  }

  var api = {
    validate: validate, autoFix: autoFix, estimateTokens: estimateTokens, parseSitemap: parseSitemap,
    parseUrlList: parseUrlList, generate: generate, classifyUrl: classifyUrl, titleFromUrl: titleFromUrl,
    sectionFor: sectionFor
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.LlmsTxtCore = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
