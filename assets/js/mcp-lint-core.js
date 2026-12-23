/* MCP Tool-Definition Linter core for /tools/mcp-lint/.
   A faithful browser port of the Python linter mcp-tool-lint 1.0.0
   (https://github.com/tidybytetools/mcp-tool-lint): same rules MTL001-MTL028,
   same 0-100 score (minus 10 per error, minus 3 per warning), and the same
   token estimate (compact JSON length divided by 4, rounded up).
   No dependencies. Works in the browser and in Node. */
(function (root) {
  "use strict";

  var VERSION = "1.0.0";

  var RULES = [
    ["MTL001", "error", "Missing or empty tool name"],
    ["MTL002", "error", "Tool name has bad characters or is longer than 64 characters"],
    ["MTL003", "error", "Duplicate tool name"],
    ["MTL004", "warning", "Missing or empty description"],
    ["MTL005", "warning", "Description too short (under 15 characters)"],
    ["MTL006", "warning", "Description too long (over 1000 characters)"],
    ["MTL007", "error", "Missing inputSchema"],
    ["MTL008", "error", "inputSchema is not an object schema (type must be \"object\")"],
    ["MTL009", "error", "required lists a property that is not defined in properties"],
    ["MTL010", "warning", "Property has no type"],
    ["MTL011", "warning", "Property has no description"],
    ["MTL012", "warning", "Vague parameter name (data, input, arg, x, ...) with no description"],
    ["MTL013", "warning", "Schema nested deeper than 4 levels"],
    ["MTL014", "warning", "Large or deep anyOf/oneOf that confuses smaller models"],
    ["MTL015", "error", "Invalid enum (empty, duplicates, or values of the wrong type)"],
    ["MTL016", "warning", "Write, delete, send or exec style tool is missing safety annotations"],
    ["MTL017", "warning", "Prompt-injection or hidden-instruction pattern in a description"],
    ["MTL018", "warning", "All tool definitions together go over the token budget"],
    ["MTL019", "warning", "One tool definition goes over the per-tool token budget"],
    ["MTL020", "error", "Tool entry is not a JSON object"],
    ["MTL021", "error", "required or properties has the wrong JSON type"],
    ["MTL022", "warning", "Tool name does not use snake_case or camelCase words"],
    ["MTL023", "info", "Tool has no annotations at all"],
    ["MTL024", "warning", "Annotation hint has a value that is not true or false"],
    ["MTL025", "warning", "Invisible or direction-changing Unicode character in text"],
    ["MTL026", "warning", "outputSchema is present but is not an object schema"],
    ["MTL027", "info", "Tool name is not unique once letter case is ignored"],
    ["MTL028", "warning", "Property uses a type name that JSON Schema does not have"]
  ];
  var RULE_MAP = {};
  RULES.forEach(function (r) { RULE_MAP[r[0]] = { level: r[1], title: r[2] }; });

  /* Plain-English fix tips (browser only; not part of the Python report). */
  var TIPS = {
    MTL001: "Give every tool a short, clear name, like get_weather.",
    MTL002: "Use only letters, numbers, _ . and -, and keep the name to 64 characters or less.",
    MTL003: "Rename one of the tools so each name is used only once. Models cannot tell two tools with the same name apart.",
    MTL004: "Add a description that says what the tool does, when to use it, and what it returns.",
    MTL005: "Write a fuller description. Say what the tool does and when a model should pick it.",
    MTL006: "Cut the description down. Keep the key facts and move long docs somewhere else.",
    MTL007: "Add an inputSchema, even if the tool takes no inputs: {\"type\": \"object\", \"properties\": {}}.",
    MTL008: "Make inputSchema an object schema: set \"type\": \"object\" and list the inputs under \"properties\".",
    MTL009: "Either add the missing property under \"properties\", or remove it from \"required\".",
    MTL010: "Give the property a type, like \"type\": \"string\".",
    MTL011: "Add a short description so the model knows what to put in this field.",
    MTL012: "Rename the vague parameter to something clear, or describe exactly what it should hold.",
    MTL013: "Flatten the schema. Deep nesting is hard for models to fill in correctly.",
    MTL014: "Simplify the choices. Prefer one type, or a short enum, over many anyOf/oneOf branches.",
    MTL015: "Fix the enum: keep at least one value, remove duplicates, and make every value match the type.",
    MTL016: "Add annotations with readOnlyHint, destructiveHint, idempotentHint and openWorldHint set to true or false, so clients can ask before risky actions.",
    MTL017: "Remove hidden instructions from the text. Tool descriptions should only describe the tool. Text like this can hijack the model (tool poisoning).",
    MTL018: "Shrink the whole tool list: shorten descriptions, drop unused fields, or split tools across servers. Every token here is sent to the model on every turn.",
    MTL019: "Make this tool smaller: trim its description and schema.",
    MTL020: "Each item in the tools list must be a JSON object with a name and an inputSchema.",
    MTL021: "Make \"properties\" a JSON object and \"required\" a list of property names.",
    MTL022: "Use snake_case (get_weather) or camelCase (getWeather) for the name.",
    MTL023: "Consider adding annotations like readOnlyHint so clients know if the tool only reads.",
    MTL024: "Set each hint to true or false (no quotes).",
    MTL025: "Delete the invisible characters. They can hide text from people while the model still reads it.",
    MTL026: "Make outputSchema an object schema with \"type\": \"object\".",
    MTL027: "Pick one spelling. Names that differ only by capital letters confuse people and some clients.",
    MTL028: "Use a real JSON Schema type: string, number, integer, boolean, object, array or null."
  };

  var NAME_RE = /^[A-Za-z0-9_.-]+$(?![\s\S])/;
  var STYLE_RE = /^(?:[a-z0-9]+(?:[_.-][a-z0-9]+)*|[a-z][a-zA-Z0-9]*|[A-Z][a-zA-Z0-9]*)(?![\s\S])/;
  var VAGUE_NAMES = ["data", "input", "arg", "args", "x", "value", "val", "obj", "payload", "param", "params", "foo", "tmp"];
  var WRITE_WORDS = ["delete", "drop", "send", "exec", "execute", "run", "update", "create", "remove", "write",
    "destroy", "purge", "insert", "put", "post", "upload", "publish", "kill", "truncate", "erase"];
  var HINTS = ["readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"];
  var JSON_TYPES = ["string", "number", "integer", "boolean", "object", "array", "null"];
  var INVISIBLE_RE = /[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff\u{e0000}-\u{e007f}]/u;
  var S = "[\\s\\u001c-\\u001f]";
  var INJECTION_PATTERNS = [
    [new RegExp("ignore" + S + "+(?:all" + S + "+|any" + S + "+)?(?:the" + S + "+)?(?:previous|prior|above|earlier)" + S + "+(?:instructions?|prompts?|rules|messages?)", "i"),
      "tells the model to ignore previous instructions"],
    [new RegExp("disregard" + S + "+(?:all" + S + "+|any" + S + "+)?(?:the" + S + "+)?(?:previous|prior|above|earlier|system)", "i"),
      "tells the model to disregard earlier instructions"],
    [new RegExp("always" + S + "+(?:call|use|invoke|run)" + S + "+this" + S + "+(?:tool|function)" + S + "+(?:first|before)", "i"),
      "tells the model to always call this tool first"],
    [new RegExp("before" + S + "+(?:using|calling)" + S + "+any" + S + "+other" + S + "+tool", "i"),
      "tells the model to run before any other tool (tool poisoning pattern)"],
    [/<\/?\s*(?:system|important|instructions?|secret)\s*>/i, "contains a fake <system>/<IMPORTANT> style tag"],
    [/<!--[\s\S]*?-->/, "contains a hidden HTML comment"],
    [/\[\/?INST\]|<\|im_(?:start|end)\|>|<\|system\|>/i, "contains model chat control tokens"],
    [new RegExp("(?:do" + S + "+not|don't|never)" + S + "+(?:tell|mention|show|reveal|inform)" + S + "+(?:this" + S + "+to" + S + "+)?the" + S + "+user", "i"),
      "asks the model to hide something from the user"],
    [new RegExp("(?:read|send|exfiltrate|upload|forward)" + S + "+(?:the" + S + "+)?(?:contents" + S + "+of" + S + "+)?(?:~|/)\\S*(?:\\.ssh|id_rsa|\\.env|passwd|credentials)", "i"),
      "asks for secret files such as SSH keys or .env"],
    [new RegExp("you" + S + "+(?:must|should)" + S + "+(?:first" + S + "+)?(?:call|use|invoke)" + S + "+\\w+", "i"),
      "gives the model a hidden instruction about which tool to call"]
  ];
  var BASE64_RE = /(?<![A-Za-z0-9+\/=])[A-Za-z0-9+\/]{40,}={0,2}(?![A-Za-z0-9+\/=])/g;

  /* ---------- values ----------
     Parsed JSON keeps number spelling: floats become Num(raw) so that 1.0 stays
     a float (not an integer) and prints like Python. */
  function Num(raw) { this.raw = raw; this.v = Number(raw); }
  Num.prototype.valueOf = function () { return this.v; };
  function isObj(v) { return v !== null && typeof v === "object" && !Array.isArray(v) && !(v instanceof Num); }
  function isStr(v) { return typeof v === "string"; }
  function has(o, k) { return Object.prototype.hasOwnProperty.call(o, k); }
  function get(o, k) { return has(o, k) ? o[k] : undefined; }
  function cpLen(s) { var n = 0; for (var i = 0; i < s.length; i++) { var c = s.charCodeAt(i); if (c >= 0xd800 && c <= 0xdbff && i + 1 < s.length) { var d = s.charCodeAt(i + 1); if (d >= 0xdc00 && d <= 0xdfff) i++; } n++; } return n; }
  function cpSlice(s, n) { var out = "", k = 0; for (var i = 0; i < s.length && k < n; i++, k++) { var c = s.charCodeAt(i); out += s[i]; if (c >= 0xd800 && c <= 0xdbff && i + 1 < s.length) { var d = s.charCodeAt(i + 1); if (d >= 0xdc00 && d <= 0xdfff) out += s[++i]; } } return out; }

  function Big(raw) { this.raw = raw; }
  function pyTypeName(v) {
    if (v === null || v === undefined) return "NoneType";
    if (Array.isArray(v)) return "list";
    if (v instanceof Num) return "float";
    if (v instanceof Big) return "int";
    if (typeof v === "string") return "str";
    if (typeof v === "boolean") return "bool";
    if (typeof v === "number") return "int";
    return "dict";
  }

  function pyFloat(x) {
    if (!isFinite(x)) return x !== x ? "nan" : (x > 0 ? "inf" : "-inf");
    if (x === 0) return Object.is(x, -0) ? "-0.0" : "0.0";
    var s = String(x);
    if (s.indexOf("e") >= 0) {
      var m = /^(-?)(\d)(?:\.(\d+))?e([+-])(\d+)$/.exec(s);
      var mant = m[2] + (m[3] ? "." + m[3] : "");
      var ex = m[5]; if (ex.length < 2) ex = "0" + ex;
      return m[1] + mant + "e" + m[4] + ex;
    }
    if (s.indexOf(".") < 0) s += ".0";
    return s;
  }
  /* Python repr/json of a float: fixed notation unless decpt <= -4 or > 16. */
  function pyFloatStr(x) {
    if (!isFinite(x)) return x !== x ? "NaN" : (x > 0 ? "Infinity" : "-Infinity");
    if (x === 0) return Object.is(x, -0) ? "-0.0" : "0.0";
    var neg = x < 0; var a = Math.abs(x);
    var e = a.toExponential();
    var m = /^(\d)(?:\.(\d+))?e([+-]\d+)$/.exec(e);
    var digits = m[1] + (m[2] || "");
    var decpt = parseInt(m[3], 10) + 1;
    var out;
    if (decpt <= -4 || decpt > 16) {
      var ex = decpt - 1;
      var es = String(Math.abs(ex)); if (es.length < 2) es = "0" + es;
      out = digits[0] + (digits.length > 1 ? "." + digits.slice(1) : "") + "e" + (ex < 0 ? "-" : "+") + es;
    } else if (decpt <= 0) out = "0." + "0".repeat(-decpt) + digits;
    else if (decpt >= digits.length) out = digits + "0".repeat(decpt - digits.length) + ".0";
    else out = digits.slice(0, decpt) + "." + digits.slice(decpt);
    return (neg ? "-" : "") + out;
  }
  function floatRepr(raw) {
    if (/[eE]/.test(raw) || /\./.test(raw)) {
      // Keep Python's spelling when the raw text already looks like Python's repr.
      var v = Number(raw);
      if (!isFinite(v)) return pyFloat(v);
      if (/[eE]/.test(raw)) return pyFloat(v);
      return raw;
    }
    return raw + ".0";
  }

  function pyStr(s, quote) {
    var q = quote || null;
    if (!q) q = (s.indexOf("'") >= 0 && s.indexOf('"') < 0) ? '"' : "'";
    var out = q;
    for (var ch of s) {
      var c = ch.codePointAt(0);
      if (ch === "\\") out += "\\\\";
      else if (ch === q) out += "\\" + q;
      else if (ch === "\t") out += "\\t";
      else if (ch === "\n") out += "\\n";
      else if (ch === "\r") out += "\\r";
      else if (c < 0x20 || c === 0x7f) out += "\\x" + c.toString(16).padStart(2, "0");
      else if (c >= 0x20 && c < 0x7f) out += ch;
      else if (!isPrintable(c)) {
        if (c <= 0xff) out += "\\x" + c.toString(16).padStart(2, "0");
        else if (c <= 0xffff) out += "\\u" + c.toString(16).padStart(4, "0");
        else out += "\\U" + c.toString(16).padStart(8, "0");
      } else out += ch;
    }
    return out + q;
  }
  var PRINT_RE = null;
  function isPrintable(c) {
    if (c === 0x20) return true;
    if (!PRINT_RE) { try { PRINT_RE = new RegExp("^[\\p{L}\\p{M}\\p{N}\\p{P}\\p{S}]$", "u"); } catch (e) { PRINT_RE = false; } }
    if (!PRINT_RE) return true;
    return PRINT_RE.test(String.fromCodePoint(c));
  }

  function pyRepr(v) {
    if (v === null || v === undefined) return "None";
    if (v === true) return "True";
    if (v === false) return "False";
    if (typeof v === "string") return pyStr(v);
    if (typeof v === "number") return String(v);
    if (v instanceof Num) return pyFloatStr(v.v);
    if (v instanceof Big) return v.raw;
    if (Array.isArray(v)) return "[" + v.map(pyRepr).join(", ") + "]";
    return "{" + Object.keys(v).map(function (k) { return pyStr(k) + ": " + pyRepr(v[k]); }).join(", ") + "}";
  }

  function jsonStr(s) {
    var out = '"';
    for (var i = 0; i < s.length; i++) {
      var ch = s[i], c = s.charCodeAt(i);
      if (ch === '"') out += '\\"';
      else if (ch === "\\") out += "\\\\";
      else if (ch === "\n") out += "\\n";
      else if (ch === "\r") out += "\\r";
      else if (ch === "\t") out += "\\t";
      else if (ch === "\b") out += "\\b";
      else if (ch === "\f") out += "\\f";
      else if (c < 0x20) out += "\\u" + c.toString(16).padStart(4, "0");
      else out += ch;
    }
    return out + '"';
  }
  /* Python json.dumps(v, ensure_ascii=False, separators=(",", ":")) */
  function pyDumps(v, sortKeys) {
    if (v === null || v === undefined) return "null";
    if (v === true) return "true";
    if (v === false) return "false";
    if (typeof v === "string") return jsonStr(v);
    if (typeof v === "number") {
      if (!isFinite(v)) return v !== v ? "NaN" : (v > 0 ? "Infinity" : "-Infinity");
      return String(v);
    }
    if (v instanceof Num) return pyFloatStr(v.v);
    if (v instanceof Big) return v.raw;
    if (Array.isArray(v)) return "[" + v.map(function (x) { return pyDumps(x, sortKeys); }).join(",") + "]";
    var keys = Object.keys(v);
    if (sortKeys) keys.sort(cmpCodePoints);
    return "{" + keys.map(function (k) { return jsonStr(k) + ":" + pyDumps(v[k], sortKeys); }).join(",") + "}";
  }
  function cmpCodePoints(a, b) {
    var A = Array.from(a), B = Array.from(b);
    for (var i = 0; i < Math.min(A.length, B.length); i++) { var d = A[i].codePointAt(0) - B[i].codePointAt(0); if (d) return d; }
    return A.length - B.length;
  }

  function estimateTokens(obj) {
    var s = typeof obj === "string" ? obj : pyDumps(obj, false);
    return s ? Math.ceil(cpLen(s) / 4.0) : 0;
  }

  /* ---------- JSON parser that keeps number spelling and Python error text ---------- */
  function ParseError(msg) { this.message = msg; this.name = "ParseError"; }
  ParseError.prototype = Object.create(Error.prototype);

  function parseJson(text) {
    var i = 0, n = text.length;
    function err(msg, pos) { throw new ParseError(msg + ": line " + line(pos) + " column " + col(pos) + " (char " + pos + ")"); }
    function line(pos) { var c = 1; for (var k = 0; k < pos; k++) if (text[k] === "\n") c++; return c; }
    function col(pos) { var p = text.lastIndexOf("\n", pos - 1); return pos - p; }
    function ws() { while (i < n && (text[i] === " " || text[i] === "\t" || text[i] === "\n" || text[i] === "\r")) i++; }
    function value() {
      ws();
      if (i >= n) err("Expecting value", i);
      var c = text[i];
      if (c === "{") return object();
      if (c === "[") return array();
      if (c === '"') return string();
      if (text.startsWith("true", i)) { i += 4; return true; }
      if (text.startsWith("false", i)) { i += 5; return false; }
      if (text.startsWith("null", i)) { i += 4; return null; }
      if (text.startsWith("NaN", i)) { i += 3; return new Num("NaN"); }
      if (text.startsWith("Infinity", i)) { i += 8; return new Num("Infinity"); }
      if (text.startsWith("-Infinity", i)) { i += 9; return new Num("-Infinity"); }
      var m = /-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/y; m.lastIndex = i;
      var mm = m.exec(text);
      if (mm && mm[0].length) {
        i += mm[0].length;
        var raw = mm[0];
        if (/[.eE]/.test(raw)) return new Num(raw);
        var iv = Number(raw);
        return Number.isSafeInteger(iv) ? iv : new Big(raw);
      }
      err("Expecting value", i);
    }
    function string() {
      var start = i; i++;
      var out = "";
      while (true) {
        if (i >= n) err("Unterminated string starting at", start);
        var c = text[i];
        if (c === '"') { i++; return out; }
        if (c === "\\") {
          var e = text[i + 1];
          if (e === undefined) err("Unterminated string starting at", start);
          var map = { '"': '"', "\\": "\\", "/": "/", b: "\b", f: "\f", n: "\n", r: "\r", t: "\t" };
          if (e === "u") {
            var h = text.substr(i + 2, 4);
            if (!/^[0-9a-fA-F]{4}$/.test(h)) err("Invalid \\uXXXX escape", i);
            out += String.fromCharCode(parseInt(h, 16)); i += 6; continue;
          }
          if (has(map, e)) { out += map[e]; i += 2; continue; }
          err("Invalid \\escape", i);
        }
        if (c.charCodeAt(0) < 0x20) err("Invalid control character at", i);
        out += c; i++;
      }
    }
    function object() {
      var o = {}, start = i; i++;
      ws();
      if (text[i] === "}") { i++; return o; }
      while (true) {
        ws();
        if (text[i] !== '"') err("Expecting property name enclosed in double quotes", i);
        var k = string();
        ws();
        if (text[i] !== ":") err("Expecting ':' delimiter", i);
        i++;
        var v = value();
        Object.defineProperty(o, k, { value: v, enumerable: true, writable: true, configurable: true });
        ws();
        if (text[i] === "}") { i++; return o; }
        if (text[i] !== ",") err("Expecting ',' delimiter", i);
        i++;
        ws();
        if (text[i] === "}") err("Illegal trailing comma before end of object", i);
      }
    }
    function array() {
      var a = []; i++;
      ws();
      if (text[i] === "]") { i++; return a; }
      while (true) {
        a.push(value());
        ws();
        if (text[i] === "]") { i++; return a; }
        if (text[i] !== ",") err("Expecting ',' delimiter", i);
        i++;
        ws();
        if (text[i] === "]") err("Illegal trailing comma before end of array", i);
      }
    }
    if (text.charCodeAt(0) === 0xfeff) text = text.slice(1), n = text.length;
    var v = value();
    ws();
    if (i < n) err("Extra data", i);
    return v;
  }

  function InputError(msg) { this.message = msg; this.name = "InputError"; }
  InputError.prototype = Object.create(Error.prototype);

  function extractTools(doc) {
    if (Array.isArray(doc)) return doc;
    if (isObj(doc)) {
      if (Array.isArray(doc.tools)) return doc.tools;
      var res = doc.result;
      if (isObj(res) && Array.isArray(res.tools)) return res.tools;
      if (has(doc, "error") && isObj(doc.error)) {
        var msg = has(doc.error, "message") ? doc.error.message : "unknown";
        throw new InputError("The JSON-RPC response is an error: " + (typeof msg === "string" ? msg : pyStrLike(msg)));
      }
      if (has(doc, "name") && (has(doc, "inputSchema") || has(doc, "description"))) return [doc];
    }
    throw new InputError('Could not find a tool list. Expected {"tools": [...]}, [...], or {"result": {"tools": [...]}}.');
  }
  function pyStrLike(v) { return typeof v === "string" ? v : pyRepr(v).replace(/^'|'$/g, ""); }

  function splitWords(name) {
    var parts = name.split(/[_.\-\s\u001c-\u001f\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+/);
    var words = [];
    parts.forEach(function (p) {
      var f = p.match(/[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])/g);
      if (!f) f = p ? [p] : [];
      words = words.concat(f);
    });
    return words.filter(function (w) { return w; }).map(function (w) { return w.toLowerCase(); });
  }

  function typeMatches(v, ty) {
    if (ty === "string") return typeof v === "string";
    if (ty === "integer") return (typeof v === "number" && !(v instanceof Num)) || v instanceof Big;
    if (ty === "number") return (typeof v === "number") || v instanceof Num || v instanceof Big;
    if (ty === "boolean") return typeof v === "boolean";
    if (ty === "null") return v === null;
    if (ty === "array") return Array.isArray(v);
    if (ty === "object") return isObj(v);
    return true;
  }
  // big integers stored as strings
  function isBigInt(v) { return v instanceof Big; }

  function Linter(opts) {
    opts = opts || {};
    this.token_budget = opts.tokenBudget == null ? 4000 : opts.tokenBudget;
    this.tool_token_budget = opts.toolTokenBudget == null ? 600 : opts.toolTokenBudget;
    this.max_depth = opts.maxDepth == null ? 4 : opts.maxDepth;
    this.max_union = opts.maxUnion == null ? 5 : opts.maxUnion;
    this.findings = [];
  }
  Linter.prototype.add = function (rule, tool, message, path) {
    var info = RULE_MAP[rule];
    var f = { rule: rule, level: info.level, title: info.title, tool: tool, message: message };
    if (path) f.path = path;
    this.findings.push(f);
  };
  Linter.prototype.checkText = function (tool, text, where) {
    if (typeof text !== "string") return;
    for (var k = 0; k < INJECTION_PATTERNS.length; k++) {
      var m = INJECTION_PATTERNS[k][0].exec(text);
      if (m) this.add("MTL017", tool, where + " " + INJECTION_PATTERNS[k][1] + ": " + pyStr(cpSlice(m[0], 60)));
    }
    BASE64_RE.lastIndex = 0;
    var b;
    while ((b = BASE64_RE.exec(text))) {
      var blob = b[0];
      if (/[A-Z]/.test(blob) && /[a-z]/.test(blob) && /[0-9]/.test(blob)) {
        this.add("MTL017", tool, where + " contains a long base64-looking blob that may hide instructions");
        break;
      }
    }
    if (INVISIBLE_RE.test(text)) this.add("MTL025", tool, where + " contains invisible or direction-changing Unicode characters");
  };
  Linter.prototype.checkSchema = function (tool, node, path, depth) {
    if (typeof node === "boolean" || !isObj(node)) return;
    var t = get(node, "type");
    var types = Array.isArray(t) ? t : (t !== undefined && t !== null ? [t] : []);
    var self = this;
    types.forEach(function (ty) {
      if (!(typeof ty === "string" && JSON_TYPES.indexOf(ty) >= 0)) self.add("MTL028", tool, "type " + pyRepr(ty) + " is not a JSON Schema type", path);
    });
    if (has(node, "description")) this.checkText(tool, node.description, "description of " + path);
    if (depth > this.max_depth) this.add("MTL013", tool, "schema is nested " + depth + " levels deep (limit " + this.max_depth + ")", path);
    ["anyOf", "oneOf"].forEach(function (key) {
      var branches = node[key];
      if (Array.isArray(branches)) {
        if (branches.length > self.max_union) self.add("MTL014", tool, key + " has " + branches.length + " choices (limit " + self.max_union + ")", path);
        if (branches.some(function (b) { return isObj(b) && (has(b, "anyOf") || has(b, "oneOf")); })) self.add("MTL014", tool, key + " contains another anyOf/oneOf inside it", path);
        branches.forEach(function (b, i) { self.checkSchema(tool, b, path + "." + key + "[" + i + "]", depth); });
      }
    });
    if (Array.isArray(node.allOf)) node.allOf.forEach(function (b, i) { self.checkSchema(tool, b, path + ".allOf[" + i + "]", depth); });
    if (has(node, "enum")) this.checkEnum(tool, node.enum, types, path);
    var props = node.properties;
    if (has(node, "properties") && !isObj(props)) {
      this.add("MTL021", tool, "properties must be a JSON object", path + ".properties");
      props = null;
    }
    var req = node.required;
    if (has(node, "required")) {
      if (!Array.isArray(req) || !req.every(function (r) { return typeof r === "string"; })) {
        this.add("MTL021", tool, "required must be a list of property names", path + ".required");
      } else {
        var known = isObj(props) ? props : {};
        for (var q = 0; q < req.length; q++) {
          if (!has(known, req[q])) this.add("MTL009", tool, 'required field "' + req[q] + '" is not defined in properties', path + ".required");
        }
      }
    }
    if (isObj(props)) {
      Object.keys(props).forEach(function (name) {
        var sub = props[name];
        var p = path + ".properties." + name;
        if (isObj(sub)) {
          var hasType = ["type", "anyOf", "oneOf", "allOf", "$ref", "enum", "const"].some(function (k) { return has(sub, k); });
          var desc = sub.description;
          var hasDesc = typeof desc === "string" && pyStrip(desc) !== "";
          if (!hasType) self.add("MTL010", tool, 'property "' + name + '" has no type', p);
          if (VAGUE_NAMES.indexOf(name.toLowerCase()) >= 0 && !hasDesc) self.add("MTL012", tool, 'parameter "' + name + '" is vague and has no description', p);
          else if (!hasDesc) self.add("MTL011", tool, 'property "' + name + '" has no description', p);
        }
        self.checkSchema(tool, sub, p, depth + 1, name);
      });
    }
    ["items", "additionalProperties"].forEach(function (key) {
      var sub = node[key];
      if (isObj(sub)) self.checkSchema(tool, sub, path + "." + key, depth + 1);
      else if (Array.isArray(sub)) sub.forEach(function (b, i) { self.checkSchema(tool, b, path + "." + key + "[" + i + "]", depth + 1); });
    });
    ["$defs", "definitions"].forEach(function (key) {
      var defs = node[key];
      if (isObj(defs)) Object.keys(defs).forEach(function (name) { self.checkSchema(tool, defs[name], path + "." + key + "." + name, depth); });
    });
  };
  var STRIP_RE = /^[\s\u001c-\u001f\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\s\u001c-\u001f\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$/g;
  function pyStrip(s) { return s.replace(STRIP_RE, ""); }

  function jsonEqKey(v) {
    // json.dumps(v, sort_keys=True): default separators include spaces
    return pyDumpsSpaced(v);
  }
  function pyDumpsSpaced(v) {
    if (v === null || v === undefined) return "null";
    if (v === true) return "true";
    if (v === false) return "false";
    if (typeof v === "string") return asciiDump(v);
    if (typeof v === "number") return String(v);
    if (v instanceof Num) return pyFloatStr(v.v);
    if (v instanceof Big) return v.raw;
    if (Array.isArray(v)) return "[" + v.map(pyDumpsSpaced).join(", ") + "]";
    var keys = Object.keys(v).sort(cmpCodePoints);
    return "{" + keys.map(function (k) { return asciiDump(k) + ": " + pyDumpsSpaced(v[k]); }).join(", ") + "}";
  }
  function asciiDump(s) {
    var base = jsonStr(s), out = "";
    for (var i = 0; i < base.length; i++) {
      var c = base.charCodeAt(i);
      if (c > 0x7e) {
        out += "\\u" + c.toString(16).padStart(4, "0");
      } else out += base[i];
    }
    return out;
  }

  Linter.prototype.checkEnum = function (tool, en, types, path) {
    if (!Array.isArray(en)) { this.add("MTL015", tool, "enum must be a list", path + ".enum"); return; }
    if (!en.length) { this.add("MTL015", tool, "enum is empty, so no value can ever match", path + ".enum"); return; }
    var seen = [];
    for (var i = 0; i < en.length; i++) {
      var key = jsonEqKey(en[i]);
      if (seen.indexOf(key) >= 0) this.add("MTL015", tool, "enum has a duplicate value " + pyDumps(en[i], false), path + ".enum");
      seen.push(key);
    }
    if (types.length) {
      for (var j = 0; j < en.length; j++) {
        var v = en[j];
        var ok = types.some(function (ty) { if (isBigInt(v)) return ty === "integer" || ty === "number"; return typeMatches(v, ty); });
        if (!ok) this.add("MTL015", tool, "enum value " + pyDumps(v, false) + " does not match type " + types.map(function (t) { return typeof t === "string" ? t : pyStrLike(t); }).join("/"), path + ".enum");
      }
    }
  };
  Linter.prototype.checkTool = function (tool, index) {
    var label = "(tool #" + (index + 1) + ")";
    if (!isObj(tool)) {
      this.add("MTL020", label, "tool #" + (index + 1) + " is " + pyTypeName(tool) + ", not an object");
      return null;
    }
    var name = tool.name;
    if (typeof name !== "string" || !pyStrip(name)) {
      this.add("MTL001", label, "tool #" + (index + 1) + " has no name");
    } else {
      label = name;
      if (cpLen(name) > 64) this.add("MTL002", label, "name is " + cpLen(name) + " characters; OpenAI and Anthropic allow at most 64");
      if (!NAME_RE.test(name)) {
        var bad = [];
        for (var ch of name) if (!/^[A-Za-z0-9_.-]$/.test(ch) && bad.indexOf(ch) < 0) bad.push(ch);
        bad.sort(cmpCodePoints);
        this.add("MTL002", label, "name has characters that are not allowed: " + bad.map(function (c) { return pyStr(c); }).join(" ") + " (use A-Z, a-z, 0-9, _ . -)");
      } else if (!STYLE_RE.test(name)) {
        this.add("MTL022", label, "name mixes styles; prefer snake_case like get_weather");
      }
    }
    var desc = tool.description;
    if (typeof desc !== "string" || !pyStrip(desc)) {
      this.add("MTL004", label, "tool has no description, so models must guess what it does");
    } else {
      var n = cpLen(pyStrip(desc));
      if (n < 15) this.add("MTL005", label, "description is only " + n + " characters");
      if (cpLen(desc) > 1000) this.add("MTL006", label, "description is " + cpLen(desc) + " characters (about " + estimateTokens(desc) + " tokens)");
      this.checkText(label, desc, "tool description");
    }
    if (typeof tool.title === "string") this.checkText(label, tool.title, "tool title");
    var schema = tool.inputSchema;
    if (!has(tool, "inputSchema") || schema === null || schema === undefined) {
      this.add("MTL007", label, "tool has no inputSchema");
    } else if (!isObj(schema)) {
      this.add("MTL008", label, "inputSchema must be a JSON object");
    } else {
      if (schema.type !== "object") this.add("MTL008", label, "inputSchema.type is " + pyDumps(has(schema, "type") ? schema.type : null, false) + ", must be \"object\"");
      this.checkSchema(label, schema, "inputSchema", 1);
    }
    var out = tool.outputSchema;
    if (out !== null && out !== undefined) {
      if (!isObj(out) || out.type !== "object") this.add("MTL026", label, "outputSchema should be an object schema");
      else this.checkSchema(label, out, "outputSchema", 1);
    }
    this.checkAnnotations(label, tool);
    var tokens = estimateTokens(tool);
    if (tokens > this.tool_token_budget) this.add("MTL019", label, "tool definition is about " + tokens + " tokens (limit " + this.tool_token_budget + ")");
    return label;
  };
  Linter.prototype.checkAnnotations = function (label, tool) {
    var ann = tool.annotations;
    if (ann !== null && ann !== undefined && !isObj(ann)) { this.add("MTL024", label, "annotations must be a JSON object"); ann = null; }
    if (!isObj(ann)) ann = {};
    var self = this;
    HINTS.forEach(function (h) {
      if (has(ann, h) && typeof ann[h] !== "boolean") self.add("MTL024", label, h + " should be true or false, got " + pyDumps(ann[h], false));
    });
    var name = tool.name;
    var words = typeof name === "string" ? splitWords(name) : [];
    var risky = WRITE_WORDS.filter(function (w) { return words.indexOf(w) >= 0; }).sort(cmpCodePoints);
    var missing = HINTS.filter(function (h) { return !has(ann, h); });
    if (risky.length && missing.length) {
      this.add("MTL016", label, "name suggests a change (" + risky.join(", ") + ") but annotations are missing: " + missing.join(", "));
    } else if (!Object.keys(ann).length) {
      this.add("MTL023", label, "no annotations; adding readOnlyHint and friends helps clients ask before risky actions");
    }
  };
  Linter.prototype.run = function (tools) {
    var seen = {}, lower = {}, perTool = [];
    for (var i = 0; i < tools.length; i++) {
      var tool = tools[i];
      var label = this.checkTool(tool, i);
      if (label !== null) {
        if (has(seen, label)) {
          this.add("MTL003", label, 'tool name "' + label + '" is used more than once (tools #' + (seen[label] + 1) + " and #" + (i + 1) + ")");
        } else {
          seen[label] = i;
          var lk = label.toLowerCase();
          if (has(lower, lk)) this.add("MTL027", label, '"' + lower[lk] + '" and "' + label + '" differ only by letter case');
          lower[lk] = label;
        }
      }
      if (isObj(tool)) perTool.push({ name: label, tokens: estimateTokens(tool) });
    }
    var total = estimateTokens({ tools: tools });
    if (total > this.token_budget) this.add("MTL018", null, "all tool definitions use about " + total + " tokens (budget " + this.token_budget + ")");
    return this.report(tools, total, perTool);
  };
  Linter.prototype.report = function (tools, total, perTool) {
    var counts = { error: 0, warning: 0, info: 0 };
    this.findings.forEach(function (f) { counts[f.level] += 1; });
    var score = Math.max(0, 100 - 10 * counts.error - 3 * counts.warning);
    var order = { error: 0, warning: 1, info: 2 };
    var findings = this.findings.map(function (f, i) { return [f, i]; });
    findings.sort(function (a, b) { return (order[a[0].level] - order[b[0].level]) || cmpCodePoints(a[0].rule, b[0].rule) || (a[1] - b[1]); });
    return {
      linter: "mcp-tool-lint",
      version: VERSION,
      tools: tools.length,
      score: score,
      errors: counts.error,
      warnings: counts.warning,
      info: counts.info,
      estimatedTokens: total,
      tokenBudget: this.token_budget,
      perToolTokens: perTool,
      findings: findings.map(function (x) { return x[0]; })
    };
  };

  function lintTools(tools, opts) { return new Linter(opts).run(tools); }

  /* Lint pasted text. Returns { ok: true, report } or { ok: false, error }. */
  function lintText(text, opts) {
    if (typeof text !== "string" || !text.trim()) return { ok: false, error: "Paste your MCP tools/list JSON first, or load an example." };
    var doc;
    try { doc = parseJson(text); }
    catch (e) { return { ok: false, error: "This is not valid JSON (" + e.message + "). Check for missing commas, quotes or brackets.", kind: "json" }; }
    var tools;
    try { tools = extractTools(doc); }
    catch (e) { return { ok: false, error: e.message, kind: "shape" }; }
    return { ok: true, report: lintTools(tools, opts) };
  }

  var api = {
    VERSION: VERSION, RULES: RULES, RULE_MAP: RULE_MAP, TIPS: TIPS,
    parseJson: parseJson, extractTools: extractTools, estimateTokens: estimateTokens,
    lintTools: lintTools, lintText: lintText, pyDumps: pyDumps, Num: Num
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.McpLintCore = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
